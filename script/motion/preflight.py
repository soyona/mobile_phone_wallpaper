"""Lock-window planning and endpoint checks, independent of promotional timing."""
import math
import subprocess

from PIL import Image, ImageChops, ImageFilter, ImageStat
from livp import require
from lock_settings import DEFAULT_PLAYBACK, COORD_SIZE, LOCK_MARKER, PROFILES, QUALITY, timing
from timeline import FF, GRID, action_indices, grid_count

SIZE = COORD_SIZE  # Stable input coordinates for protection boxes.


def window(name):
    require(isinstance(name, str) and name in PROFILES, f'Unknown playback profile: {name}')
    first = PROFILES[name]['start']
    require(type(first) is int and 0 <= first < LOCK_MARKER, 'Invalid playback profile')
    return range(first, LOCK_MARKER + 1)


def describe(name):
    span = window(name)
    return dict(playback=name, count=len(span), marker=LOCK_MARKER, timing=timing(span.start, name), **PROFILES[name])


def finite(x):
    return type(x) in (int, float) and math.isfinite(x)


def estimate(plan, span):
    """Positions are per displayed sample. A total alone only estimates the mean."""
    require(isinstance(plan, dict) and not set(plan) - {'size', 'distance', 'positions'},
            'plan accepts size and either distance or positions')
    size = plan.get('size')
    require(finite(size) and size > 0, 'Expected a positive subject size in pixels')
    require(('positions' in plan) != ('distance' in plan), 'Choose distance or positions')
    result = {'size': size}
    if 'positions' in plan:
        pts = plan['positions']
        require(isinstance(pts, list) and len(pts) == len(span) and
                all(isinstance(p, list) and len(p) == 2 and all(map(finite, p)) for p in pts),
                f'Provide {len(span)} positions [x,y] in lock pixels')
        steps = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
        distance = sum(steps)
        result['maxStep'] = max(steps)
        result['lastSteps'] = steps[-3:]
        result['reversals'] = [i for i, (a, b, c) in enumerate(zip(pts, pts[1:], pts[2:]), span.start+1)
                               if sum((v-u)*(w-v) for u,v,w in zip(a,b,c)) < 0]
    else:
        distance = plan['distance']
        require(finite(distance) and distance >= 0, 'Expected non-negative path length')
    mean = distance / (len(span)-1)
    ratio = result.get('maxStep', mean) / size
    low, preferred, warning = QUALITY['riskRatios']
    result.update(distance=distance, meanStep=mean, meanRatio=mean/size, riskRatio=ratio,
                  advisory=('低' if ratio <= low else '优先考虑' if ratio <= preferred else
                            '留意跳动' if ratio <= warning else '高速跳动风险较高'))
    return result


def regions(settings):
    require(isinstance(settings, dict) and not set(settings) - {'subject', 'fixed'},
            'protection accepts subject and fixed')
    for box in settings.values():
        require(isinstance(box, list) and len(box) == 4 and all(type(x) is int for x in box)
                and 0 <= box[0] < box[2] <= SIZE[0] and 0 <= box[1] < box[3] <= SIZE[1],
                f'Expected [left,top,right,bottom] within {SIZE}')
    return settings


def error(a, b):
    return max(ImageStat.Stat(ImageChops.difference(a, b)).mean)


def structure_error(a, b):
    # Suppress one-pixel grain before comparing a small region across codecs.
    kernel = ImageFilter.GaussianBlur(1)
    return error(a.filter(kernel), b.filter(kernel))


def check_endpoint(frame, still, boxes):
    errors = {'overall': error(frame, still)}
    limits = [errors['overall']]
    for name, box in boxes.items():
        a,b = frame.crop(box), still.crop(box)
        errors[name] = {'raw': error(a,b), 'structure': structure_error(a,b)}
        limits.append(errors[name]['structure'])
    require(max(limits) < QUALITY['maxError'], f'Endpoint mismatch: {errors}')
    return errors


def read_frames(source, indices, size=SIZE):
    # One decode pass; do not retain the entire full-resolution movie.
    select = '+'.join(rf'eq(n\,{i})' for i in indices)
    vf = f'{GRID},select={select},scale={size[0]}:{size[1]}:force_original_aspect_ratio=increase,crop={size[0]}:{size[1]}'
    cmd = FF + ['-protocol_whitelist','file,pipe','-i',str(source.resolve()),'-map','0:v:0',
                '-vf',vf,'-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-']
    data = subprocess.check_output(cmd)
    stride = size[0] * size[1] * 3
    require(len(data) == stride*len(indices), 'Missing selected frames')
    for i in range(len(indices)):
        yield Image.frombytes('RGB', size, data[i*stride:(i+1)*stride])


def inspect_motion(frames, still, boxes):
    previous = None
    changes = []
    brightness = []
    fixed = 0.
    for frame in frames:
        if 'fixed' in boxes:
            box = boxes['fixed']
            fixed = max(fixed, structure_error(frame.crop(box), still.crop(box)))
        sample = frame.crop(boxes['subject']) if 'subject' in boxes else frame
        brightness.append(ImageStat.Stat(sample.convert('L')).mean[0])
        if previous is not None:
            changes.append(error(previous, sample))
        previous = sample
        endpoint = frame
    require(previous is not None, 'Missing motion')
    result = {'endpoint': check_endpoint(endpoint, still, boxes),
              'changes': changes,
              'brightnessSteps': [b-a for a,b in zip(brightness,brightness[1:])],
              'lastChanges': changes[-3:], 'peakChange': max(changes, default=0)}
    if 'fixed' in boxes:
        result['fixedPeak'] = fixed
        require(fixed < QUALITY['maxError'], f'Fixed region changed: {fixed}')
    return result


def compact_report(report, mode):
    """Keep endpoint evidence and locate transitions in both frame grids."""
    keys = ('playback', 'start', 'marker', 'count', 'lockSize', 'plan',
            'masterCount', 'masterEnd', 'display')
    result = {k: report[k] for k in keys if k in report}
    if 'lock' not in report:
        return result
    frames = report['sourceFrames']
    lock = report['lock']
    result.update(mode=mode, sourceRange=[frames[0], frames[-1]],
                  endpoint=lock['endpoint'])
    if 'fixedPeak' in lock:
        result['fixedPeak'] = lock['fixedPeak']
    for key in ('changes', 'brightnessSteps'):
        values = lock[key]
        i = max(range(len(values)), key=lambda j: abs(values[j]))
        start = report['start'] + i
        result[key] = dict(peak=values[i], lockPair=[start, start+1],
                           sourcePair=frames[i:i+2], last=values[-3:])
    return result


def preflight(master, still, preset, action, span, boxes, size=SIZE, playback=DEFAULT_PLAYBACK):
    with Image.open(still) as photo:
        target = photo.resize(size)
    count = grid_count(master)
    require(count > 0, 'Empty master')
    if preset:
        indices = list(span)
        source = preset
    else:
        indices = action_indices(count, action, span.start, playback)
        source = master
    # The master is independently checked even if the lock uses a hand-arranged clip.
    master_end = next(read_frames(master, [count-1], size))
    return {'masterCount': count, 'masterEnd': check_endpoint(master_end, target, boxes),
            'lockSource': str(source), 'sourceFrames': indices,
            'lock': inspect_motion(read_frames(source, indices, size), target, boxes)}
