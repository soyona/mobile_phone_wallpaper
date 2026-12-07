"""Create the opaque canvas behind the device and other scene layers."""
import numpy as np
from PIL import Image, ImageColor


BACKGROUND_HELP = "Solid canvas color (e.g. #E6E8EC), charcoal-soft-light, or white-soft-light"


def create_canvas(size, background):
    style = background.lower()
    if style not in ("charcoal-soft-light", "white-soft-light"):
        return Image.new("RGBA", size, ImageColor.getcolor(background, "RGBA"))

    width, height = size
    x = np.linspace(0, 1, width)
    y = np.linspace(0, 1, height)[:, None]
    if style == "charcoal-soft-light":
        distance = 1080 * x - (229 - 0.30 * (1440 * y - 408))
        beam = np.exp(-0.5 * (distance / 151)**2 - 0.5 * ((1440 * y - 470) / 490)**2)
        ambient = np.exp(-0.5 * (((1080 * x - 540) / 450)**2 + ((1440 * y - 675) / 580)**2))
        rgb = (np.array([12, 12, 14]) + beam[..., None] * np.array([25, 25, 26])
               + ambient[..., None] * np.array([7, 7, 8]))
    else:
        falloff = 16 * x**3 + 11 * y**5 + 21 * x**4 * np.exp(-0.5 * ((y - .72) / .24)**2)
        level = 254 - falloff
        rgb = np.stack((level, level, level - 2 * x * y), axis=-1)
    return Image.fromarray(np.rint(rgb).astype(np.uint8)).convert("RGBA")
