"""Check an 8-bit static PNG without modifying it."""

import argparse
import sys

import numpy as np
from PIL import Image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image")
    parser.add_argument("--black", nargs=4, type=int, action="append", required=True,
                        metavar=("LEFT", "TOP", "RIGHT", "BOTTOM"))
    args = parser.parse_args()
    with open(args.image, "rb") as stream:
        header = stream.read(25)
        stream.seek(0)
        with Image.open(stream) as image:
            if (image.format != "PNG" or header[24] != 8 or image.n_frames != 1
                    or image.getexif().get(274, 1) != 1):
                parser.error("Expected a single 8-bit PNG in display orientation.")
            for x, y, right, bottom in args.black:
                if not (0 <= x < right <= image.width and 0 <= y < bottom <= image.height):
                    parser.error("Empty or out-of-bounds background rectangle.")
            colored = transparent = nonblack = 0
            for top in range(0, image.height, 256):
                end = min(top + 256, image.height)
                pixels = np.asarray(image.crop((0, top, image.width, end)).convert("RGBA"))
                r, g, b, a = pixels.transpose(2, 0, 1)
                colored += np.count_nonzero((r != g) | (g != b))
                transparent += np.count_nonzero(a != 255)
                background = np.zeros(r.shape, dtype=bool)
                for x, y, right, bottom in args.black:
                    if y < end and bottom > top:
                        background[max(y-top, 0):bottom-top, x:right] = True
                nonblack += np.count_nonzero(background & ((r | g | b) != 0))
    print(f"colored={colored} nonblack_in_regions={nonblack} nonopaque={transparent}")
    if transparent:
        print("Transparency requires review on the intended background.")
    return int(bool(colored or nonblack or transparent))


if __name__ == "__main__":
    sys.exit(main())
