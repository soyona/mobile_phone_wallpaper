"""Composite a wallpaper into the original Studio-01 front bezel without redrawing it."""
import argparse
import json
from pathlib import Path
from PIL import Image, ImageOps
from canvas_background import BACKGROUND_HELP, create_canvas
import lockscreen

ROOT = Path(__file__).resolve().parent.parent
D = json.loads((ROOT / "device.json").read_text(encoding="utf-8-sig"))
SIZE = (D["canvas"]["width"], D["canvas"]["height"])
S = D["screen"]
DISPLAY = (S["width"], S["height"])


def native_layers(wallpaper, fit, color, **screen_options):
    """Return the unscaled 9:16 screen and bezel in the same device coordinates."""
    frame = Image.open(ROOT / D["colorAssets"][color.lower()]["front"]).convert("RGBA")
    mask = Image.open(ROOT / D["assets"]["mask"]).convert("L")
    assert frame.size == mask.size == SIZE, "Asset dimensions mismatch"
    marks = screen_options.pop("marks", None)
    with Image.open(wallpaper) as original:
        source = ImageOps.exif_transpose(original).convert("RGB")
        # Preserve aspect ratio; cover may crop, contain adds black margins.
        if fit == "cover":
            screen = ImageOps.fit(source, DISPLAY, Image.Resampling.LANCZOS)
        else:
            fitted = ImageOps.contain(source, DISPLAY, Image.Resampling.LANCZOS)
            screen = Image.new("RGB", DISPLAY, "#000000")
            if marks:
                marks[0].apply(fitted)
            screen.paste(fitted, ((DISPLAY[0] - fitted.width) // 2,
                                  (DISPLAY[1] - fitted.height) // 2))
        icc_profile = original.info.get("icc_profile")
    if marks and fit == "cover":
        marks[0].apply(screen)
    screen = lockscreen.apply(screen, **screen_options)
    wallpaper_layer = Image.new("RGBA", SIZE)
    wallpaper_layer.paste(screen, (S["x"], S["y"]))
    wallpaper_layer.putalpha(mask)
    return wallpaper_layer, frame, icc_profile


def composite_native(canvas, screen, frame):
    return Image.alpha_composite(Image.alpha_composite(canvas, screen), frame)


def compose(wallpaper, output, fit="cover", background="#000000", color="silver", **screen_options):
    wallpaper_layer, frame, icc_profile = native_layers(wallpaper, fit, color, **screen_options)
    canvas = create_canvas(SIZE, background)
    result = composite_native(canvas, wallpaper_layer, frame)
    output = Path(output)
    if output.resolve() == Path(wallpaper).resolve():
        raise ValueError("Output must not overwrite the wallpaper source")
    if output.suffix.lower() != ".png":
        raise ValueError("Output must be PNG")
    output.parent.mkdir(parents=True, exist_ok=True)
    save_options = {"icc_profile": icc_profile} if icc_profile else {}
    result.convert("RGB").save(output, **save_options)
    print(f"{output} | {SIZE[0]} x {SIZE[1]} | RGB PNG | fit={fit}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wallpaper", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--fit", choices=("cover", "contain"), default="cover")
    parser.add_argument("--background", default="#000000", help=BACKGROUND_HELP)
    parser.add_argument("--color", type=str.lower, choices=D["supportedColors"], default="silver")
    lockscreen.add_arguments(parser)
    args = parser.parse_args()
    compose(args.wallpaper, args.output, args.fit, args.background, args.color, **lockscreen.options(args))
