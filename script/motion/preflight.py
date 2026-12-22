"""Lock-window planning and endpoint checks, independent of promotional timing."""
import json
import math
import subprocess
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter, ImageStat
from livp import require
from timeline import FF, GRID, LOCK_MARKER, action_indices, grid_count

PROFILES = json.loads(Path(__file__).with_name('playback.json').read_text(encoding='utf-8'))
SIZE = (856, 1852)


def window(name):
    require(isinstance(name, str) and name in PROFILES, f'Unknown playback profile: {name}')
    first = PROFILES[name]['start']
    require(type(first) is int and 0 <= first < LOCK_MARKER, 'Invalid playback profile')
    return range(first, LOCK_MARKER + 1)


def describe(name):
    span = window(name)
    return dict(playback=name, count=len(span), marker=LOCK_MARKER, **PROFILES[name])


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
    result.update(distance=distance, meanStep=mean, meanRatio=mean/size, riskRatio=ratio,
                  advisory=('低' if ratio <= .05 else '优先考虑' if ratio <= .10 else
                            '留意跳动' if ratio <= .20 else '高速跳动风险较高'))
    return result


def regions(settings):
    require(isinstance(settings, dict) and not set(settings) - {'subject', 'fixed'},
            'protection accepts subject and fixed')
    for box in settings.values():
        require(isinstance(box, list) and len(box) == 4 and all(type(x) is int for x in box)
                and 0 <= box[0] < box[2] <= SIZE[0] and 0 <= box[1] < box[3] <= SIZE[1],
                'Expected [left,top,right,bottom] within 856 x 1852')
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
    require(max(limits) < 3, f'Endpoint mismatch: {errors}')
    return errors


def read_frames(source, indices):
    # One decode pass; do not retain the entire full-resolution movie.
    select = '+'.join(rf'eq(n\,{i})' for i in indices)
    vf = f'{GRID},select={select},scale=856:1852:force_original_aspect_ratio=increase,crop=856:1852'
    cmd = FF + ['-protocol_whitelist','file,pipe','-i',str(source.resolve()),'-map','0:v:0',
                '-vf',vf,'-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-']
    data = subprocess.check_output(cmd)
    stride = SIZE[0] * SIZE[1] * 3
    require(len(data) == stride*len(indices), 'Missing selected frames')
    for i in range(len(indices)):
        yield Image.frombytes('RGB', SIZE, data[i*stride:(i+1)*stride])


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
        require(fixed < 3, f'Fixed region changed: {fixed}')
    return result


def preflight(master, still, preset, action, span, boxes):
    with Image.open(still) as photo:
        target = photo.resize(SIZE)
    count = grid_count(master)
    require(count > 0, 'Empty master')
    if preset:
        indices = list(span)
        source = preset
    else:
        indices = action_indices(count, action, span.start)
        source = master
    # The master is independently checked even if the lock uses a hand-arranged clip.
    master_end = next(read_frames(master, [count-1]))
    return {'masterCount': count, 'masterEnd': check_endpoint(master_end, target, boxes),
            'lockSource': str(source), 'sourceFrames': indices,
            'lock': inspect_motion(read_frames(source, indices), target, boxes)}
