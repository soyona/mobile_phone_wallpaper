"""Platform-specific publication composition; uses independent wallpaper source assets."""
import argparse
import json
import importlib.util
import sys
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageChops, ImageCms, ImageDraw, ImageOps
from canvas_background import BACKGROUND_HELP, create_canvas
import lockscreen
import iphone_duo
sys.dont_write_bytecode=True

ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT.parents[3] / 'script'))
import watermark
import work_number
spec=importlib.util.spec_from_file_location('studio_scenes',ROOT/'source/compose-scenes.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

PROFILES={'xhs':(1080,1440),'master-3x4':(2160,2880),'master-9x16':(2160,3840)}
IPAD_VIEW = 'ipad-borderless'
PHONE_IPAD_VIEW = 'iphone-ipad-borderless'
MACBOOK_VIEW = 'macbook-borderless'
MACBOOK_PHONE_IPAD_VIEW = 'macbook-iphone-ipad-borderless'
WALLPAPER_VIEWS = {
    IPAD_VIEW: 1, PHONE_IPAD_VIEW: 2, MACBOOK_VIEW: 1, MACBOOK_PHONE_IPAD_VIEW: 3,
}
BORDERLESS_PHONE_VIEWS = {
    'front-borderless', 'front-duo-borderless', 'front-trio-borderless', 'front-six-borderless',
}


def borderless_preview_layer(source, landscape_bounds, portrait_bounds=None, *, mark):
    with Image.open(source) as original:
        wallpaper = ImageOps.exif_transpose(original)
        width, height = wallpaper.size
        if portrait_bounds is None:
            if 10 * width != 16 * height and 1117 * width != 1728 * height:
                raise ValueError('MacBook preview requires a 16:10 or 1728:1117 landscape wallpaper')
        elif abs(3 * max(width, height) - 4 * min(width, height)) > 2:
            raise ValueError('iPad preview requires a 4:3 landscape or 3:4 portrait wallpaper')
        bounds = landscape_bounds if width > height else portrait_bounds
        rgba = wallpaper.convert('RGBA')
        embedded_profile = wallpaper.info.get('icc_profile')
        if embedded_profile:
            color_space = ImageCms.ImageCmsProfile(BytesIO(embedded_profile))
            rgba = ImageCms.profileToProfile(rgba, color_space, ImageCms.createProfile('sRGB'))
        artwork = ImageOps.contain(rgba, bounds, Image.Resampling.LANCZOS)
        source_coverage = rgba.getchannel('A').resize(artwork.size, Image.Resampling.BOX)

    mark.apply(artwork)
    # Rasterize rounded corners above the target resolution, then average coverage.
    supersampling = 4
    mask = Image.new('L', tuple(length * supersampling for length in artwork.size))
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, mask.width - 1, mask.height - 1),
        radius=round(min(mask.size) * 0.025), fill=255,
    )
    coverage = mask.resize(artwork.size, Image.Resampling.BOX)
    artwork.putalpha(ImageChops.multiply(source_coverage, coverage))
    return artwork


def compose_macbook_phone_ipad(canvas, paths, fit, marks):
    width, height = canvas.size
    laptop = borderless_preview_layer(paths[0], (round(width * 0.86), round(height * 0.41)), mark=marks[0])
    tablet = borderless_preview_layer(
        paths[2], (round(width * 0.59), round(height * 0.36)),
        (round(width * 0.48), round(height * 0.36)), mark=marks[2],
    )
    marks[1].display_width = round(width * 0.23)
    phone = m.front_device_layer(paths[1:2], {'input': 0, 'view': 'front'}, fit, ['silver'],
                                 None, True, screen_mode='wallpaper', marks=[marks[1]])
    phone = phone.crop(phone.getchannel('A').getbbox())
    phone = m.resize_borderless_layer(phone, (round(width * 0.23), tablet.height), contain=True)
    row_gap = round(width * 0.05)
    top = (height - laptop.height - row_gap - tablet.height) // 2
    lower_top = top + laptop.height + row_gap
    left = (width - laptop.width) // 2
    right = left + laptop.width
    placements = [
        (laptop, (left, top)),
        (phone, (left, lower_top + (tablet.height - phone.height) // 2)),
        (tablet, (right - tablet.width, lower_top)),
    ]
    m.composite_devices(canvas, placements, m.VIEWS['front-duo-borderless']['shadows'])


def compose_borderless_preview(paths, output, view, fit, background, profile, marks, set_id):
    canvas = create_canvas(PROFILES[profile], background)
    width, height = canvas.size
    if view == MACBOOK_PHONE_IPAD_VIEW:
        compose_macbook_phone_ipad(canvas, paths, fit, marks)
    elif view != PHONE_IPAD_VIEW:
        bounds = (round(width * 0.88), round(height * 0.84))
        artwork = borderless_preview_layer(paths[0], bounds, bounds if view == IPAD_VIEW else None, mark=marks[0])
        canvas.alpha_composite(artwork, ((width - artwork.width) // 2, (height - artwork.height) // 2))
    else:
        tablet = borderless_preview_layer(paths[1], (round(width * 0.615), round(height * 0.47)),
                                    (round(width * 0.57), round(height * 0.69)), mark=marks[1])
        marks[0].display_width = round(width * 0.25)
        phone = m.front_device_layer(paths[:1], {'input': 0, 'view': 'front'}, fit, ['silver'],
                                     None, True, screen_mode='wallpaper', marks=[marks[0]])
        if tablet.width > tablet.height:
            gap = round(width * 0.039)
            phone_width = round(phone.width * tablet.height / phone.height)
            phone = m.resize_borderless_layer(phone, (phone_width, tablet.height))
        else:
            gap = round(width * 0.045)
            phone = m.resize_borderless_layer(phone, (round(width * 0.25), round(height * 0.6)), contain=True)
        left = (width - phone.width - gap - tablet.width) // 2
        placements = [(phone, (left, (height - phone.height) // 2)),
                      (tablet, (left + phone.width + gap, (height - tablet.height) // 2))]
        m.composite_devices(canvas, placements, m.VIEWS['front-duo-borderless']['shadows'])
    save_publication(canvas, output, view, profile, set_id)

def parse_device_clock(value):
    style, *values = value.split(',')
    opacities_raw = []
    overrides = {}
    choices = {'font': lockscreen.CLOCK_FONTS, 'weight': lockscreen.CLOCK_WEIGHTS}
    for item in values:
        if '=' not in item and not overrides:
            opacities_raw.append(item)
            continue
        key, _, setting = item.partition('=')
        if key not in choices or setting not in choices[key] or f'clock_{key}' in overrides:
            font_options = '|'.join(choices['font'])
            weight_options = '|'.join(choices['weight'])
            raise argparse.ArgumentTypeError(f'Append font={font_options} and/or weight={weight_options}')
        overrides[f'clock_{key}'] = setting
    if style not in lockscreen.CLOCK_STYLES or len(opacities_raw) > (1 if style == 'solid' else 2):
        raise argparse.ArgumentTypeError('Use solid[,opacity] or glass[,fill_opacity[,edge_opacity]]')
    try:
        opacities = [float(item) for item in opacities_raw]
    except ValueError as error:
        raise argparse.ArgumentTypeError('Clock opacity must be a number from 0 to 1') from error
    if any(not 0 <= opacity <= 1 for opacity in opacities):
        raise argparse.ArgumentTypeError('Clock opacity must be a number from 0 to 1')
    return dict(clock_style=style, **dict(zip(('clock_opacity', 'clock_edge_opacity'), opacities)),
                **overrides)


def compose(wallpapers,output,view='front',fit=None,background='#000000',profile='xhs',color=None,colors=None,device_clocks=None,*,device='studio-01',watermark_settings=None,set_id=None,**screen_options):
    import workspace
    paths=[Path(p) for p in wallpapers]
    output=workspace.protect(output)
    if profile == "xhs":
        set_id = work_number.resolve([*paths, output], set_id)
    marks = None
    if screen_options.get('screen_mode', 'wallpaper') == 'wallpaper':
        marks = watermark.for_inputs(watermark_settings, len(paths))
    if fit is None:
        fit = 'contain' if device == 'studio-01' and (
            view in BORDERLESS_PHONE_VIEWS or view in (PHONE_IPAD_VIEW, MACBOOK_PHONE_IPAD_VIEW)
        ) else 'cover'
    if view in WALLPAPER_VIEWS:
        count = WALLPAPER_VIEWS[view]
        if len(paths) != count:
            raise ValueError(f'{view} requires {count} wallpaper(s)')
        if output.suffix.lower() != '.png' or any(output.resolve() == path.resolve() for path in paths):
            raise ValueError('Require independent PNG output')
        if (
            device != 'studio-01' or color is not None or colors is not None
            or device_clocks is not None or screen_options.get('screen_mode', 'wallpaper') != 'wallpaper'
        ):
            raise ValueError(f'{view} uses wallpaper mode without a device, colors, or clocks')
        return compose_borderless_preview(paths, output, view, fit, background, profile, marks, set_id)
    if device not in ('studio-01', 'iphone-duo'):
        raise ValueError(f'Unknown device: {device}')
    duo = device == 'iphone-duo'
    if duo:
        view = 'outer-closed-portrait' if view == 'front' else view
        color = 'star-white' if color is None else color
        if view not in iphone_duo.VIEWS:
            raise ValueError(f'iPhone Duo views: {", ".join(iphone_duo.VIEWS)}')
        if colors is not None or color not in iphone_duo.COLORS:
            raise ValueError(f'iPhone Duo --color choices: {", ".join(iphone_duo.COLORS)}')
        count = 1
    else:
        if view not in m.VIEWS:
            raise ValueError(f'Unknown Studio-01 view: {view}')
        color = 'silver' if color is None else color
        count = m.VIEWS[view]['count']
    if len(paths) != count:
        raise ValueError(f'{view} requires {count} wallpaper(s)')
    if output.suffix.lower()!='.png' or any(output.resolve()==p.resolve() for p in paths):raise ValueError('Require independent PNG output')
    if duo and view == 'outer-closed-portrait' and output.resolve() == iphone_duo.official_outer_bezel_path().resolve():
        raise ValueError('Output must be separate from the official iPhone Duo bezel')
    if device_clocks is not None:
        if len(device_clocks) != len(paths):
            raise ValueError('Supply one device clock per wallpaper in input order')
        if len(paths) == 1:
            screen_options.update(device_clocks[0])
            device_clocks = None
    if marks:
        screen_options['marks'] = marks
        if view == 'front-six-borderless':
            grid = m.VIEWS[view]
            columns = grid['columns']
            usable = grid['maxWidth'] - (columns - 1) * grid['gap']
            for mark in marks:
                mark.display_width = round(PROFILES[profile][0] * usable / columns)
    lockscreen.capture_datetime(screen_options)
    if duo:
        master_size = PROFILES['master-9x16' if profile == 'master-9x16' else 'master-3x4']
        canvas = create_canvas(master_size, background)
        layer = iphone_duo.render(paths[0], view, fit, color, **screen_options)
        canvas.alpha_composite(*m.fit_publication_layer(canvas, layer, m.SC['publicationFraming']['front']))
        save_publication(canvas, output, view, profile, set_id)
        return
    chosen=m.resolve_colors(color,colors,len(paths))
    if profile=='master-9x16':
        return m.compose_scene(paths,output,view,fit,background,color,colors,device_clocks,**screen_options)
    # Only multi-phone silhouettes use the direct output-resolution path.
    single_front = view in ('front', 'front-borderless')
    direct = view in BORDERLESS_PHONE_VIEWS and not single_front
    W, H = PROFILES[profile] if direct else PROFILES['master-3x4']
    canvas = create_canvas((W, H), background)
    if single_front:
        m.composite_single_front(canvas, paths[0], fit, chosen[0], view, **screen_options)
    elif view == 'front-duo' or m.VIEWS[view].get('layout') == 'front-duo':
        m.composite_front_duo(canvas, paths, fit, chosen, device_clocks,
                              borderless=m.VIEWS[view].get('borderless', False), **screen_options)
    elif view == 'front-trio-borderless':
        m.composite_front_trio(canvas, paths, fit, chosen, device_clocks, **screen_options)
    elif view == 'front-six-borderless':
        m.composite_front_six(canvas, paths, fit, chosen, device_clocks, **screen_options)
    elif view=='multi-device':
        framing = m.SC['publicationFraming']['multi-device']
        spread = round(W * framing['sideSpread'])
        group = Image.new('RGBA', (W + 2 * spread, H))
        # Open the inner overlap slightly, then scale the fan around its center.
        for slot in m.VIEWS[view]['layers']:
            im=m.slot_layer(paths,slot,fit,chosen,device_clocks,**screen_options)
            w,h=round(m.W*slot['scale']),round(m.H*slot['scale'])
            im=im.resize((w,h),Image.Resampling.LANCZOS)
            cx,cy=slot['center']
            side_offset = {1: -spread, 2: spread}.get(slot['input'], 0)
            x,y=round(cx-w/2)+spread+side_offset,round(cy-h/2+(H-m.H)/2)
            bb=im.getchannel('A').getbbox()
            assert bb and 0<=x+bb[0] and 0<=y+bb[1] and x+bb[2]<=group.width and y+bb[3]<=H
            group.alpha_composite(im,(x,y))
        group = group.crop(group.getchannel('A').getbbox())
        canvas.alpha_composite(*m.fit_publication_layer(canvas, group, framing))
    elif m.VIEWS[view].get('layout') == 'hand-grip':
        top = m.VIEWS[view]['publicationTop']
        grip = m.layer(paths[0], view, fit, color=chosen[0], **screen_options)
        canvas.alpha_composite(grip.crop((0,top,W,top+H)))
    else:
        im=m.layer(paths[0],view,fit,color=chosen[0],**screen_options)
        bb=im.getchannel('A').getbbox()
        assert bb
        im=im.crop(bb)
        framing_key = 'flat' if view.startswith('flat') else 'angled'
        canvas.alpha_composite(*m.fit_publication_layer(canvas, im, m.SC['publicationFraming'][framing_key]))
    save_publication(canvas, output, view, profile, set_id)


def save_publication(canvas, output, view, profile, set_id):
    output.parent.mkdir(parents=True,exist_ok=True)
    result=canvas.convert('RGB')
    if result.size!=PROFILES[profile]:result=result.resize(PROFILES[profile],Image.Resampling.LANCZOS)
    if profile == "xhs" and set_id:
        work_number.draw(result, set_id)
    result.save(output)
    print(f'{output} | {view} | {profile} | {result.size} RGB PNG')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('wallpapers',nargs='+',type=Path)
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--device',choices=('studio-01', 'iphone-duo'),default='studio-01')
    p.add_argument('--view',choices=(*[k for k,v in m.VIEWS.items() if not v.get('internal')], *iphone_duo.VIEWS, *WALLPAPER_VIEWS),default='front')
    p.add_argument('--fit', choices=('cover', 'contain'),
                   help='Wallpaper fit (default: contain for borderless phone views, cover otherwise)')
    p.add_argument('--background',default='#000000',help=BACKGROUND_HELP)
    p.add_argument('--profile',choices=tuple(PROFILES),default='xhs')
    choices=p.add_mutually_exclusive_group()
    choices.add_argument('--color',type=str.lower,choices=(*m.COLORS, *iphone_duo.COLORS))
    choices.add_argument('--colors',type=str.lower,choices=m.COLORS,nargs='+',help='Per-device colors in wallpaper input order')
    lockscreen.add_arguments(p)
    p.add_argument('--set-id', help='Work number for standalone XHS mockups')
    p.add_argument('--watermark', type=json.loads, help='JSON settings or array in wallpaper order')
    p.add_argument('--device-clock', action='append', type=parse_device_clock,
                   help=('Repeat in wallpaper input order: solid[,opacity] or glass[,fill[,edge]], '
                         'optionally followed by ,font=FONT and/or ,weight=WEIGHT'))
    a = p.parse_args()
    if a.device_clock is not None and len(a.device_clock) != len(a.wallpapers):
        p.error('--device-clock requires one value per wallpaper in input order')
    if a.device == 'studio-01' and a.color is not None and a.color not in m.COLORS:
        p.error(f'Studio-01 --color choices: {", ".join(m.COLORS)}')
    try:
        import workspace
        a.output = workspace.output(a.output, a.wallpapers)
        compose(a.wallpapers,a.output,a.view,a.fit,a.background,a.profile,a.color,a.colors,
                device_clocks=a.device_clock,device=a.device,set_id=a.set_id,watermark_settings=a.watermark,**lockscreen.options(a))
    except ValueError as error:
        p.error(str(error))
