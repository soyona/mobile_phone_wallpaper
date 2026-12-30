"""Check single-phone screen registration with synthetic inputs only."""
import argparse
import hashlib
import importlib.util
from pathlib import Path
import tempfile
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw, ImageChops, ImageFilter


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


HERE = Path(__file__).resolve().parent
pub = module('publication', HERE / 'compose-publication.py')
scene = pub.m


def pattern(size):
    # Off-centre coloured ticks, odd dimensions and high frequencies expose
    # subpixel shifts even when a centred circle alone would hide them.
    width, height = size
    noise = np.random.default_rng(71).integers(0, 150, (height, width), dtype=np.uint8)
    image = Image.fromarray(noise).convert('RGB')
    draw = ImageDraw.Draw(image)
    for x in range(0, width, 37):
        draw.line((x, 0, x, height), 'white')
    for y in range(0, height, 43):
        draw.line((0, y, width, y), 'cyan')
    for r in (35, 87, 169, 229):
        x, y = width // 2, height // 2
        draw.ellipse((x-r, y-r, x+r, y+r), outline='yellow', width=4)
    for inset, color in enumerate(('red', 'blue', 'green', 'magenta')):
        draw.rectangle((inset*5, inset*5, width-1-inset*5, height-1-inset*5),
                       outline=color, width=5)
    return image


def reference(profile, color):
    """Project the physical mask independently of the borderless code."""
    view = scene.VIEWS['front']
    with Image.open(scene.bezel_path(view, color)) as f:
        alpha = f.getchannel('A')
    with Image.open(scene.ROOT / view['mask']) as f:
        mask = f.convert('L')
    screen = ImageChops.darker(mask, ImageChops.invert(alpha))
    # Only pixels with a fully opaque texture throughout the Lanczos support
    # can be equal. Derive the support from the two actual scale factors.
    valid = screen.point(lambda p: 255 if p == 255 else 0)
    # The aperture is common to both variants, including its blended rim.
    cam = scene.D['cameraAssembly']['aperture']
    x, y = cam['x'], cam['y']
    valid.paste(255, (x-4, y-4, x+cam['width']+4, y+cam['height']+4))
    if profile == 'master-9x16':
        return valid, None
    bounds = ImageChops.lighter(alpha, mask).getbbox()
    w, h = pub.PROFILES['master-3x4']
    config = scene.SC['publicationFraming']['front']
    bw, bh = bounds[2]-bounds[0], bounds[3]-bounds[1]
    scale = min(w*config['maxWidth']/bw, h*config['maxHeight']/bh)
    size = round(bw*scale), round(bh*scale)
    xy = (w-size[0])//2, round(h*config['centerY']-size[1]/2)
    safe = Image.new('L', (w, h))
    # MinFilter after nearest projection, with one extra sample for rounding.
    reduced = valid.crop(bounds).resize(size, Image.Resampling.NEAREST)
    safe.paste(reduced.filter(ImageFilter.MinFilter(9)), xy)
    target = pub.PROFILES[profile]
    if safe.size != target:
        safe = safe.resize(target, Image.Resampling.NEAREST).filter(ImageFilter.MinFilter(9))
    return safe, (bounds, size, xy)


def check(folder, profile, fit, color, lock, source):
    valid, expected = reference(profile, color)
    base, placements = [], []
    apply = pub.lockscreen.apply
    place = scene.fit_publication_layer

    def capture(image, **options):
        base.append((image.size, hashlib.sha256(image.tobytes()).digest()))
        return apply(image, **options)

    def trace(canvas, layer, framing, **kwargs):
        scaled, xy = place(canvas, layer, framing, **kwargs)
        placements.append((layer.size, scaled.size, xy))
        return scaled, xy

    options = dict(screen_mode='lockscreen' if lock else 'wallpaper',
                   date='Dec 30', time='22:00')
    images = []
    with patch.object(pub.lockscreen, 'apply', capture), \
            patch.object(scene, 'fit_publication_layer', trace):
        for view in ('front', 'front-borderless'):
            output = folder / (view + '.png')
            pub.compose([source], output, view=view, profile=profile, fit=fit, color=color,
                        background='gallery-neutral-gray', **options)
            with Image.open(output) as image:
                images.append(image.convert('RGB'))
    if len(base) != 2 or base[0] != base[1] or base[0][0] != scene.DISPLAY:
        raise AssertionError('Different fitted screen pixels')
    if expected:
        (l, t, r, b), size, xy = expected
        if placements != [((r-l, b-t), size, xy)] * 2:
            raise AssertionError(placements)
    if any(img.size != valid.size for img in images):
        raise AssertionError('Unexpected output dimensions')
    count = valid.histogram()[255]
    if count < valid.width * valid.height * .25:
        raise AssertionError('Insufficient mask coverage')
    diff = ImageChops.difference(*images)
    diff.paste((0, 0, 0), mask=ImageChops.invert(valid))
    if diff.getbbox():
        raise AssertionError((profile, fit, color, lock, diff.getbbox(), diff.getextrema()))
    print('PASS', profile, fit, color, 'lock' if lock else 'plain', count, flush=True)


def check_edges(folder):
    """Check native coverage and lens detail without using the composition helper."""
    d = scene.D
    x, y = d['screen']['x'], d['screen']['y']
    w, h = scene.DISPLAY
    rect = (x, y, x+w, y+h)
    camera = d['cameraAssembly']['aperture']
    u, v = camera['x'], camera['y']
    aperture = (u, v, u+camera['width'], v+camera['height'])
    native = module('studio_native', HERE / 'compose.py')
    for color, value in zip(('silver', 'black'), ('white', 'black')):
        source = folder / (value + '.png')
        Image.new('RGB', (w//2, h//2), value).save(source)
        screen, frame, _ = native.native_layers(source, 'contain', color)
        background = Image.new('RGBA', frame.size, 'white')
        framed = native.composite_native(background, screen, frame)
        bare = scene.screen_with_camera(screen, framed)
        # No rails outside the screen and no shadow baked into the texture.
        if bare.getchannel('A').getbbox() != rect:
            raise AssertionError('Unexpected screen extent')
        if ImageChops.difference(bare.crop(aperture),
                                 framed.crop(aperture)).getbbox(alpha_only=False):
            raise AssertionError('Camera changed')
        mask = screen.getchannel('A').crop(rect)
        actual = bare.getchannel('A').crop(rect)
        delta = ImageChops.difference(mask, actual)
        delta.paste(0, (u-x-4, v-y-4, aperture[2]-x+4, aperture[3]-y+4))
        if delta.getbbox():
            raise AssertionError('Corner or edge coverage changed')
        strip = bare.crop((x, y+h//2, x+w, y+h//2+1)).convert('RGB')
        if ImageChops.difference(strip, Image.new('RGB', strip.size, value)).getbbox():
            raise AssertionError('Screen edge colour changed')
        check(folder, 'xhs', 'cover', color, False, source)


def check_defaults(folder):
    source = folder / 'defaults.png'
    pattern((501, 891)).save(source)
    for view, fit in [('front', 'cover'), ('front-borderless', 'contain')]:
        images = []
        for mode in (None, fit):
            path = folder / (view + '.png')
            pub.compose([source], path, view=view, fit=mode)
            with Image.open(path) as image:
                images.append(image.convert('RGB'))
        if ImageChops.difference(*images).getbbox():
            raise AssertionError('Default fit changed: ' + view)
    print('PASS legacy defaults')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full', action='store_true', help='Exercise all profiles and finishes')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='studio-front-') as temp:
        folder = Path(temp)
        if args.full:
            check_edges(folder)
            check_defaults(folder)
        source = folder / 'grid.png'
        for index, profile in enumerate(pub.PROFILES if args.full else ['xhs']):
            for j, fit in enumerate(('contain', 'cover')):
                pattern(((901, 1951), (723, 1281), (927, 2221))[(index+j) % 3]).save(source)
                for lock in (False, True):
                    color = scene.COLORS[(index+2*j+int(lock)) % len(scene.COLORS)]
                    check(folder, profile, fit, color, lock, source)


if __name__ == '__main__':
    main()

