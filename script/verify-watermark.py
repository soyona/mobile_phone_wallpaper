"""Check publication coverage, artwork fidelity and reusable live placement."""
import hashlib
import importlib.util
import io
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

from PIL import Image, ImageChops

import watermark

STUDIO = Path(__file__).resolve().parents[1] / "library/devices/Generic/Studio-01/source"
sys.path.insert(0, str(STUDIO))
spec = importlib.util.spec_from_file_location("publication", STUDIO / "compose-publication.py")
publication = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publication)


def check_signature():
    for shade in (8, 239):
        base = Image.new("RGB", (1000, 1500), (shade,) * 3)
        mark = watermark.Watermark()
        result = mark.apply(base.copy())
        assert mark.resolved["color"] == watermark.CONFIG["color"]
        assert mark.resolved["position"] == watermark.CONFIG["position"]
        assert mark.resolved["opacity"] == watermark.CONFIG["opacity"]
        assert ImageChops.difference(base, result).getbbox()
        assert result.tobytes() == watermark.Watermark(mark.resolved).apply(base.copy()).tobytes()
        settings = mark.resolved.copy()
        mark.apply(Image.new("RGB", base.size, "white"))
        assert mark.resolved == settings
        jpeg = io.BytesIO()
        result.save(jpeg, "JPEG", quality=85)
        jpeg.seek(0)
        with Image.open(jpeg) as compressed:
            assert compressed.convert("L").getextrema()[0] < compressed.convert("L").getextrema()[1]
    noisy = Image.effect_noise((1000, 1500), 100).convert("RGB")
    legacy = watermark.Watermark({"position": "auto", "color": "auto"})
    legacy.apply(noisy)
    assert legacy.resolved == settings
    small = Image.new("RGB", (200, 400))
    assert not watermark.Watermark().apply(small).getbbox()


def check_publications(folder):
    phone, tablet, laptop = [folder / f"{name}.png" for name in ("phone", "tablet", "laptop")]
    for path, size in zip((phone, tablet, laptop), ((856, 1852), (800, 600), (960, 600))):
        Image.new("RGB", size, "#181818").save(path)
    hashes = [hashlib.sha256(p.read_bytes()).digest() for p in (phone, tablet, laptop)]
    cases = {
        "ipad-borderless": [tablet],
        "macbook-borderless": [laptop],
        "iphone-ipad-borderless": [phone, tablet],
        "macbook-iphone-ipad-borderless": [laptop, phone, tablet],
        "outer-closed-portrait": [phone],
    }
    for view, data in publication.m.VIEWS.items():
        if not data.get("internal"):
            cases[view] = [phone] * data["count"]
    for view in publication.iphone_duo.VIEWS:
        cases[view] = [phone]
    assert set(publication.WALLPAPER_VIEWS) <= cases.keys()
    for view, paths in cases.items():
        device = "iphone-duo" if view in publication.iphone_duo.VIEWS else "studio-01"
        dest = folder / "test.png"
        marks = watermark.for_inputs(None, len(paths))
        publication.compose(paths, dest, view=view, device=device, watermark_settings=marks)
        for mark in marks:
            assert mark.resolved or (mark.display_width and
                                     round(mark.display_width * mark.options["widthRatio"]) <
                                     watermark.CONFIG["minWidthPx"]), view
        if view in ("front-borderless", "ipad-borderless", "front", "outer-closed-portrait"):
            plain = folder / "plain.png"
            with patch.dict(watermark.CONFIG, enabled=False):
                publication.compose(paths, plain, view=view, device=device)
            with Image.open(dest) as signed, Image.open(plain) as clean:
                x, y, right, bottom = ImageChops.difference(signed, clean).getbbox()
                assert 0 < right-x < 110 and 0 < bottom-y < 40, view
    with patch.object(watermark.Watermark, "apply", side_effect=AssertionError("double signature")):
        publication.compose([phone], dest, screen_mode="lockscreen")
    assert hashes == [hashlib.sha256(p.read_bytes()).digest() for p in (phone, tablet, laptop)]


if __name__ == "__main__":
    check_signature()
    with tempfile.TemporaryDirectory() as folder:
        check_publications(Path(folder))
    print("PASS: publication watermarks, JPEG, lock-screen exclusion and source integrity")
