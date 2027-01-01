"""One source for Live lock settings. No media or runtime dependencies."""
import json
import re
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[1] / 'motion'


def read_object(path):
    def unique(items):
        result = dict(items)
        if len(result) != len(items):
            raise ValueError(f'{path}: duplicate key')
        return result
    data = json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=unique)
    if not isinstance(data, dict):
        raise ValueError(f'{path}: expected a JSON object')
    return data


def check(ok, message):
    if not ok:
        raise ValueError(f'Invalid lock settings: {message}')


def keys(obj, expected, label):
    check(isinstance(obj, dict) and set(obj) == set(expected.split()), label)


def size(value):
    check(isinstance(value, str) and re.fullmatch(r'[1-9]\d*x[1-9]\d*', value), 'expected WIDTHxHEIGHT')
    pair = tuple(map(int, value.split('x')))
    check(all(x % 2 == 0 for x in pair), 'dimensions must be even')
    return pair


def integer(n):
    return type(n) is int and n > 0


def validate(cfg, profiles):
    keys(cfg, 'defaults videoSizes coordinateSize stillSize timeline template stabilizeRange encoding quality', 'lock.json keys')
    defaults, t, template = cfg['defaults'], cfg['timeline'], cfg['template']
    keys(defaults, 'lockSize playback', 'defaults')
    keys(t, 'sourceFps frameCount markerFrame', 'timeline')
    keys(template, 'timeScale durationTicks markerTicks infoSamples infoBytes', 'template')
    check(all(map(integer, (*t.values(), *template.values()))), 'positive integer timing and metadata fields')
    n, marker = t['frameCount'], t['markerFrame']
    before, duration = template['markerTicks'], template['durationTicks']
    check(0 < marker < n and marker <= before and n-marker <= duration-before,
          'marker and frame count must allow at least one tick per frame')
    check(n == round(duration*t['sourceFps']/template['timeScale']),
          'frameCount must match the source grid over the template duration')
    check(isinstance(profiles, dict) and profiles, 'missing playback profiles')
    for name, profile in profiles.items():
        check(isinstance(profile, dict) and type(profile.get('start')) is int and
              0 <= profile['start'] < marker, f'{name}.start outside action window')
        if 'timelineFrom' in profile:
            ref = profile['timelineFrom']
            check(isinstance(ref,str) and isinstance(profiles.get(ref),dict) and
                  'extension' in profiles[ref] and 'extension' not in profile,
                  f'{name}: expected a direct extended timeline reference')
        if 'curve' in profile or 'sourceStart' in profile:
            first, points = profile.get('sourceStart'), profile.get('curve')
            check(type(first) in (int,float) and 0 <= first < 1 and
                  isinstance(points,list) and len(points)>=2 and
                  all(isinstance(p,list) and len(p)==2 and
                      all(type(v) in (int,float) and 0<=v<=1 for v in p) for p in points) and
                  points[0]==[0,0] and points[-1]==[1,1] and
                  all(x<u and y<v for (x,y),(u,v) in zip(points,points[1:])),
                  f'{name}: invalid sourceStart or curve')
        if 'extension' in profile:
            ext = profile['extension']
            keys(ext, 'frameCount durationTicks', 'extension')
            check(all(map(integer, ext.values())) and ext['frameCount'] > n and
                  ext['durationTicks'] > duration and
                  ext['frameCount'] * template['timeScale'] == ext['durationTicks'] * t['sourceFps'],
                  'extension must lengthen the native timeline on the source grid')
        check(not {'count','marker','playback','timing'} & profile.keys(), f'{name}: reserved report fields')
    check(isinstance(defaults['playback'], str) and defaults['playback'] in profiles, 'default playback')
    sizes = cfg['videoSizes']
    check(isinstance(sizes, list) and sizes and all(size(s) for s in sizes) and
          len(set(sizes)) == len(sizes) and defaults['lockSize'] in sizes, 'videoSizes/default lockSize')
    size(cfg['stillSize'])
    size(cfg['coordinateSize'])
    freeze = cfg['stabilizeRange']
    check(isinstance(freeze,list) and len(freeze)==2 and all(type(x) is int for x in freeze)
          and 0 <= freeze[0] < freeze[1] <= template['infoBytes'], 'stabilizeRange must be inside each sample')
    enc = cfg['encoding']
    keys(enc, 'pixelFormat preset crf keyInterval bFrames pools', 'encoding')
    check(enc['pixelFormat'] in ('yuv420p','yuv420p10le') and
          enc['preset'] in 'ultrafast superfast veryfast faster fast medium slow slower veryslow placebo'.split()
          and type(enc['crf']) is int and 0 <= enc['crf'] <= 51
          and integer(enc['keyInterval']) and integer(enc['pools']), 'HEVC options')
    check(type(enc['bFrames']) is int and enc['bFrames']==0,
          'this muxer requires presentation order, without B frames')
    q = cfg['quality']
    keys(q, 'maxError riskRatios', 'quality')
    ratios = q['riskRatios']
    check(type(q['maxError']) in (int,float) and 0 < q['maxError'] <= 255 and
          isinstance(ratios,list) and len(ratios)==3 and all(type(x) in (int,float) for x in ratios)
          and 0 < ratios[0] < ratios[1] < ratios[2] <= 1, 'quality thresholds')


SETTINGS = read_object(CONFIG / 'lock.json')
PROFILES = read_object(CONFIG / 'playback.json')
validate(SETTINGS, PROFILES)
TEMPLATE = SETTINGS['template']
ENCODING = SETTINGS['encoding']
QUALITY = SETTINGS['quality']
STILL_SIZE = size(SETTINGS['stillSize'])
COORD_SIZE = size(SETTINGS['coordinateSize'])
LOCK_SIZES = {key:size(key) for key in SETTINGS['videoSizes']}
DEFAULT_KEY = SETTINGS['defaults']['lockSize']
DEFAULT_LOCK_SIZE = LOCK_SIZES[DEFAULT_KEY]
DEFAULT_PLAYBACK = SETTINGS['defaults']['playback']
COMPAT_START = PROFILES[DEFAULT_PLAYBACK]['start']
LOCK_MARKER = SETTINGS['timeline']['markerFrame']
LOCK_FRAMES = SETTINGS['timeline']['frameCount']
SOURCE_FPS = SETTINGS['timeline']['sourceFps']
TIME_SCALE = TEMPLATE['timeScale']
MARKER_TICKS = TEMPLATE['markerTicks']
DURATION = TEMPLATE['durationTicks']
INFO_BYTES = TEMPLATE['infoBytes']
INFO_SAMPLES = TEMPLATE['infoSamples']


def output_size(profile):
    ext = PROFILES[PROFILES[profile].get('timelineFrom',profile)].get('extension')
    return (ext['frameCount'], ext['durationTicks']) if ext else (LOCK_FRAMES, DURATION)


def boundaries(frames=LOCK_FRAMES, duration=DURATION):
    """Start ticks of each sample and the exclusive end, anchored at the still."""
    tail = frames - LOCK_MARKER
    return ([round(i*MARKER_TICKS/LOCK_MARKER) for i in range(LOCK_MARKER)] +
            [MARKER_TICKS+round(i*(duration-MARKER_TICKS)/tail) for i in range(tail+1)])


def timing(start, profile=DEFAULT_PLAYBACK):
    frames, duration = output_size(profile)
    ticks = boundaries(frames, duration)
    return dict(frameCount=frames, sourceFps=SOURCE_FPS, timeScale=TIME_SCALE,
                durationSeconds=duration/TIME_SCALE, markerSeconds=MARKER_TICKS/TIME_SCALE,
                headFrames=start, tailFrames=frames-LOCK_MARKER-1,
                actionSeconds=(ticks[LOCK_MARKER+1]-ticks[start])/TIME_SCALE,
                firstToMarkerSeconds=(MARKER_TICKS-ticks[start])/TIME_SCALE,
                wakeSeconds=None)
