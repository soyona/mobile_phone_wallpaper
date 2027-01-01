"""Generate temporary inspection views. No aesthetic grade or source writes."""
import argparse
import workspace
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps


def footprints(device):
    zones = {
        'phone': [(0,0,1,.06),(.13,.09,.87,.26),(.14,.27,.86,.33),
                  (.04,.89,.22,.97),(.78,.89,.96,.97)],
        'ipad': [(0,0,1,.05),(.31,.07,.69,.27),(.02,.10,.23,.33),(.3,.91,.7,.99)],
        'mac': [(0,0,1,.045),(.42,0,.58,.06),(.2,.90,.8,1),(.91,.07,1,.89)]
    }
    return zones[device]


def overlay(view, device):
    result = view.copy()
    w, h = view.size
    # Normalized UI footprints, deliberately approximate.
    draw = ImageDraw.Draw(result, 'RGBA')
    for l,t,r,b in footprints(device):
        draw.rectangle((round(l*w),round(t*h),round(r*w)-1,round(b*h)-1),
                       fill=(40,180,240,55),outline=(120,225,255,220))
    return result


def sheet(folder, points, size):
    # One unscaled risk crop plus composition, UI footprint and actual thumbnail.
    with Image.new('RGB', (1152, 576), '#262626') as canvas:
        for name, x, y, width, height in [
            ('full',0,0,552,576), ('zones',560,0,320,368),
            ('thumb',560,376,320,192), ('detail-1',888,156,264,264)]:
            with Image.open(folder/f'{name}.png') as part:
                if name == 'detail-1':
                    a,b = [max(0,min(p-132,d-264))-max(0,min(p-256,d-512))
                           for p,d in zip(points[0],size)]
                    part = part.crop((a,b,a+264,b+264))
                else:
                    part.thumbnail((width,height), Image.Resampling.LANCZOS)
                canvas.paste(part,(x+(width-part.width)//2,y+(height-part.height)//2))
        canvas.save(folder/'sheet.png')


def review(source, folder, device, points):
    with Image.open(source) as im:
        im = ImageOps.exif_transpose(im)
        w,h = im.size
        if im.mode != 'RGB' or 'transparency' in im.info:
            raise ValueError('Use an opaque RGB image')
        if any(not (0 <= x < w and 0 <= y < h) for x,y in points):
            raise ValueError(f'Point outside {w} x {h}')
        folder.mkdir(parents=True, exist_ok=False)
        view = im.copy()
        view.thumbnail((1280,1280), Image.Resampling.LANCZOS)
        view.save(folder/'full.png')
        overlay(view,device).save(folder/'zones.png')
        view.thumbnail((192,192), Image.Resampling.LANCZOS)
        view.save(folder/'thumb.png')
        for i,(x,y) in enumerate(points,1):
            l,t = max(0,min(x-256,w-512)),max(0,min(y-256,h-512))
            box = (l,t,min(l+512,w),min(t+512,h))
            im.crop(box).save(folder/f'detail-{i}.png')
            print(f'detail-{i} 1:1 {box}')
    print(f'{w} x {h}, {device} approximate zones, visual review required: {folder}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--device', choices=['phone','ipad','mac'], required=True)
    parser.add_argument('--point', nargs=2, type=int, action='append', required=True)
    parser.add_argument('--live', action='store_true')
    args = parser.parse_args()
    try:
        args.folder = workspace.output(args.folder, [args.source], 'live' if args.live else 'static', required=True)
    except ValueError as exc:
        parser.error(str(exc))
    review(args.source,args.folder,args.device,args.point)
    if not args.live:
        with Image.open(args.source) as original:
            sheet(args.folder, args.point, ImageOps.exif_transpose(original).size)
