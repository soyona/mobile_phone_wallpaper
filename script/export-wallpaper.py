"""Render exact-size PNG candidates for wallpaper review."""

import argparse
import workspace
import static_hd
import json
from pathlib import Path

from PIL import Image, ImageOps


SIZES = json.loads(Path(__file__).with_name("wallpaper-sizes.json").read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--delivery", choices=("4k", "8k", "2x", "dual"))
    parser.add_argument("--target", choices=SIZES, default="standard")
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--hd", choices=("auto", "off", "required"), default="auto")
    parser.add_argument("--point", type=int, nargs=2, action="append")
    parser.add_argument("--overwrite", action="store_true", help="Replace existing candidate files")
    args = parser.parse_args()

    try:
        args.output_dir = workspace.output(args.output_dir, [args.source], folder=True)
    except ValueError as exc:
        parser.error(str(exc))

    # Use unmarked candidates until the workflow's visual review is complete.
    sizes = SIZES[args.target]
    delivery = args.delivery or next(iter(sizes))
    if delivery not in sizes and (delivery != "dual" or len(sizes) < 2):
        parser.error(f"--target {args.target} supports --delivery {', '.join(sizes)}.")
    specs = tuple(sizes) if delivery == "dual" else (delivery,)
    outputs = [
        (args.output_dir / f"{args.source.stem}-{width}x{height}.png", (width, height))
        for width, height in (sizes[spec] for spec in specs)
    ]
    for path, _ in outputs:
        workspace.protect(path)
        if path.resolve() == args.source.resolve() or (path.exists() and path.samefile(args.source)):
            parser.error("Output would overwrite the original image.")
        if path.exists() and not args.overwrite:
            parser.error(f"Candidate exists: {path}. Use --overwrite to replace it.")
    for _, (width, height) in outputs:
        if any(not (0 <= x < width and 0 <= y < height) for x,y in args.point or []):
            parser.error(f"Inspection point outside {width} x {height}.")

    with Image.open(args.source) as original:
        with ImageOps.exif_transpose(original) as source:
            if source.mode not in ("RGB", "RGBA", "L", "LA"):
                parser.error("Provide a grayscale or RGB source image (with optional alpha).")
            args.output_dir.mkdir(parents=True, exist_ok=True)
            for path, size in outputs:
                with ImageOps.fit(source, size, Image.Resampling.LANCZOS) as result:
                    with path.open("wb" if args.overwrite else "xb") as output:
                        result.save(output, format="PNG", icc_profile=source.info.get("icc_profile"))
                with Image.open(path) as saved:
                    saved.verify()
                    if saved.format != "PNG" or saved.size != size:
                        raise RuntimeError(f"Unexpected output format or dimensions: {path}")
                print(f"{path} | {size[0]} x {size[1]} PNG")
                static_hd.build(source, path, size, args.hd, args.point)


if __name__ == "__main__":
    main()
