"""Render exact-size PNG candidates for wallpaper review."""

import argparse
from pathlib import Path

from PIL import Image, ImageOps


SIZES = {"4k": (2160, 3840), "8k": (4320, 9360)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--delivery", choices=(*SIZES, "dual"), default="4k")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    # Use unmarked candidates until the workflow's visual review is complete.
    specs = tuple(SIZES) if args.delivery == "dual" else (args.delivery,)
    outputs = [
        (args.output_dir / f"{args.source.stem}-{width}x{height}.png", (width, height))
        for width, height in (SIZES[spec] for spec in specs)
    ]
    for path, _ in outputs:
        if path.resolve() == args.source.resolve():
            parser.error("Output would overwrite the original image.")

    with Image.open(args.source) as original:
        with ImageOps.exif_transpose(original) as source:
            if source.mode not in ("RGB", "RGBA", "L", "LA"):
                parser.error("Provide a grayscale or RGB source image (with optional alpha).")
            args.output_dir.mkdir(parents=True, exist_ok=True)
            for path, size in outputs:
                with ImageOps.fit(source, size, Image.Resampling.LANCZOS) as result:
                    result.save(path, icc_profile=source.info.get("icc_profile"))
                with Image.open(path) as saved:
                    saved.verify()
                    if saved.format != "PNG" or saved.size != size:
                        raise RuntimeError(f"Unexpected output format or dimensions: {path}")
                print(f"{path} | {size[0]} x {size[1]} PNG")


if __name__ == "__main__":
    main()
