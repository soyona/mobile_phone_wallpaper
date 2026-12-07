"""Platform-specific publication composition; retains independent 9:16 source assets."""
import argparse
import importlib.util
import sys
from pathlib import Path
from PIL import Image
from canvas_background import BACKGROUND_HELP, create_canvas
import lockscreen
sys.dont_write_bytecode=True

ROOT=Path(__file__).resolve().parent.parent
spec=importlib.util.spec_from_file_location('studio_scenes',ROOT/'source/compose-scenes.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

PROFILES={'xhs':(1080,1440),'master-3x4':(2160,2880),'master-9x16':(2160,3840)}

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


def compose(wallpapers,output,view='front',fit='cover',background='#000000',profile='xhs',color='silver',colors=None,device_clocks=None,**screen_options):
    paths=[Path(p) for p in wallpapers];output=Path(output)
    if len(paths)!=m.VIEWS[view]['count']:raise ValueError(f'{view} requires {m.VIEWS[view]["count"]} wallpaper(s)')
    if output.suffix.lower()!='.png' or any(output.resolve()==p.resolve() for p in paths):raise ValueError('Require independent PNG output')
    chosen=m.resolve_colors(color,colors,len(paths))
    if device_clocks is not None:
        if len(device_clocks) != len(paths):
            raise ValueError('Supply one device clock per wallpaper in input order')
        if len(paths) == 1:
            screen_options.update(device_clocks[0])
            device_clocks = None
    lockscreen.capture_datetime(screen_options)
    if profile=='master-9x16':
        return m.compose_scene(paths,output,view,fit,background,color,colors,device_clocks,**screen_options)
    # Compose on a 2x publication master, never stretch or crop a device.
    W,H=2160,2880
    canvas=create_canvas((W, H), background)
    if view == 'front-borderless':
        m.composite_front_borderless(canvas, paths, fit, chosen, device_clocks, **screen_options)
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
        framing_key = 'front' if view == 'front' else 'flat' if view.startswith('flat') else 'angled'
        canvas.alpha_composite(*m.fit_publication_layer(canvas, im, m.SC['publicationFraming'][framing_key]))
    output.parent.mkdir(parents=True,exist_ok=True)
    result=canvas.convert('RGB')
    if result.size!=PROFILES[profile]:result=result.resize(PROFILES[profile],Image.Resampling.LANCZOS)
    result.save(output)
    print(f'{output} | {view} | {profile} | {result.size} RGB PNG')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('wallpapers',nargs='+',type=Path)
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--view',choices=tuple(k for k,v in m.VIEWS.items() if not v.get('internal')),default='front')
    p.add_argument('--fit',choices=('cover','contain'),default='cover')
    p.add_argument('--background',default='#000000',help=BACKGROUND_HELP)
    p.add_argument('--profile',choices=tuple(PROFILES),default='xhs')
    choices=p.add_mutually_exclusive_group()
    choices.add_argument('--color',type=str.lower,choices=m.COLORS,default='silver')
    choices.add_argument('--colors',type=str.lower,choices=m.COLORS,nargs='+',help='Per-device colors in wallpaper input order')
    lockscreen.add_arguments(p)
    p.add_argument('--device-clock', action='append', type=parse_device_clock,
                   help=('Repeat in wallpaper input order: solid[,opacity] or glass[,fill[,edge]], '
                         'optionally followed by ,font=FONT and/or ,weight=WEIGHT'))
    a = p.parse_args()
    if a.device_clock is not None and len(a.device_clock) != len(a.wallpapers):
        p.error('--device-clock requires one value per wallpaper in input order')
    compose(a.wallpapers,a.output,a.view,a.fit,a.background,a.profile,a.color,a.colors,
            device_clocks=a.device_clock,**lockscreen.options(a))
