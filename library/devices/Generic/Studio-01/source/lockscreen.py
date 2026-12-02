"""Original Studio-01 lock-screen graphics in local display coordinates."""
import json
from pathlib import Path
from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageStat

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "lockscreen.json").read_text(encoding="utf-8-sig"))
DEVICE = json.loads((ROOT / "device.json").read_text(encoding="utf-8-sig"))
MODES = ("wallpaper", "lockscreen")


def add_arguments(parser):
    parser.add_argument("--screen-mode", choices=MODES, default=CONFIG["defaultMode"])
    parser.add_argument("--account", default=None)
    parser.add_argument("--date", default=None)
    parser.add_argument("--time", default=None)


def options(args):
    return dict(screen_mode=args.screen_mode, account=args.account, date=args.date, time=args.time)


def apply(screen, screen_mode="wallpaper", account=None, date=None, time=None):
    if screen_mode == "wallpaper":
        return screen
    if screen_mode != "lockscreen":
        raise ValueError("Unknown screen mode")
    c = CONFIG
    layout = c["layout"]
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

    def label(value, xy, size, max_width, stroke=0, opacity=1.0):
        if not value:
            return
        x, y = point(xy)
        size = px(size)
        font = ImageFont.load_default(size=size)
        while draw.textlength(value, font=font) > max_width*w and size > 12:
            size -= 2
            font = ImageFont.load_default(size=size)
        # Align the visible glyph bounds, not the font's ascender metrics.
        weight = px(stroke)
        l,t,r,b = draw.textbbox((0,0),value,font=font,anchor="mm",stroke_width=weight)
        pos = (x-round((l+r)/2), y-round((t+b)/2))
        box = draw.textbbox(pos,value,font=font,anchor="mm",stroke_width=weight+px(1))
        fg = color(box)
        edge = (0,0,0,105) if fg == "#FFFFFF" else (255,255,255,115)
        fill = (*ImageColor.getcolor(fg, "RGB"), round(255 * opacity))
        edge = (*edge[:3], round(edge[3] * opacity))
        # The built-in original typeface retains its proportions; a same-color
        # stroke tunes visual weight, with a fine contrasting outer edge.
        draw.text(pos,value,font=font,anchor="mm",fill=fill,
                  stroke_width=weight+px(1),stroke_fill=edge)
        draw.text(pos,value,font=font,anchor="mm",fill=fill,
                  stroke_width=weight,stroke_fill=fill)

    label(c["account"] if account is None else account, layout["accountCenter"], layout["accountFont"], .22, layout["accountWeight"])
    label(c["date"] if date is None else date, layout["dateCenter"], layout["dateFont"], .76, layout["dateWeight"], layout.get("dateOpacity", 1.0))
    label(c["time"] if time is None else time, layout["timeCenter"], layout["timeFont"], .85, layout["timeWeight"], layout.get("timeOpacity", 1.0))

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

        icon = Image.new("RGBA",(120,80))
        pen = ImageDraw.Draw(icon)
        for i in range(4):
            pen.rounded_rectangle((4+i*15,65-(13+i*10),14+i*15,65),
                radius=3,fill=fg if i<status["signal"] else (128,128,128,150))
        place(icon,"signal",x)
        x += widths[0]+gap

        if status["wifi"]:
            icon = Image.new("RGBA",(120,100))
            pen = ImageDraw.Draw(icon)
            for r in (32,22,12):
                pen.arc((60-r,50-r,60+r,50+r),220,320,fill=fg,width=6)
            pen.ellipse((56,50,64,58),fill=fg)
            place(icon,"wifi",x)
        x += widths[1]+gap

        icon = Image.new("RGBA",(120,80))
        pen = ImageDraw.Draw(icon)
        pen.rounded_rectangle((4,20,95,60),radius=10,outline=fg,width=4)
        pen.rounded_rectangle((99,33,105,47),radius=3,fill=fg)
        charge = max(0,min(100,status["battery"]))
        if charge:
            pen.rounded_rectangle((12,28,12+75*charge/100,52),radius=4,fill=fg)
        place(icon,"battery",x)

    for name, location in zip(("flashlight","camera"),layout["shortcutCenters"]):
        if not c["shortcuts"][name]:
            continue
        x,y = point(location)
        r = px(layout["shortcutDiameter"]/2)
        draw.ellipse((x-r,y-r,x+r,y+r),fill=(25,29,35,150),outline=(255,255,255,125),width=px(3))
        def p(a,b): return x+px(a) if a>=0 else x-px(-a),y+px(b) if b>=0 else y-px(-b)
        if name=="flashlight":
            draw.polygon([p(-28,-37),p(28,-37),p(17,-13),p(15,46),p(-15,46),p(-17,-13)],fill="white")
            draw.line([p(-29,-25),p(29,-25)],fill="#30343B",width=px(5))
            draw.ellipse((*p(-5,1),*p(5,11)),fill="#30343B")
        else:
            draw.rounded_rectangle((*p(-49,-29),*p(49,36)),radius=px(12),fill="white")
            draw.rounded_rectangle((*p(-25,-43),*p(12,-22)),radius=px(5),fill="white")
            draw.ellipse((*p(-22,-20),*p(22,24)),fill="#30343B")
            draw.ellipse((*p(-13,-11),*p(13,15)),outline="white",width=px(3))
    return Image.alpha_composite(base,overlay).convert("RGB")
