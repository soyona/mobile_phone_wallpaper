"""Extract independently compositable hand layers from the calibrated hand2.jpg."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
REFERENCE_SIZE = (1284, 1284)
SCENE_SIZE = (1440, 1920)
SCALE = 1.46
OFFSET = (-211, 1920 - REFERENCE_SIZE[1] * SCALE)


def silhouette(start, curves):
    """Sample the photographed grip contour before antialiasing the matte."""
    point = np.array(start)
    points = [point]
    t = np.linspace(0, 1, 48)[1:, None]
    for curve in curves:
        a, b, end = np.array(curve).reshape(3, 2)
        points.extend((1-t)**3*point + 3*t*(1-t)**2*a + 3*t*t*(1-t)*b + t**3*end)
        point = end
    mask = Image.new('L', tuple(n * 3 for n in REFERENCE_SIZE))
    ImageDraw.Draw(mask).polygon([tuple(p * 3) for p in points], fill=255)
    return np.asarray(mask.resize(REFERENCE_SIZE, Image.Resampling.LANCZOS)) / 255


def save_layer(rgb, alpha, path):
    layer = Image.fromarray(np.dstack((rgb, 255 * alpha)).clip(0, 255).round().astype('uint8'))
    layer = layer.transform(
        SCENE_SIZE, Image.Transform.AFFINE,
        (1/SCALE, 0, -OFFSET[0]/SCALE, 0, 1/SCALE, -OFFSET[1]/SCALE),
        Image.Resampling.BICUBIC,
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    layer.save(path, optimize=True)


def build(reference):
    with Image.open(reference) as photo:
        if photo.size != REFERENCE_SIZE:
            raise ValueError('Expected the calibrated 1284 × 1284 hand2.jpg')
        rgb = np.asarray(photo.convert('RGB'), dtype=np.float32)
    view = json.loads((ROOT/'scenes.json').read_text(encoding='utf-8'))['views']['handheld-bottom']
    y, x = np.ogrid[:1284, :1284]
    # Sample the visible palm only, following the rail where it obscures the hand.
    palm = silhouette((832, 908), [
        (916, 935, 994, 1005, 1065, 1050), (1070, 1140, 1042, 1225, 1038, 1285),
        (890, 1285, 720, 1285, 600, 1285), (606, 1190, 615, 1100, 690, 1053),
        (670, 1027, 658, 1000, 652, 982), (700, 982, 749, 982, 776, 980),
        (810, 976, 832, 948, 832, 908),
    ])
    # Unmix neutral white spill from the photographed silhouette.
    coverage = np.clip((253 - rgb[:, :, 0]) / 105, 0, 1)
    clean = (rgb - 253 * (1 - coverage[..., None])) / np.maximum(coverage[..., None], .01)
    save_layer(clean, palm * coverage, ROOT/view['handUnderlay'])

    # Trace the thumb separately along the edge that touches the display.
    thumb = silhouette((641, 919), [
        (645, 894, 664, 875, 683, 876), (704, 873, 723, 881, 735, 899),
        (758, 924, 768, 946, 778, 971), (786, 991, 793, 1008, 802, 1027),
        (768, 1047, 725, 1056, 693, 1051), (675, 1026, 661, 994, 654, 973),
        (646, 951, 639, 935, 641, 919),
    ])
    matte = Image.fromarray((thumb * 255).round().astype('uint8'))
    thumb = np.asarray(matte.filter(ImageFilter.MinFilter(3))) / 255
    # Reject the red display pixels mixed into the photographed thumb edge.
    thumb *= np.clip((66 - (rgb[:, :, 0] - rgb[:, :, 1])) / 20, 0, 1)
    # Below the rail the identical palm pixels continue the grip.
    thumb *= np.clip((1022 - y) / 25, 0, 1)
    thumb = np.where((y >= 982) & (x < 715), thumb * coverage, thumb)
    thumb_rgb = np.where(((y >= 982) & (x < 715))[..., None], clean, rgb)
    save_layer(thumb_rgb, thumb, ROOT/view['handOverlay'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    build(parser.parse_args().reference)
