"""Original Studio-01 lock-screen graphics in local display coordinates."""
import json
from functools import lru_cache
from math import isqrt
from pathlib import Path
from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter, ImageFont, ImageStat

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "lockscreen.json").read_text(encoding="utf-8-sig"))
DEVICE = json.loads((ROOT / "device.json").read_text(encoding="utf-8-sig"))
MODES = ("wallpaper", "lockscreen")
CLOCK_STYLES = ("solid", "glass")
CLOCK_FONTS = tuple(CONFIG["clockFonts"])
CLOCK_WEIGHTS = tuple(CONFIG["clockWeights"])


def erode_rounded(mask, radius):
    """Erode a mask with a disk. The caller supplies a transparent border."""
    inner = mask
    horizontal = mask
    span = 0
    for y in range(radius, -1, -1):
        target_span = isqrt(radius * radius - y * y)
        while span < target_span:
            span += 1
            horizontal = ImageChops.darker(horizontal, ImageChops.offset(mask, span, 0))
            horizontal = ImageChops.darker(horizontal, ImageChops.offset(mask, -span, 0))
        inner = ImageChops.darker(inner, ImageChops.offset(horizontal, 0, y))
        if y:
            inner = ImageChops.darker(inner, ImageChops.offset(horizontal, 0, -y))
    return inner


@lru_cache(maxsize=32)
def load_font(role, size):
    candidates = {
        "label": ("segoeuib.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"),
        "cjk": ("msyhbd.ttc", "/System/Library/Fonts/PingFang.ttc",
                "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
                "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Bold.ttc"),
    }
    font_config = CONFIG["clockFonts"].get(role)
    for name in font_config["files"] if font_config else candidates[role]:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    if role == "label":
        return ImageFont.load_default(size=size)
    raise RuntimeError(f"No {role} font found. Tried: {font_config['files'] if font_config else candidates[role]}")


def text_mask(value, font):
    left, top, right, bottom = font.getbbox(value)
    mask = Image.new("L", (max(1, right-left), max(1, bottom-top)))
    ImageDraw.Draw(mask).text((-left, -top), value, font=font, fill=255)
    bounds = mask.getbbox()
    return mask.crop(bounds) if bounds else None


def stencil_curve_glyph(char, size):
    # Each outline uses a 100-unit digit height. Inner contours remove ink.
    outlines = {
        "9": (
            (255, (36, 0), [
                (14, 1, 0, 15, 0, 34), (0, 54, 15, 65, 32, 65),
                (44, 65, 53, 61, 59, 54), (58, 73, 49, 86, 36, 86),
                (27, 86, 21, 82, 18, 75), (17, 74, 16, 74, 14, 74),
                (4, 74), (0, 74, 2, 78, 3, 81), (8, 93, 20, 100, 36, 100),
                (61, 100, 75, 80, 75, 49), (75, 19, 62, 0, 36, 0),
            ]),
            (0, (36, 14), [
                (48, 14, 55, 23, 55, 33), (55, 44, 48, 51, 36, 51),
                (24, 51, 17, 44, 17, 33), (17, 23, 25, 14, 36, 14),
            ]),
        ),
        "2": (
            (255, (2, 31), [
                (-1, 31, 0, 28, 1, 25), (5, 10, 18, 0, 34, 0),
                (54, 0, 67, 12, 67, 28), (67, 43, 56, 54, 46, 64),
                (27, 85), (67, 85), (69, 85, 69, 86, 69, 88),
                (69, 97), (69, 99, 68, 100, 66, 100), (4, 100),
                (1, 100, 1, 98, 1, 96), (1, 89),
                (1, 88, 2, 87, 3, 86), (37, 51),
                (45, 42, 51, 36, 51, 29), (51, 20, 44, 14, 34, 14),
                (25, 14, 18, 19, 16, 29), (16, 31, 15, 31, 13, 31), (2, 31),
            ]),
        ),
        "3": (
            (255, (3, 28), [
                (0, 28, 2, 24, 3, 21), (8, 8, 21, 0, 36, 0),
                (53, 0, 68, 10, 68, 26), (68, 36, 63, 43, 55, 47),
                (66, 52, 72, 60, 72, 72), (72, 90, 57, 100, 36, 100),
                (18, 100, 5, 91, 1, 77), (0, 74, 0, 72, 2, 72), (13, 72),
                (15, 72, 16, 73, 17, 75), (20, 82, 27, 86, 36, 86),
                (47, 86, 55, 81, 55, 72), (55, 62, 48, 55, 35, 55),
                (26, 55), (23, 55, 23, 54, 23, 51), (23, 45),
                (23, 43, 24, 42, 27, 42), (36, 42),
                (46, 42, 52, 37, 52, 28), (52, 19, 46, 14, 36, 14),
                (27, 14, 20, 18, 17, 26), (17, 28, 15, 28, 13, 28), (3, 28),
            ]),
        ),
    }
    width = {"9": 75, "2": 69, "3": 72}[char]
    scale = size / 100
    glyph = Image.new("L", (round(width * scale), size))
    pen = ImageDraw.Draw(glyph)
    for fill, start, segments in outlines[char]:
        points = [start]
        for segment in segments:
            if len(segment) == 2:
                points.append(segment)
                continue
            ax, ay = points[-1]
            bx, by, cx, cy, dx, dy = segment
            for step in range(1, 17):
                t = step / 16
                s = 1 - t
                points.append((s**3*ax + 3*s*s*t*bx + 3*s*t*t*cx + t**3*dx,
                               s**3*ay + 3*s*s*t*by + 3*s*t*t*cy + t**3*dy))
        pen.polygon([(round(x*scale), round(y*scale)) for x, y in points], fill=fill)
    bridge = {"9": 36, "2": 35, "3": 36}[char]
    pen.rectangle((round((bridge-2.7)*scale), 0, round((bridge+2.7)*scale), round(17*scale)), fill=0)
    if char in "93":
        pen.rectangle((round((bridge-2.7)*scale), round(84*scale),
                       round((bridge+2.7)*scale), size-1), fill=0)
    if char == "2":
        pen.line([(round(x*scale), round(y*scale)) for x, y in ((16, 100), (32, 84))],
                 width=max(1, round(5.4*scale)), fill=0)
    return glyph


def clock_mask(value, font, *, stencil):
    left, top, right, bottom = font.getbbox(value)
    mask = Image.new("L", (max(1, right-left), max(1, bottom-top)))
    pen = ImageDraw.Draw(mask)
    pen.text((-left, -top), value, font=font, fill=255)
    for index, char in enumerate(value):
        if char != ":" and not stencil:
            continue
        x = round(font.getlength(value[:index+1]) - font.getlength(char)) - left
        x0, y0, x1, y1 = font.getbbox(char)
        if char == ":":
            pen.rectangle((x+x0, y0-top, x+x1-1, y1-top-1), fill=0)
            digit_top, digit_bottom = font.getbbox("0")[1::2]
            height = digit_bottom - digit_top
            diameter = min(x1-x0, round(height * (.18 if stencil else .23)))
            for center in (.25, .75):
                dot_x = x + (x0+x1-diameter)//2
                dot_y = round(digit_top-top + center*height - diameter/2)
                pen.ellipse((dot_x, dot_y, dot_x+diameter-1, dot_y+diameter-1), fill=255)
            continue

        if char == "1":
            ink = font.getmask(char).getbbox()
            if ink:
                start, end = x+x0+ink[0], x+x0+ink[2]-1
                y = y0-top
                height = y1-y0
                shoulder = round(start+(end-start)*.61)
                pen.rectangle((x+x0, y, x+x1-1, y1-top-1), fill=0)
                pen.polygon(((start, y+round(height*.18)), (shoulder, y), (end, y),
                             (end, y1-top-1), (shoulder, y1-top-1),
                             (shoulder, y+round(height*.17)), (start, y+round(height*.33))),
                            fill=255)
                gap = max(1, round(height*.05))
                pen.rectangle((shoulder-gap, y, shoulder-1, y+round(height*.38)), fill=0)
            continue

        if char in "923":
            glyph = stencil_curve_glyph(char, y1-y0)
            center = x + (x0+x1)//2
            pen.rectangle((x+x0, y0-top, x+x1-1, y1-top-1), fill=0)
            mask.paste(glyph, (center-glyph.width//2, y0-top), glyph)
            continue

        # Cut bridges in the typeset numerals while retaining their advance widths.
        width, height = x1-x0, y1-y0
        gap = max(1, round(height * .05))
        for fraction, start, end in {
            "0": ((.5, 0, .24), (.5, .76, 1)),
            "4": ((.56, .58, .82),),
            "5": ((.48, 0, .2), (.48, .78, 1)),
            "6": ((.5, .76, 1),),
            "7": ((.49, 0, .2),),
            "8": ((.5, 0, .25), (.5, .75, 1)),
        }[char]:
            cut_x = round(x+x0+width*fraction-gap/2)
            pen.rectangle((cut_x, round(y0-top+height*start), cut_x+gap-1,
                           round(y0-top+height*end)-1), fill=0)
    bounds = mask.getbbox()
    return mask.crop(bounds) if bounds else None


def flashlight_mask(size):
    mask = Image.new("L", (96, 220))
    pen = ImageDraw.Draw(mask)
    # Separate the rounded lamp cap from the tapered body.
    pen.rounded_rectangle((1, 1, 94, 40), radius=20, fill=255)
    pen.rectangle((0, 24, 95, 40), fill=0)
    pen.polygon(((1, 35), (94, 35), (93, 47), (89, 57), (81, 68),
                 (75, 80), (72, 92), (72, 116), (23, 116), (23, 92),
                 (20, 80), (14, 68), (6, 57), (2, 47)), fill=255)
    pen.rounded_rectangle((21, 89, 74, 218), radius=17, fill=255)
    pen.rounded_rectangle((32, 84, 63, 147), radius=15, fill=0)
    pen.ellipse((37, 121, 58, 142), fill=255)
    return mask.resize(size, Image.Resampling.LANCZOS)


def add_arguments(parser):
    parser.add_argument("--screen-mode", choices=MODES, default=CONFIG["defaultMode"])
    parser.add_argument("--account", default=None)
    parser.add_argument("--date", default=None)
    parser.add_argument("--time", default=None)
    parser.add_argument("--clock-style", choices=CLOCK_STYLES, default=None)
    parser.add_argument("--clock-font", choices=CLOCK_FONTS, default=None)
    parser.add_argument("--clock-weight", choices=CLOCK_WEIGHTS, default=None)


def options(args):
    return dict(screen_mode=args.screen_mode, account=args.account, date=args.date,
                time=args.time, clock_style=args.clock_style,
                clock_font=args.clock_font, clock_weight=args.clock_weight)


def default_date_line():
    date = CONFIG["defaultDate"]
    signature = CONFIG.get("signature", {})
    if not signature.get("enabled"):
        return date
    return " ".join((date, signature["separator"], signature["symbol"], signature["brand"]))


def signed_date_mask(font):
    signature = CONFIG["signature"]
    symbol_size = max(1, round(font.size * signature["symbolScale"]))
    parts = [
        text_mask(CONFIG["defaultDate"], font),
        text_mask(signature["separator"], font),
        text_mask(signature["symbol"], load_font("label", symbol_size)),
        text_mask(signature["brand"], font),
    ]
    gap = round(font.getlength(" "))
    width = sum(part.width for part in parts) + gap * (len(parts) - 1)
    height = max(part.height for part in parts)
    line = Image.new("L", (width, height))
    x = 0
    for part in parts:
        line.paste(part, (x, (height - part.height) // 2))
        x += part.width + gap
    return line


def resolve_datetime(date, time):
    if date is None:
        date = default_date_line()
    if time is None:
        time = CONFIG["defaultTime"]
    return date, time


def capture_datetime(screen_options):
    if screen_options.get("screen_mode") == "lockscreen":
        screen_options["date"], screen_options["time"] = resolve_datetime(
            screen_options.get("date"), screen_options.get("time"))


def side_wifi_glyph(size, connected):
    # Draw at four times the reference size for clean curves and round caps.
    glyph = Image.new("RGBA", (144, 144))
    pen = ImageDraw.Draw(glyph)
    white = (246, 251, 255, 245)
    pen.arc((5, 4, 138, 137), 146, 394, fill=white, width=9)
    for x in (16, 127):
        pen.ellipse((x-4, 103, x+4, 111), fill=white)
    if connected:
        pen.arc((40, 48, 104, 89), 224, 316, fill=white, width=8)
        pen.arc((50, 61, 94, 92), 223, 317, fill=white, width=7)
        pen.ellipse((67, 84, 77, 94), fill=white)
    for x, y in ((37, 126), (59, 137), (85, 137), (107, 126)):
        pen.ellipse((x-5, y-5, x+5, y+5), fill=white)
    return glyph.resize((size, size), Image.Resampling.LANCZOS)


def apply(screen, screen_mode="wallpaper", account=None, date=None, time=None, clock_style=None,
          side_slot=False, clock_opacity=None, clock_edge_opacity=None,
          clock_font=None, clock_weight=None, status_viewport=None,
          clock_uses_status_viewport=False, date_uses_status_viewport=False, layout_overrides=None):
    if screen_mode == "wallpaper":
        return screen
    if screen_mode != "lockscreen":
        raise ValueError("Unknown screen mode")
    date, time = resolve_datetime(date, time)
    c = CONFIG
    style = c["defaultClockStyle"] if clock_style is None else clock_style
    if style not in CLOCK_STYLES:
        raise ValueError(f"Unknown clock style: {style}")
    font_name = c["defaultClockFont"] if clock_font is None else clock_font
    weight = c["defaultClockWeight"] if clock_weight is None else clock_weight
    if font_name not in CLOCK_FONTS:
        raise ValueError(f"Unknown clock font: {font_name}")
    if weight not in CLOCK_WEIGHTS:
        raise ValueError(f"Unknown clock weight: {weight}")
    layout = {**c["layout"], **(layout_overrides or {})}
    side_width = layout["sideTextMaxWidth"] if side_slot else 1
    material = dict(c["clockMaterial"])
    if clock_opacity is not None:
        key = "solidOpacity" if style == "solid" else "glassFillOpacity"
        material[key] = clock_opacity
    if clock_edge_opacity is not None:
        material["glassEdgeOpacity"] = clock_edge_opacity
    w, h = screen.size
    status_x, status_y, status_w, status_h = status_viewport or (0, 0, w, h)
    scale = w / DEVICE["screen"]["width"]
    base = screen.convert("RGBA")
    overlay = Image.new("RGBA", base.size)
    draw = ImageDraw.Draw(overlay)

    def point(p):
        return round(p[0]*w), round(p[1]*h)

    def px(n):
        return max(1, round(n*scale))

    def status_px(n):
        return max(1, round(n * status_w / DEVICE["screen"]["width"]))

    def color(box):
        fixed = c["foreground"]
        if fixed != "auto":
            return fixed
        a, b, e, f = box
        crop = base.crop((max(0,a),max(0,b),min(w,e),min(h,f))).convert("L")
        return "#15191E" if ImageStat.Stat(crop).mean[0] > 150 else "#FFFFFF"

    def composite(mask, position, paint, opacity=1.0):
        alpha = mask.point(lambda value: round(value * opacity))
        layer = Image.new("RGBA", mask.size, paint) if isinstance(paint, str) else paint
        layer.putalpha(alpha)
        overlay.alpha_composite(layer, position)

    def label(value, xy, size, max_width, *, status_label=False, use_status_viewport=False):
        if not value or not value.strip():
            return
        use_status_viewport = status_label or use_status_viewport
        if use_status_viewport:
            x = status_x + round(xy[0] * status_w)
            y = status_y + round(xy[1] * status_h)
        else:
            x, y = point(xy)
        role = "cjk" if any("\u2e80" <= char <= "\uffef" for char in value) else "label"
        font = load_font(role, status_px(size) if use_status_viewport else px(size))
        if not status_label and c.get("signature", {}).get("enabled") and value == default_date_line():
            mask = signed_date_mask(font)
        else:
            mask = text_mask(value, font)
        if mask is None:
            return
        ratio = min(1, max_width*(status_w if use_status_viewport else w) / mask.width)
        mask = mask.resize((max(1, round(mask.width*ratio)), max(1, round(mask.height*ratio))),
                           Image.Resampling.LANCZOS)
        left = x if status_label else x-mask.width//2
        top = y-mask.height//2
        composite(mask, (left, top), color((left, top, left+mask.width, top+mask.height)))

    def clock(value):
        if not value or not value.strip():
            return
        clock_x, clock_y, clock_w, clock_h = (
            (status_x, status_y, status_w, status_h) if clock_uses_status_viewport else (0, 0, w, h)
        )
        clock_px = status_px if clock_uses_status_viewport else px
        font_size = clock_px(420)
        font_config = c["clockFonts"][font_name]
        is_numeric = all(char in "0123456789:" for char in value) and bool(value.strip(":"))
        def rasterize(font):
            if is_numeric:
                return clock_mask(value, font, stencil=font_name == "stencil")
            return text_mask(value, font)

        font = load_font(font_name, font_size)
        mask = rasterize(font)
        if mask is None:
            return
        reference = text_mask("19:14", font)
        target_width = (layout["clockReferenceWidth"] * clock_w * mask.width / reference.width
                        * font_config["widthScale"])
        target_height = layout["clockHeight"] * clock_h * mask.height / reference.height
        stroke = round(font_size * c["clockWeights"][weight])
        def apply_weight(glyph, radius):
            if not radius:
                return glyph
            expanded = Image.new("L", (glyph.width + 2*radius, glyph.height + 2*radius))
            expanded.paste(glyph, (radius, radius))
            return expanded.filter(ImageFilter.MaxFilter(2*radius+1))

        mask = apply_weight(mask, stroke)
        ratio = min(1, min(layout["clockMaxWidth"], side_width) * clock_w / target_width,
                    layout["clockHeight"] * clock_h / target_height)
        mask_size = (max(1, round(target_width*ratio)), max(1, round(target_height*ratio)))
        center_x, center_y = layout["timeCenter"]
        x, y = clock_x + round(center_x * clock_w), clock_y + round(center_y * clock_h)
        width, height = mask_size
        left, top = x-width//2, y-height//2
        box = (left, top, left+width, top+height)
        fg = color(box)
        if style == "solid":
            composite(mask.resize(mask_size, Image.Resampling.LANCZOS),
                      (left, top), fg, material["solidOpacity"])
            return

        edge_width = clock_px(material["glassEdgeWidth"])
        blur_radius = clock_px(material["glassBlurRadius"])
        padding = edge_width + 3*blur_radius
        padded_size = (width+2*padding, height+2*padding)
        # Rasterize the glyph and form its rim on the same supersampled grid.
        edge_scale = 4
        high_font = load_font(font_name, font_size * edge_scale)
        high_glyph = apply_weight(rasterize(high_font), stroke * edge_scale)
        high_glyph = high_glyph.resize((width * edge_scale, height * edge_scale),
                                       Image.Resampling.LANCZOS)
        high_outline = Image.new("L", tuple(length * edge_scale for length in padded_size))
        high_outline.paste(high_glyph, (padding * edge_scale, padding * edge_scale))
        padded = high_outline.resize(padded_size, Image.Resampling.LANCZOS)
        position = (left-padding, top-padding)
        backdrop = base.crop((*position, box[2]+padding, box[3]+padding))
        backdrop = backdrop.filter(ImageFilter.GaussianBlur(blur_radius))
        fill = material["glassFillOpacity"]
        minimum = material["glassMinimumTint"]
        midpoint = material["glassCalibratedMidpointTint"]
        maximum = material["glassMaximumTint"]
        tint = (minimum + (midpoint-minimum)*2*fill if fill <= .5
                else midpoint + (maximum-midpoint)*2*(fill-.5))
        tinted = Image.blend(backdrop, Image.new("RGBA", backdrop.size, fg), tint)
        composite(padded, position, tinted)
        inner = erode_rounded(high_outline, edge_width * edge_scale)
        rim = ImageChops.subtract(high_outline, inner)
        rim = rim.filter(ImageFilter.GaussianBlur(0.25 * edge_scale))
        edge = rim.resize(padded.size, Image.Resampling.LANCZOS)
        edge_opacity = (material["glassCalibratedEdgeOpacity"]
                        if clock_edge_opacity is None
                        else material["glassEdgeOpacity"])
        composite(edge, position, fg, edge_opacity)

    label(c["account"] if account is None else account, layout["accountLeft"],
          layout["accountFont"], layout["accountMaxWidth"], status_label=True)
    label(date, layout["dateCenter"],
          layout["dateFont"], min(layout["dateMaxWidth"], side_width),
          use_status_viewport=date_uses_status_viewport)
    clock(time)

    status = c["statusBar"]
    status_enabled = layout.get("statusBarEnabled", status["enabled"])
    side_status = layout.get("sideStatusCenter")
    if status_enabled and side_status:
        x, y = point(side_status)
        icon = side_wifi_glyph(max(1, round(w * .09)), status["wifi"])
        overlay.alpha_composite(icon, (x - icon.width//2, y - icon.height//2))
    elif status_enabled:
        right = status_x + round(layout["statusRight"] * status_w)
        y = status_y + round(layout["statusY"] * status_h)
        sizes = layout["statusIconSizes"]
        gap = status_px(layout["statusGap"])
        widths = [status_px(sizes[name][0]) for name in ("signal","wifi","battery")]
        x = right - sum(widths) - 2*gap
        fg = color((x,y-status_px(26),right,y+status_px(26)))

        # Draw our own glyphs at native design scale, then size and center
        # each visible bounding box independently in its allocated slot.
        def place(icon, name, left):
            bounds = icon.getbbox()
            if bounds is None:
                return
            width,height = (status_px(v) for v in sizes[name])
            glyph = icon.crop(bounds).resize((width,height),Image.Resampling.LANCZOS)
            overlay.alpha_composite(glyph,(left,y-height//2))

        icon = Image.new("RGBA",(172,120))
        pen = ImageDraw.Draw(icon)
        for i, height in enumerate((36, 48, 61, 76)):
            left = 46*i
            fill = fg if i < status["signal"] else (128, 128, 128, 150)
            pen.rounded_rectangle((left, 76-height, left+32, 75), radius=10, fill=fill)
            pen.rounded_rectangle((left, 90, left+32, 119), radius=9, fill=fill)
        place(icon,"signal",x)
        x += widths[0]+gap

        if status["wifi"]:
            icon = Image.new("RGBA",(320,240))
            pen = ImageDraw.Draw(icon)
            cx, cy = 160, 210
            for radius in (180, 120):
                pen.arc((cx-radius, cy-radius, cx+radius, cy+radius),
                        225, 315, fill=fg, width=29)
            pen.pieslice((cx-60, cy-60, cx+60, cy+60), 225, 315, fill=fg)
            place(icon,"wifi",x)
        x += widths[1]+gap

        icon = Image.new("RGBA",(120,80))
        pen = ImageDraw.Draw(icon)
        pen.rounded_rectangle((4,20,95,60),radius=12,fill="#818181")
        pen.rounded_rectangle((99,33,105,47),radius=3,fill=fg)
        charge = max(0,min(100,status["battery"]))
        if charge:
            fill = Image.new("RGBA", icon.size)
            ImageDraw.Draw(fill).rectangle((4,20,4+91*charge/100,60),fill=fg)
            icon.paste(fill, (0,0), ImageChops.multiply(icon.getchannel("A"), fill.getchannel("A")))
        place(icon,"battery",x)

    glyph_scale = layout.get("shortcutGlyphScale", 1)
    for name, location in zip(("flashlight","camera"),layout["shortcutCenters"]):
        if not c["shortcuts"][name]:
            continue
        x,y = point(location)
        r = px(layout["shortcutDiameter"]/2)
        fill = (255,255,255,45) if layout.get("shortcutLight") else (28,28,28,145)
        draw.ellipse((x-r,y-r,x+r,y+r),fill=fill,outline=(255,255,255,85),width=px(2))
        def p(a, b):
            dx = px(abs(a) * glyph_scale)
            dy = px(abs(b) * glyph_scale)
            return x + (dx if a >= 0 else -dx), y + (dy if b >= 0 else -dy)

        if name=="flashlight":
            glyph = flashlight_mask((px(48 * glyph_scale), px(110 * glyph_scale)))
            composite(glyph, (x-glyph.width//2, y-glyph.height//2), "#F4F4F4")
        else:
            draw.rounded_rectangle((*p(-49,-29),*p(49,36)),radius=px(12 * glyph_scale),fill="white")
            draw.rounded_rectangle((*p(-25,-43),*p(12,-22)),radius=px(5 * glyph_scale),fill="white")
            draw.ellipse((*p(-22,-20),*p(22,24)),fill="#30343B")
            draw.ellipse((*p(-9,-7),*p(9,11)),fill="white")
            draw.ellipse((*p(25,-18),*p(34,-9)),fill="#30343B")

    home = layout["homeIndicator"]
    x, y = point((.5, home["centerY"]))
    half_width = round(w*home["width"]/2)
    half_height = max(1, round(h*home["height"]/2))
    box = (x-half_width, y-half_height, x+half_width, y+half_height)
    draw.rounded_rectangle(box, radius=half_height, fill=home.get("foreground") or color(box))
    return Image.alpha_composite(base,overlay).convert("RGB")
