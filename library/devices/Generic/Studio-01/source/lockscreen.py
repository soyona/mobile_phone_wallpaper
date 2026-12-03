"""Original Studio-01 lock-screen graphics in local display coordinates."""
import json
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter, ImageFont, ImageStat

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "lockscreen.json").read_text(encoding="utf-8-sig"))
DEVICE = json.loads((ROOT / "device.json").read_text(encoding="utf-8-sig"))
MODES = ("wallpaper", "lockscreen")
CLOCK_STYLES = ("solid", "glass")
CLOCK_FONTS = tuple(CONFIG["clockFonts"])
CLOCK_WEIGHTS = tuple(CONFIG["clockWeights"])
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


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


def resolve_datetime(date, time):
    if date is not None and time is not None:
        return date, time
    now = datetime.now()
    if date is None:
        date = f"{WEEKDAYS[now.weekday()]} {MONTHS[now.month - 1]} {now.day}"
        suffix = CONFIG.get("dateSuffix", "")
        if suffix:
            date = f"{date} · {suffix}"
    if time is None:
        time = now.strftime("%H:%M")
    return date, time


def capture_datetime(screen_options):
    if screen_options.get("screen_mode") == "lockscreen":
        screen_options["date"], screen_options["time"] = resolve_datetime(
            screen_options.get("date"), screen_options.get("time"))


def apply(screen, screen_mode="wallpaper", account=None, date=None, time=None, clock_style=None,
          side_slot=False, clock_opacity=None, clock_edge_opacity=None,
          clock_font=None, clock_weight=None):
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
    layout = c["layout"]
    side_width = layout["sideTextMaxWidth"] if side_slot else 1
    material = dict(c["clockMaterial"])
    if clock_opacity is not None:
        key = "solidOpacity" if style == "solid" else "glassFillOpacity"
        material[key] = clock_opacity
    if clock_edge_opacity is not None:
        material["glassEdgeOpacity"] = clock_edge_opacity
    w, h = screen.size
    scale = w / DEVICE["screen"]["width"]
    base = screen.convert("RGBA")
    overlay = Image.new("RGBA", base.size)
    draw = ImageDraw.Draw(overlay)

    def point(p):
        return round(p[0]*w), round(p[1]*h)

    def px(n):
        return max(1, round(n*scale))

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

    def label(value, xy, size, max_width, left_aligned=False):
        if not value or not value.strip():
            return
        x, y = point(xy)
        role = "cjk" if any("\u2e80" <= char <= "\uffef" for char in value) else "label"
        mask = text_mask(value, load_font(role, px(size)))
        if mask is None:
            return
        ratio = min(1, max_width*w / mask.width)
        mask = mask.resize((max(1, round(mask.width*ratio)), max(1, round(mask.height*ratio))),
                           Image.Resampling.LANCZOS)
        left = x if left_aligned else x-mask.width//2
        top = y-mask.height//2
        composite(mask, (left, top), color((left, top, left+mask.width, top+mask.height)))

    def clock(value):
        if not value or not value.strip():
            return
        font_size = px(420)
        font = load_font(font_name, font_size)
        mask = text_mask(value, font)
        if mask is None:
            return
        reference = text_mask("19:14", font)
        target_width = (layout["clockReferenceWidth"] * w * mask.width / reference.width
                        * c["clockFonts"][font_name]["widthScale"])
        target_height = layout["clockHeight"] * h * mask.height / reference.height
        stroke = round(font_size * c["clockWeights"][weight])
        if stroke:
            padded = Image.new("L", (mask.width + 2*stroke, mask.height + 2*stroke))
            padded.paste(mask, (stroke, stroke))
            mask = padded.filter(ImageFilter.MaxFilter(2*stroke+1))
        ratio = min(1, min(layout["clockMaxWidth"], side_width) * w / target_width,
                    layout["clockHeight"] * h / target_height)
        mask = mask.resize((max(1, round(target_width*ratio)), max(1, round(target_height*ratio))),
                           Image.Resampling.LANCZOS)
        x, y = point(layout["timeCenter"])
        left, top = x-mask.width//2, y-mask.height//2
        box = (left, top, left+mask.width, top+mask.height)
        fg = color(box)
        if style == "solid":
            composite(mask, (left, top), fg, material["solidOpacity"])
            return

        edge_width = px(material["glassEdgeWidth"])
        blur_radius = px(material["glassBlurRadius"])
        padding = edge_width + 3*blur_radius
        padded = Image.new("L", (mask.width+2*padding, mask.height+2*padding))
        padded.paste(mask, (padding, padding))
        position = (left-padding, top-padding)
        backdrop = base.crop((*position, box[2]+padding, box[3]+padding))
        backdrop = backdrop.filter(ImageFilter.GaussianBlur(blur_radius))
        fill = material["glassFillOpacity"]
        default_tint = c["clockMaterial"]["glassFillOpacity"]
        # Keep the default appearance while mapping both slider endpoints to glass.
        if fill < default_tint:
            minimum = material["glassMinimumTint"]
            tint = minimum + (default_tint - minimum) * fill / default_tint
        else:
            maximum = material["glassMaximumTint"]
            tint = default_tint + (maximum - default_tint) * (fill - default_tint) / (1 - default_tint)
        tinted = Image.blend(backdrop, Image.new("RGBA", backdrop.size, fg), tint)
        composite(padded, position, tinted)
        inner = padded.filter(ImageFilter.MinFilter(2*edge_width+1))
        edge = ImageChops.subtract(padded, inner)
        composite(edge, position, fg, material["glassEdgeOpacity"])

    label(c["account"] if account is None else account, layout["accountLeft"],
          layout["accountFont"], layout["accountMaxWidth"], left_aligned=True)
    label(date, layout["dateCenter"],
          layout["dateFont"], min(layout["dateMaxWidth"], side_width))
    clock(time)

    status = c["statusBar"]
    if status["enabled"]:
        right, y = point((layout["statusRight"],layout["statusY"]))
        sizes = layout["statusIconSizes"]
        gap = px(layout["statusGap"])
        widths = [px(sizes[name][0]) for name in ("signal","wifi","battery")]
        x = right - sum(widths) - 2*gap
        fg = color((x,y-px(26),right,y+px(26)))

        # Draw our own glyphs at native design scale, then size and center
        # each visible bounding box independently in its allocated slot.
        def place(icon, name, left):
            bounds = icon.getbbox()
            if bounds is None:
                return
            width,height = (px(v) for v in sizes[name])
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

    for name, location in zip(("flashlight","camera"),layout["shortcutCenters"]):
        if not c["shortcuts"][name]:
            continue
        x,y = point(location)
        r = px(layout["shortcutDiameter"]/2)
        draw.ellipse((x-r,y-r,x+r,y+r),fill=(28,28,28,145),outline=(255,255,255,85),width=px(2))
        def p(a,b): return x+px(a) if a>=0 else x-px(-a),y+px(b) if b>=0 else y-px(-b)
        if name=="flashlight":
            glyph = flashlight_mask((px(48), px(110)))
            composite(glyph, (x-glyph.width//2, y-glyph.height//2), "#F4F4F4")
        else:
            draw.rounded_rectangle((*p(-49,-29),*p(49,36)),radius=px(12),fill="white")
            draw.rounded_rectangle((*p(-25,-43),*p(12,-22)),radius=px(5),fill="white")
            draw.ellipse((*p(-22,-20),*p(22,24)),fill="#30343B")
            draw.ellipse((*p(-9,-7),*p(9,11)),fill="white")
            draw.ellipse((*p(25,-18),*p(34,-9)),fill="#30343B")

    home = layout["homeIndicator"]
    x, y = point((.5, home["centerY"]))
    half_width = round(w*home["width"]/2)
    half_height = max(1, round(h*home["height"]/2))
    box = (x-half_width, y-half_height, x+half_width, y+half_height)
    draw.rounded_rectangle(box, radius=half_height, fill=color(box))
    return Image.alpha_composite(base,overlay).convert("RGB")
