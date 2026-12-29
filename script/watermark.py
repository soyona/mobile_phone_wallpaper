"""Publication-only © less signature. Coordinates refer to the fitted artwork."""
import json
from functools import lru_cache
from pathlib import Path

from PIL import Image

BRAND = Path(__file__).resolve().parents[1] / "library" / "brand"
CONFIG = json.loads((BRAND / "watermark.json").read_text(encoding="utf-8-sig"))


@lru_cache(maxsize=32)
def alpha_mask(width, opacity):
    with Image.open(BRAND / "watermark.png") as asset:
        height = max(1, round(width * asset.height / asset.width))
        alpha = asset.getchannel("A").resize((width, height), Image.Resampling.LANCZOS)
    return alpha.point(lambda a: round(a * opacity))


class Watermark:
    """Apply the same configured signature to every fitted frame."""

    def __init__(self, settings=None):
        if settings is None:
            settings = {}
        if not isinstance(settings, dict) or set(settings) - {"position", "color", "opacity", "widthRatio"}:
            raise ValueError("Expected watermark position, color, opacity or widthRatio")
        self.options = CONFIG | settings
        self.resolved = None
        self.display_width = None
        self.input_number = 1
        # Older display settings used "auto" to request the project defaults.
        for key in ("position", "color"):
            if self.options[key] == "auto":
                self.options[key] = CONFIG[key]
        position = self.options["position"]
        if not (isinstance(position, list) and len(position) == 2 and
                all(type(v) in (float, int) and 0 < v < 1 for v in position)):
            raise ValueError("Watermark position must be [x,y] within (0,1)")
        if self.options["color"] not in ("white", "black"):
            raise ValueError("Unknown watermark color")
        for key, low, high in (("opacity", CONFIG["minOpacity"], CONFIG["maxOpacity"]),
                               ("widthRatio", .04, .15)):
            value = self.options[key]
            if type(value) not in (float, int) or not low <= value <= high:
                raise ValueError(f"{key} must be between {low} and {high}")

    def apply(self, image):
        if not CONFIG["enabled"]:
            return image
        width_limit = self.display_width or image.width
        if round(width_limit * self.options["widthRatio"]) < CONFIG["minWidthPx"]:
            print(f"Watermark input {self.input_number} skipped: small display", width_limit)
            return image
        if self.resolved is None:
            keys = ("position", "color", "opacity", "widthRatio")
            self.resolved = {key: self.options[key] for key in keys}
            print(f"Watermark input {self.input_number}", json.dumps(self.resolved))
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
