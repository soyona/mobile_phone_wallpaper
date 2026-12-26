"""Publication-only © less signature. Coordinates refer to the fitted artwork."""
import json
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

BRAND = Path(__file__).resolve().parents[1] / "library" / "brand"
CONFIG = json.loads((BRAND / "watermark.json").read_text(encoding="utf-8-sig"))


@lru_cache(maxsize=32)
def alpha_mask(width, opacity):
    with Image.open(BRAND / "watermark.png") as asset:
        height = max(1, round(width * asset.height / asset.width))
        alpha = asset.getchannel("A").resize((width, height), Image.Resampling.LANCZOS)
    return alpha.point(lambda a: round(a * opacity))


def sample(image):
    return np.asarray(ImageOps.contain(image.convert("L"), (320, 320), Image.Resampling.BOX),
                      dtype=np.float32)


def choose(samples, position, color, ratio, side):
    # Look for quiet detail near a transition, away from the focal centre.
    candidates = [(x, y) for x in (.64, .36, .74, .26, .82, .18)
                  for y in (.70, .77, .63, .55, .43, .32, .84)]
    if side == "left":
        candidates = [(x, y) for x, y in candidates if x <= .36]
    elif side == "right":
        candidates = [(x, y) for x, y in candidates if x >= .64]
    if position != "auto":
        candidates = [position]
    best = None
    for x, y in candidates:
        means, textures, surroundings = [], [], []
        for frame in samples:
            h, w = frame.shape
            cx, cy = round(x*w), round(y*h)
            dx, dy = max(2, round(w*ratio/2)), max(1, round(w*ratio*.15))
            patch = frame[max(0, cy-dy):cy+dy+1, max(0, cx-dx):cx+dx+1]
            surrounding = frame[max(0, cy-4*dx):cy+4*dx, max(0, cx-4*dx):cx+4*dx]
            means.append(float(patch.mean()))
            textures.append(float(patch.std()))
            surroundings.append(float(surrounding.std()))
        texture = max(textures)
        distance = abs(x - .64) + abs(y - .77)
        score = texture + np.ptp(means) * .4 + 6 * distance - min(4, np.mean(surroundings)) * .3
        if best is None or score < best[0]:
            best = score, [x, y], float(np.mean(means)), texture
    _, point, brightness, texture = best
    if color == "auto":
        color = "white" if brightness < 128 else "black"
    return point, color, texture


class Watermark:
    """Resolve once per screen, then reuse the same settings for every frame."""

    def __init__(self, settings=None):
        if settings is None:
            settings = {}
        if not isinstance(settings, dict) or set(settings) - {"position", "color", "opacity", "widthRatio"}:
            raise ValueError("Expected watermark position, color, opacity or widthRatio")
        self.options = CONFIG | settings
        self.resolved = None
        self.display_width = None
        self.side = None
        self.input_number = 1
        self.fixed_opacity = "opacity" in settings
        position = self.options["position"]
        if position != "auto" and not (isinstance(position, list) and len(position) == 2 and
                                       all(type(v) in (float, int) and 0 < v < 1 for v in position)):
            raise ValueError("Watermark position must be auto or [x,y] within (0,1)")
        if self.options["color"] not in ("auto", "white", "black"):
            raise ValueError("Unknown watermark color")
        for key, low, high in (("opacity", CONFIG["minOpacity"], CONFIG["maxOpacity"]),
                               ("widthRatio", .04, .15)):
            value = self.options[key]
            if type(value) not in (float, int) or not low <= value <= high:
                raise ValueError(f"{key} must be between {low} and {high}")

    def resolve(self, samples):
        opts = self.options
        point, color, texture = choose(samples, opts["position"], opts["color"], opts["widthRatio"], self.side)
        opacity = opts["opacity"]
        if not self.fixed_opacity and texture > 8:
            opacity = min(CONFIG["maxOpacity"], opacity + .005)
        self.resolved = dict(position=point, color=color, opacity=opacity, widthRatio=opts["widthRatio"])
        print(f"Watermark input {self.input_number}", json.dumps(self.resolved))

    def apply(self, image):
        if not CONFIG["enabled"]:
            return image
        width_limit = self.display_width or image.width
        if round(width_limit * self.options["widthRatio"]) < CONFIG["minWidthPx"]:
            print(f"Watermark input {self.input_number} skipped: small display", width_limit)
            return image
        if self.resolved is None:
            self.resolve([sample(image)])
        spec = self.resolved
        width = round(image.width * spec["widthRatio"])
        mask = alpha_mask(width, spec["opacity"])
        x, y = spec["position"]
        left = round(x * image.width - width/2)
        top = round(y * image.height - mask.height/2)
        if min(left, top, image.width-left-width, image.height-top-mask.height) < 0:
            raise ValueError("Watermark crosses the artwork boundary")
        ink = 255 if spec["color"] == "white" else 0
        image.paste((ink, ink, ink), (left, top), mask)
        return image


def for_inputs(settings, count):
    if isinstance(settings, list):
        if len(settings) != count:
            raise ValueError("Expected one watermark setting per input")
    else:
        settings = [settings] * count
    marks = []
    for number, item in enumerate(settings, 1):
        mark = item if isinstance(item, Watermark) else Watermark(item)
        mark.input_number = number
        marks.append(mark)
    return marks
