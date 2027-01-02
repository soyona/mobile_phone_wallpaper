"""Offline iPhone lock screen and Xiaohongshu Live Photo production."""
import argparse
import datetime
import hashlib
import importlib.util
import io
import json
import math
import time
import shutil
import subprocess
import sys
import tempfile
import uuid
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

ROOT = Path(__file__).resolve().parents[2]
STUDIO = ROOT / 'library/devices/Generic/Studio-01/source'
sys.path[:0] = [str(ROOT / 'script/livp'), str(STUDIO), str(ROOT / 'script')]
import watermark
import work_number
import workspace
from livp import inspect, package, require
from render import W, H, assemble, cover, wallpaper_template
from lock_settings import (read_object, output_size, COORD_SIZE, DEFAULT_KEY, DEFAULT_LOCK_SIZE, DEFAULT_PLAYBACK,
    LOCK_SIZES, LOCK_FRAMES, LOCK_MARKER, QUALITY, SETTINGS, SOURCE_FPS, STILL_SIZE, TIME_SCALE)
from timeline import FF, GRID, action_filter, build, grid_count, load_profile, prepare_timeline
from preflight import compact_report, PROFILES, describe, estimate, preflight, regions, window, check_endpoint
from size_probe import with_master
import pillow_heif

PROMO_VIEWS = {'front': 'front', 'borderless': 'front-borderless', 'fullscreen': 'fullscreen'}
FULL_SIZE = (W, H)
DISPLAY_LEAD = 26
DISPLAY_ACTION = 150
DISPLAY_TAIL = 4
DISPLAY_END = DISPLAY_LEAD + DISPLAY_ACTION
DISPLAY_FRAMES = DISPLAY_END + DISPLAY_TAIL
MOCKUP_SIZE = (1080, 1440)


def studio():
    spec = importlib.util.spec_from_file_location('publication', STUDIO / 'compose-publication.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check():
    from runpy import run_path
    run_path(str(ROOT / 'script/live/check.py'), run_name='__main__')


def compose_frame(pub, src, dst, view, style, mark=None, set_id=None):
    lock = view == 'front'
    opts = dict(screen_mode='lockscreen' if lock else 'wallpaper')
    if lock:
        opts.update(pub.parse_device_clock(style.get('clock','solid,0.70,font=classic,weight=regular')))
    if mark is not None:
        opts['watermark_settings'] = [mark]
    with redirect_stdout(io.StringIO()):
        pub.compose([src], dst, view=view, fit='contain', profile='xhs', set_id=set_id,
                    background=style.get('background','#C4C6CB'),
                    color=style.get('color','silver') if lock else None, **opts)


def display_indices(count, style):
    require(9<=count<=600,f'Use a short SDR master of 9 to 600 frames at {SOURCE_FPS} fps')
    interval = style.get('range',[0,count-1])
    require(isinstance(interval,list) and len(interval)==2,'Expected display.range = [start, end]')
    start, stop = interval
    require(type(start) is int and type(stop) is int and 0<=start<stop<count,
            'Invalid inclusive display frame range')
    return [start+round((stop-start)*i/(DISPLAY_ACTION-1)) for i in range(DISPLAY_ACTION)]


def publicity(master, still, style, folder, view, set_id=None, details=None):
    indices = display_indices(grid_count(master),style)
    full = view=='fullscreen'
    photo = folder/'photo.png'
    frames = folder/'frames'
    frames.mkdir()
    selected = sorted(set(indices))
    expression = '+'.join(rf'eq(n\,{i})' for i in selected)
    w,h = FULL_SIZE if full else (856,1852)
    flags = ':flags=lanczos' if full else ''
    vf = (f'{GRID},select={expression},scale={w}:{h}:force_original_aspect_ratio=increase{flags},'
          f'crop={w}:{h},setsar=1')
    subprocess.run(FF+['-protocol_whitelist','file,pipe','-i',str(master),'-map','0:v:0',
                       '-vf',vf,'-fps_mode','passthrough',str(frames/'%d.png')],check=True)
    paths = {index:frames/f'{i}.png' for i,index in enumerate(selected,1)}
    mark = None
    if view != 'front':
        mark = watermark.Watermark(style.get('watermark'))
    if full:
        with Image.open(still) as image:
            mark.apply(image.resize(FULL_SIZE, Image.Resampling.LANCZOS)).save(photo)
    else:
        pub = studio()
        compose_frame(pub, still, photo, view, style, mark, set_id)
    cache = {}
    for n in range(DISPLAY_FRAMES):
        # Hold the still for the marker, then play the full action with no extra lead-in.
        target = folder/f'{n:03}.png'
        if n<DISPLAY_LEAD or n>=DISPLAY_END:
            shutil.copyfile(photo,target)
            continue
        src = paths[indices[n-DISPLAY_LEAD]]
        key = hashlib.sha256(src.read_bytes()).digest()
        if key not in cache:
            if full:
                with Image.open(src) as image:
                    mark.apply(image.convert('RGB')).save(target)
            else:
                compose_frame(pub, src, target, view, style, mark, set_id)
            cache[key] = target
        else:
            target.write_bytes(cache[key].read_bytes())
    if details is not None:
        details['display'] = [indices[0], indices[-1]]
        details['watermark'] = (mark.resolved or 'skipped: small display') if mark else 'clock signature'
    movie = folder/'encoded.mov'
    subprocess.run(FF+['-framerate','60','-i',str(folder/'%03d.png'),'-an','-map_metadata','-1',
                       '-c:v','libx265','-preset','fast','-crf','15','-pix_fmt','yuv420p',
                       '-x265-params','log-level=error:bframes=0:pools=4','-tag:v','hvc1',
                       '-video_track_timescale','600','-movie_timescale','600',str(movie)],check=True)
    uid = str(uuid.uuid4()).upper().encode()
    mov = assemble(movie.read_bytes(),None,uid,frame_count=DISPLAY_FRAMES)
    heic = cover(photo.read_bytes(),uid)
    name = 'LIVE_'+uid[:8].decode()+'.HEIC'
    stamp = datetime.datetime.now().timetuple()[:6]
    return package([(zipfile.ZipInfo(name+ext,stamp),data)
                    for ext,data in [('.heic',heic),('.mov',mov)]])


def verify(raw, folder, lock, *, fullscreen=False, playback=DEFAULT_PLAYBACK, protection=None, lock_size=DEFAULT_LOCK_SIZE):
    (_,a),(_,v) = inspect(raw)
    pillow_heif.register_heif_opener()
    im = Image.open(io.BytesIO(a))
    uid = im.getexif().get_ifd(34665)[37500][32:-1]
    require(len(uid)==36 and v.count(uid)==1,'Invalid HEIC/MOV pair')
    promo_size = FULL_SIZE if fullscreen else MOCKUP_SIZE
    require(im.size==(STILL_SIZE if lock else promo_size), 'Unexpected cover size')
    movie = folder/'verified.mov'
    movie.write_bytes(v)
    size = lock_size if lock else promo_size
    marker = LOCK_MARKER if lock else DISPLAY_LEAD-1
    cmd = FF+['-i',str(movie),'-map','0:v:0','-fps_mode','passthrough','-enc_time_base:v',f'1:{TIME_SCALE}' if lock else '1:600']
    subprocess.run(cmd+['-vf','scale=214:463','-pix_fmt','gray','-f','rawvideo',
                        str(folder/'gray.raw')],check=True)
    pixels = (folder/'gray.raw').read_bytes()
    step = 214*463
    require(len(pixels)==step*(output_size(playback)[0] if lock else DISPLAY_FRAMES),'Frame count mismatch')
    frames = [Image.frombytes('L',(214,463),pixels[i:i+step]) for i in range(0,len(pixels),step)]
    active = frames[window(playback).start:marker+1] if lock else frames
    if fullscreen:
        active = frames[DISPLAY_LEAD:DISPLAY_END]
    changes = [ImageChops.difference(x,y).getextrema()[1] for x,y in zip(active,active[1:])]
    require(max(changes)>5,'No visible movement detected in action')
    frame = Image.open(io.BytesIO(subprocess.check_output(cmd+['-vf',rf'select=eq(n\,{marker})',
                       '-frames:v','1','-f','image2pipe','-c:v','png','-'])))
    require(frame.size==size,'Unexpected movie dimensions')
    error = ImageStat.Stat(ImageChops.difference(frame.convert('RGB'), im.convert('RGB').resize(size))).mean
    require(max(error)<QUALITY['maxError'], f'Marker mismatch: {error}')
    result = dict(size=size, markerError=max(error), verified=True)
    if lock and protection:
        result['endpoint'] = check_endpoint(frame.convert('RGB'), im.convert('RGB').resize(size), protection)
        print('Endpoint errors:',result['endpoint'])
    print('Verified dimensions, motion, marker and pair', size)
    return result


def preview(source, folder):
    """Extract a presentation video and review strip outside the release folder."""
    (_, _), (_, video) = inspect(source.read_bytes())
    folder.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as work:
        mov = Path(work)/'source.mov'
        mov.write_bytes(video)
        inputs = FF+['-i',str(mov),'-map','0:v:0','-an']
        subprocess.run(inputs+['-map_metadata','-1','-c:v','libx264','-crf','16',
                               '-pix_fmt','yuv420p','-movflags','+faststart',
                               str(folder/'preview.mp4')],check=True)
        subprocess.run(inputs+['-vf','fps=4,scale=240:-2,tile=4x3','-frames:v','1',
                               str(folder/'review.png')],check=True)
    print(folder)


def key_layout(count):
    if count in (9, 14):
        return (3, 3) if count == 9 else (7, 2)
    cols = min(count, round(math.sqrt(count * 463 / 214)))
    return cols, math.ceil(count / cols)


def keys(source, grid, span, out, page_size):
    size = page_size or len(span)
    pages = [(i, min(i+size, len(span))) for i in range(0, len(span), size)]
    paths = [out if i == 0 else out.with_name(f'{out.stem}-{i+1:02}.png')
             for i in range(len(pages))]
    require(not any(path.exists() for path in paths), 'Choose unused key sheet paths')
    vf = (grid+f',trim=start_frame={span.start}:end_frame={span.stop},'
          'scale=214:463:force_original_aspect_ratio=increase,crop=214:463,setsar=1')
    data = subprocess.check_output(FF+['-protocol_whitelist','file,pipe','-i',str(source),
                                       '-vf',vf,'-fps_mode','passthrough','-pix_fmt','rgb24',
                                       '-f','rawvideo','-'])
    stride = 214*463*3
    require(len(data) == stride*len(span), 'Incomplete key frame sequence')
    out.parent.mkdir(parents=True, exist_ok=True)
    sheets = []
    for path, (first, stop) in zip(paths, pages):
        cols, rows = key_layout(stop-first)
        sheet = Image.new('RGB', (214*cols, 463*rows))
        for n in range(first, stop):
            tile = Image.frombytes('RGB', (214,463), data[n*stride:(n+1)*stride])
            pos = n-first
            sheet.paste(tile, (214*(pos%cols), 463*(pos//cols)))
        with path.open('xb') as file:
            sheet.save(file, 'PNG')
        sheets.append(dict(path=str(path), lock=[span[first], span[stop-1]], columns=cols))
    return sheets


def export_promo(task, master, still, style, number, out):
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        details = {}
        raw = publicity(master, still, style, folder, PROMO_VIEWS[task], number, details)
        details.update(verify(raw, folder, False, fullscreen=task=='fullscreen'))
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open('xb') as stream:
            stream.write(raw)
    return details


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').digest()


def promo_batch(config, cfg, out, set_id):
    """One immutable recipe, separate verified candidates. No persistent job files."""
    master, still = (config.parent/cfg[k] for k in ('master','still'))
    style = cfg.get('display', {})
    inputs = (master, still)
    fingerprints = [digest(p) for p in inputs]
    number = work_number.resolve([config, master, still, out], set_id)
    def unchanged():
        require(read_object(config) == cfg and
                work_number.resolve([config, master, still, out], set_id) == number and
                all(digest(p) == d for p, d in zip(inputs, fingerprints)),
                'Batch input changed; discard this batch and use a new directory')
    unchanged()
    out.mkdir(parents=True, exist_ok=False)
    done = []
    reports = {}
    for task in PROMO_VIEWS:
        dest = out/(task+'.livp')
        step = 'encode'
        try:
            with redirect_stdout(io.StringIO()):
                reports[task] = export_promo(task, master, still, style, None if task=='fullscreen' else number, dest)
                step = 'preview'
                preview(dest, out/task)
            step = 'inputs'
            unchanged()
        except Exception as exc:
            raise ValueError(f'{task}/{step} failed: {exc}; completed={done}; incomplete batch {out}') from exc
        done.append(task)
    return dict(folder=str(out), completed=done, setId=number, views=reports,
                files='<view>.livp, <view>/preview.mp4, <view>/review.png')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('task',choices=['check','settings','profiles','plan','preflight','keys','lock',*PROMO_VIEWS,'preview','promo-batch'])
    parser.add_argument('config',type=Path,nargs='?')
    parser.add_argument('output',type=Path,nargs='?')
    parser.add_argument('--set-id', help='Work number for standalone mockups')
    parser.add_argument('--summary', action='store_true', help='One compact JSON result')
    parser.add_argument('--profile', choices=PROFILES, help='Filter settings or profiles')
    parser.add_argument('--page-size', type=int, help='Maximum keys per PNG')
    args = parser.parse_args()
    if args.profile and args.task not in ('settings','profiles'):
        parser.error('--profile applies to settings and profiles')
    if args.page_size is not None and (args.task != 'keys' or args.page_size < 1):
        parser.error('--page-size requires keys and a positive integer')
    if not args.summary and args.task != 'promo-batch':
        return execute(args, parser)
    start = time.monotonic()
    try:
        with redirect_stdout(io.StringIO()):
            result = execute(args, parser)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f'{args.task}: {exc}\n')
    print(json.dumps(dict(task=args.task, seconds=round(time.monotonic()-start, 2),
                          result=result), ensure_ascii=False, separators=(',',':')))


def execute(args, parser):
    if args.config and (group := workspace.group_for(args.config)):
        workspace.require_kind(group, 'live')
    if args.output and args.config:
        args.output = workspace.output(args.output, [args.config], 'live')
    if args.task=='check':
        check()
        return dict(verified=True)
    names = [args.profile] if args.profile else PROFILES
    if args.task=='settings':
        native = load_profile()
        _, info, _, _, _ = prepare_timeline(native, compact=True, dense=True)
        width = SETTINGS['template']['infoBytes']
        distinct = len({info[n:n+width] for n in range(0, len(info), width)})
        if args.summary:
            return dict(distinctMetadataSamples=distinct, profiles={n:describe(n)['timing'] for n in names})
        print(json.dumps(dict(parameters=SETTINGS, distinctMetadataSamples=distinct,
                              profiles=[describe(name) for name in names]),
                         ensure_ascii=False, indent=2))
        return
    if args.task=='profiles':
        if args.summary:
            return {n:dict(count=len(window(n)), status=PROFILES[n].get('status')) for n in names}
        print(json.dumps([describe(name) for name in names],ensure_ascii=False,indent=2))
        return
    if args.task=='preview':
        if not args.config or not args.output or args.config.suffix.lower()!='.livp':
            parser.error('Supply a promotional LIVP and a new preview directory')
        preview(args.config,args.output)
        return str(args.output)
    report = args.task in ('plan','preflight')
    if not args.config or (not report and not args.output):
        parser.error('Supply motion.json and a new output path')
    if report and args.output:
        parser.error('Reports are printed to stdout. Supply only the config path.')
    out = args.output
    suffix = '.png' if args.task=='keys' else '.livp'
    if not report and args.task != "promo-batch":
        require(out.suffix.lower()==suffix and not out.exists(),f'Choose an unused {suffix} path')
    cfg = read_object(args.config)
    require(isinstance(cfg,dict) and
            not set(cfg)-{'master','still','action','prearranged','display','playback','plan','protection','lockSize','deviceTest'},
            'Invalid motion config or unknown field')
    profile = cfg.get('playback',DEFAULT_PLAYBACK)
    span = window(profile)
    frames, _ = output_size(profile)
    boxes = regions(cfg.get('protection',{}))
    key = cfg.get('lockSize', DEFAULT_KEY)
    require(isinstance(key, str) and key in LOCK_SIZES, 'lockSize must be one of: ' + ', '.join(LOCK_SIZES))
    lock_size = LOCK_SIZES[key]
    # Existing configs use the original coordinate system at either resolution.
    boxes = {name: tuple(round(x * lock_size[i % 2] / COORD_SIZE[i % 2])
                         for i, x in enumerate(box)) for name, box in boxes.items()}
    require(all(x0 < x1 and y0 < y1 for x0,y0,x1,y1 in boxes.values()),
            'Protection region collapsed at selected size')
    summary = describe(profile)
    summary['lockSize'] = key
    if 'plan' in cfg:
        summary['plan'] = estimate(cfg['plan'],span)
    if args.task in ('plan','preflight','keys','lock'):
        load_profile()  # Never plan against timing that disagrees with the cached movie.
    if args.task=='plan':
        require('plan' in cfg,'Supply a plan with size and distance or positions')
        if args.summary:
            return compact_report(summary, None)
        print(json.dumps(summary,ensure_ascii=False,indent=2))
        return
    require({'master','still'}<=cfg.keys(),'Expected master and still')
    style = cfg.get('display',{})
    require(isinstance(style,dict) and not set(style)-{'background','clock','color','range','watermark'},
            'Display accepts background, clock, color, range and watermark')
    base = args.config.parent
    still = base/cfg['still']
    master = base/cfg['master']
    with Image.open(still,formats=['PNG']) as im:
        require(im.size==STILL_SIZE and im.mode=='RGB' and not im.is_animated
                and 'transparency' not in im.info,f'Expected opaque {STILL_SIZE} RGB PNG')
    require(master.is_file() and master.suffix.lower() in ('.mp4','.mov'),'Missing local master')
    preset = cfg.get('prearranged')
    require(not ('prearranged' in cfg and 'action' in cfg),'Choose prearranged or action')
    if 'prearranged' in cfg:
        require(isinstance(preset,str) and preset and (base/preset).is_file() and
                (base/preset).suffix.lower() in ('.mp4','.mov') and grid_count(base/preset)==frames,
                f'Expected {frames} prearranged frames on the {SOURCE_FPS} fps grid')
    if args.task=='preflight' or (args.task=='lock' and boxes):
        summary.update(preflight(master,still,base/preset if preset else None,cfg.get('action'),span,boxes,lock_size,profile))
        if args.task=='preflight':
            display = display_indices(summary['masterCount'],style)
            summary['display'] = {'start':display[0], 'end':display[-1], 'samples':len(display)}
            if args.summary:
                mode = 'prearranged' if preset else 'manual' if 'frames' in (cfg.get('action') or {}) else 'auto'
                return compact_report(summary, mode)
            print(json.dumps(summary,ensure_ascii=False,indent=2))
            return
    if args.task=='keys':
        source = base/preset if preset else master
        grid = GRID if preset else action_filter(source,cfg.get('action'),span.start,frames,profile)
        sheets = keys(source, grid, span, out, args.page_size)
        for sheet in sheets:
            print(sheet['path'])
        return sheets
    if args.task == 'promo-batch':
        import production
        group = workspace.group_for(args.config)
        if not group or not production.modern(group):
            return promo_batch(args.config, cfg, out, args.set_id)
        state = production.load(group)
        configs = list(production.validate_live(group,state).values())
        index = configs.index(workspace.absolute(args.config))
        result = promo_batch(args.config, cfg, out, args.set_id)
        labels = ('封面' if not index else '锁屏','无边框','全屏')
        files = {f'{index*3+i:02}-{labels[i-1]}.livp':out/(task+'.livp')
                 for i,task in enumerate(PROMO_VIEWS,1)}
        production.install(group,files)
        result['files'] = ['publish/xhs/live/'+name for name in files]
        return result
    if args.task == 'lock':
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            data = build(base/preset if preset else master, compact=True,dense=True,
                         retime=not preset,action=cfg.get('action'),start_frame=span.start,compact_size=lock_size,playback=profile)
            clip = folder/'compact.livp'
            clip.write_bytes(data)
            raw = with_master(clip,still,compact_size=lock_size)
            details = verify(raw,folder,True,playback=profile,protection=boxes,lock_size=lock_size)
            out.parent.mkdir(parents=True,exist_ok=True)
            with out.open('xb') as stream:
                stream.write(raw)
    else:
        number = None if args.task == "fullscreen" else work_number.resolve(
            [args.config, master, still, out], args.set_id)
        details = export_promo(args.task, master, still, style, number, out)
    print(out)
    return dict(path=str(out), **details)


if __name__=='__main__':
    main()
