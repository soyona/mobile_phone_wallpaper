"""Create the opaque canvas behind the device and other scene layers."""
import numpy as np
from PIL import Image, ImageColor


BACKGROUND_HELP = (
    "Solid canvas color (e.g. #E6E8EC), charcoal-soft-light, white-soft-light, "
    "studio-warm-gradient, or gallery-neutral-gray"
)

_B1208_STYLES = ("studio-warm-gradient", "gallery-neutral-gray")


def _b1208_canvas(size, style):
    width, height = size
    x = np.linspace(0, 1, width, dtype=np.float32)[None, :]
    y = np.linspace(0, 1, height, dtype=np.float32)[:, None]
    if style == "studio-warm-gradient":
        stops = [0, .28, .54, .76, 1]
        colors = np.array([[222, 222, 220], [221, 220, 216], [180, 184, 187],
                           [115, 125, 135], [52, 61, 73]])
        glow = np.exp(-.5 * ((x - .76) / .27)**2 - .5 * ((y - .30) / .22)**2)
        rgb = np.stack([
            np.interp(y[:, 0], stops, colors[:, channel])[:, None] + glow * lift
            for channel, lift in enumerate((20, 16, 11))
        ], axis=-1)
    else:
        level = 219 - 7 * y + 2 * np.exp(-.5 * ((x - .5) / .42)**2)
        rgb = level[..., None] + np.array([-2, 0, 1])

    # Match the approved B1208 render with repeatable sub-level dithering.
    noise = np.random.Generator(np.random.PCG64(1208)).uniform(-.5, .5, (height, width, 1))
    pixels = np.clip(np.rint(rgb + noise), 0, 255).astype(np.uint8)
    return Image.fromarray(pixels).convert("RGBA")


def create_canvas(size, background):
    style = background.lower()
    if style in _B1208_STYLES:
        return _b1208_canvas(size, style)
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
