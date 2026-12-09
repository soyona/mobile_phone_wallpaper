"""Independently drawn iPhone Duo front views."""
import json
import os
from pathlib import Path

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter, ImageOps

import lockscreen

CONFIG = json.loads((Path(__file__).resolve().parents[1] / 'iphone-duo.json').read_text(encoding='utf-8'))
VIEWS = {
    'outer-closed-portrait': ('outer-closed-portrait', 0),
    'outer-closed-landscape': ('outer-closed-portrait', 90),
    'inner-open-portrait': ('inner-open-portrait', 0),
    'inner-open-landscape': ('inner-open-portrait', 90),
}
COLORS = CONFIG['colors']
LOCAL_BEZEL = Path(__file__).resolve().parents[3] / 'Apple' / 'iPhone-Duo' / 'official' / 'outer-closed-portrait-star-white.png'


def official_outer_bezel_path():
    override = os.environ.get('STUDIO01_IPHONE_DUO_BEZEL')
    return Path(override).expanduser() if override else LOCAL_BEZEL


def load_official_outer_bezel():
    path = official_outer_bezel_path()
    try:
        with Image.open(path) as image:
            if image.format != 'PNG':
                raise ValueError(f'iPhone Duo bezel must be a PNG: {path}')
            return image.convert('RGBA')
    except FileNotFoundError as error:
        raise ValueError(
            f'Missing local iPhone Duo bezel: {path}. See '
            'library/devices/Apple/iPhone-Duo/README.md, or set STUDIO01_IPHONE_DUO_BEZEL to the official PNG.'
        ) from error


def official_screen_mask(bezel, geometry):
    if bezel.size != tuple(geometry['size']):
        raise ValueError(f'iPhone Duo bezel must be {tuple(geometry["size"])} pixels')
    x, y, right, bottom = geometry['screen']
    opening = bezel.getchannel('A').point(lambda v: 255 if v < 255 else 0)
    ImageDraw.floodfill(opening, ((x + right)//2, (y + bottom)//2), 127)
    mask = opening.point(lambda v: 255 if v == 127 else 0)
    if mask.getbbox() != tuple(geometry['screen']):
        raise ValueError('iPhone Duo bezel screen opening does not match the official portrait PNG')
    return mask.crop(geometry['screen'])


def embed_official_screen(bezel, screen, geometry):
    bounds = tuple(geometry['screen'])
    mask = official_screen_mask(bezel, geometry)
    content = screen.convert('RGBA')
    content.alpha_composite(bezel.crop(bounds))
    result = bezel.copy()
    result.paste(content, bounds[:2], mask)
    return result


def smooth_curve(knots):
    slopes = [(x1-x0)/(y1-y0) for (y0, x0), (y1, x1) in zip(knots, knots[1:])]
    tangents = [slopes[0]]
    for a, b in zip(slopes, slopes[1:]):
        tangents.append(2*a*b/(a+b) if a*b > 0 else 0)
    tangents.append(0)
    for i, ((y0, x0), (y1, x1)) in enumerate(zip(knots, knots[1:])):
        span = y1-y0
        for y in range(y0, y1):
            t = (y-y0)/span
            u = 1-t
            x = (u*u*(1+2*t)*x0 + t*t*(3-2*t)*x1
                 + span*u*t*(u*tangents[i] - t*tangents[i+1]))
            yield y, x
    yield from knots[-1:]


def contour(draw, box, radii, color, right_curve=None):
    left, top, right, bottom = box
    if isinstance(radii, int):
        draw.rounded_rectangle((left, top, right - 1, bottom - 1), radii, color)
        return
    small, large = radii
    if right_curve:
        # Scale the measured corner for each inset of the metal profile.
        scale = large / right_curve[-1][0]
        upper = [(right - 1 - round(dx * scale), top + round(dy * scale))
                 for dy, dx in smooth_curve(right_curve)]
        lower = [(x, bottom - 1 - (y - top)) for x, y in reversed(upper)]
        draw.polygon([(left + small, top), *upper, *lower, (left + small, bottom - 1)], color)
        draw.rounded_rectangle((left, top, left + 3 * small, bottom - 1), small, color)
        return
    draw.rounded_rectangle((left, top, right - 1, bottom - 1), large, color)
    draw.rounded_rectangle((left, top, right - large, bottom - 1), small, color)
    draw.rectangle((left + small, top, right - large, bottom - 1), color)


def bevel(draw, box, radii, stops, right_curve=None):
    for inset, color in enumerate(stops):
        l, t, r, b = box
        rounded = tuple(max(1, radius - inset) for radius in radii)
        contour(draw, (l + inset, t + inset, r - inset, b - inset), rounded, color, right_curve)


def bevel_colors(anchors):
    colors = []
    for (start, first), (end, last) in zip(anchors, anchors[1:]):
        rgb_start = ImageColor.getrgb(first)
        rgb_end = ImageColor.getrgb(last)
        for offset in range(end - start):
            weight = offset / (end - start)
            colors.append(tuple(round(a + (b - a) * weight) for a, b in zip(rgb_start, rgb_end)))
    return [*colors, anchors[-1][1]]


def balance_right_corners(surface, box, radius):
    _, top, right, bottom = box
    fade = 52
    extent = radius + fade
    left = right - extent
    upper = surface.crop((left, top, right, top + extent))
    lower = surface.crop((left, bottom - extent, right, bottom)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    common = Image.blend(upper, lower, .5)
    linear = Image.linear_gradient('L').resize((1, fade))
    horizontal = Image.new('L', (extent, extent), 255)
    vertical = horizontal.copy()
    horizontal.paste(linear.transpose(Image.Transpose.ROTATE_90).resize((fade, extent)), (0, 0))
    vertical.paste(linear.transpose(Image.Transpose.FLIP_TOP_BOTTOM).resize((extent, fade)), (0, radius))
    coverage = ImageChops.multiply(horizontal, vertical)
    surface.paste(common, (left, top), coverage)
    surface.paste(common.transpose(Image.Transpose.FLIP_TOP_BOTTOM), (left, bottom - extent),
                  coverage.transpose(Image.Transpose.FLIP_TOP_BOTTOM))


def outer_metal(device, geo, color):
    box = geo['body']
    l, t, r, b = box
    profiles = CONFIG['outerMetalProfiles'][color]
    # These sectors cross the bevel near the diagonal of each corner.
    depth = 320
    sectors = {
        'bottom': [(0, device.height), (device.width, device.height),
                   (device.width, b - depth), (0, b - depth)],
        'left': [(0, t - l), (l + depth, t + depth),
                 (l + depth, b - depth), (0, b + l)],
        'right': [(device.width, t + r - device.width), (r - depth, t + depth),
                  (r - depth, b - depth), (device.width, b + device.width - r)],
    }
    surface = Image.new('RGBA', device.size)
    bevel(ImageDraw.Draw(surface), box, geo['bodyRadius'],
          bevel_colors(profiles['top']), geo['bodyRightCurve'])
    for side, points in sectors.items():
        layer = Image.new('RGBA', device.size)
        bevel(ImageDraw.Draw(layer), box, geo['bodyRadius'],
              bevel_colors(profiles[side]), geo['bodyRightCurve'])
        mask = Image.new('L', device.size)
        ImageDraw.Draw(mask).polygon(points, fill=255)
        surface.paste(layer, (0, 0), mask.filter(ImageFilter.GaussianBlur(22)))
    balance_right_corners(surface, box, geo['bodyRadius'][1])
    device.alpha_composite(surface)


def outer_frame(device, geo, color):
    draw = ImageDraw.Draw(device)
    metal, light, rail = COLORS[color]
    edge = '#62615f'
    contact = '#302e2a'
    hinge_stops = bevel_colors(CONFIG['outerMetalProfiles'][color]['hinge'])
    bevel(draw, geo['hinge'], (30, 30), hinge_stops)
    for box in geo['buttons']:
        bevel(draw, box, (6, 6), [contact, edge, rail, light, metal])
    outer_metal(device, geo, color)
    left, top, right, bottom = geo['body']
    seam = '#a29d93'
    for y, limit, xs in ((top + 3, top + 19, (314, 1238)),
                         (bottom - 19, bottom - 4, (550, 998))):
        for x in xs:
            draw.rectangle((x, y, x + 20, limit), seam)
            draw.line((x, y, x, limit), fill=contact)
            draw.line((x + 20, y, x + 20, limit), fill=metal)
    for y in (299, top + bottom - 22 - 299):
        draw.rectangle((right - 19, y, right - 3, y + 21), seam)
        draw.line((right - 19, y, right - 3, y), fill=contact)


def draw_camera(draw, cx, cy, radius):
    # A black isolation ring keeps wallpapers out of the optical opening.
    draw.ellipse((cx - 53, cy - 54, cx + 53, cy + 54), '#010102')
    for r, tone in ((radius, '#101016'), (radius - 3, '#15151d'), (19, '#171720'),
                    (13, '#111119'), (10, '#20253a'), (7, '#111523'), (4, '#090b10')):
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), tone)
    draw.arc((cx - 10, cy - 10, cx + 10, cy + 10), 200, 295, fill='#534126', width=2)
    draw.arc((cx - 7, cy - 7, cx + 7, cy + 7), 10, 115, fill='#46547f', width=2)


def render(path, view, fit, color, **screen_options):
    base, rotation = VIEWS[view]
    geometry = CONFIG['views'][base]
    _, highlight, rail = COLORS[color]
    x, y, right, bottom = geometry['screen']
    width, height = right - x, bottom - y
    screen_size = (height, width) if rotation else (width, height)
    with Image.open(path) as source:
        wallpaper = ImageOps.exif_transpose(source).convert('RGBA')
    resize = ImageOps.fit if fit == 'cover' else ImageOps.contain
    wallpaper = resize(wallpaper, screen_size, Image.Resampling.LANCZOS)
    screen = Image.new('RGBA', screen_size, 'black')
    screen.alpha_composite(wallpaper, ((screen.width - wallpaper.width) // 2,
                                       (screen.height - wallpaper.height) // 2))
    if view == 'outer-closed-portrait':
        if screen_options.get('clock_font') is None:
            screen_options['clock_font'] = 'sans'
        screen_options['layout_overrides'] = CONFIG['outerLockscreen']
    screen = lockscreen.apply(screen, **screen_options)
    if view == 'outer-closed-portrait':
        device = embed_official_screen(load_official_outer_bezel(), screen, geometry)
        return device.crop(device.getchannel('A').getbbox())
    device = Image.new('RGBA', tuple(geometry['size']))
    draw = ImageDraw.Draw(device)
    left, top, right, bottom = geometry['body']
    radius = geometry['bodyRadius']
    if 'hinge' in geometry:
        outer_frame(device, geometry, color)
    else:
        metal = (left, top, right - 1, bottom - 1)
        draw.rounded_rectangle(metal, radius, rail, outline=highlight, width=3)
        draw.rounded_rectangle((left + 12, top + 12, right - 13, bottom - 13),
                               radius - 12, '#111317')
    mask = Image.new('L', (width, height))
    contour(ImageDraw.Draw(mask), (0, 0, width, height), geometry['screenRadius'], 255,
            geometry.get('screenRightCurve'))
    if rotation:
        screen = screen.transpose(Image.Transpose.ROTATE_270)
    device.paste(screen, (x, y), mask)
    if 'camera' in geometry:
        draw_camera(draw, *geometry['camera'])
    if rotation:
        device = device.transpose(Image.Transpose.ROTATE_90)
    return device.crop(device.getchannel('A').getbbox())
