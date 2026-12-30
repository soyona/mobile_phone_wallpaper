"""Windows J timeline encoder. Cached profile contains no source image or sound."""
import datetime
import io
import hashlib
import struct
import subprocess
import tempfile
import uuid
import zipfile
from pathlib import Path

from livp import box, children, get, inspect, kind, number, package, read, require, table, tracks, words
from render import cover, extract_template, replace, LIB, ROOT
import imageio_ffmpeg
import pillow_heif
from PIL import Image, ImageChops, ImageStat

FF = [imageio_ffmpeg.get_ffmpeg_exe(), '-nostdin', '-loglevel', 'error', '-xerror']


def payload(t, mov):
    # Only called on single-chunk encoded video or the camera's metadata tracks.
    st = table(t)
    sz = get(st,b'stsz')
    size, count = struct.unpack_from('>II',sz,12)
    mapping = {first:n for first,n,_ in struct.iter_unpack('>III',get(st,b'stsc')[16:])}
    out = bytearray()
    used = n = 0
    for i,(pos,) in enumerate(struct.iter_unpack('>I',get(st,b'stco')[16:]),1):
        n = mapping.get(i,n)
        length = n*size if size else sum(number(sz,20+4*j) for j in range(used,used+n))
        out.extend(mov[pos:pos+length])
        used += n
    require(used==count,'Chunk sample count mismatch')
    return bytes(out)


def rebuild(t,offset,encoded=None,size=(1440,1920)):
    st = table(t)
    if encoded is not None:
        # New HEVC is in presentation order, so discard the camera's B-frame offsets.
        st = box(b'stbl',get(encoded,b'stsd')+get(st,b'stts')+
                 get(encoded,b'stss')+get(encoded,b'stsz')+
                 get(encoded,b'stsc')+get(encoded,b'stco'))
    n = number(get(st,b'stsz'),16)
    st = replace(st,{b'stsc':box(b'stsc',words(0,1,1,n,1)),
                     b'stco':box(b'stco',words(0,1,offset))})
    md = get(t,b'mdia')
    hd = get(md,b'mdhd')
    mi = replace(get(md,b'minf'),{b'stbl':st})
    md = replace(md,{b'minf':mi,b'mdhd':hd[:12]+words(0,0)+hd[20:]})
    tk = get(t,b'tkhd')
    # Expose the full frame, without the camera's stabilization crop.
    w,h = size
    if encoded is not None:
        require(len(tk)==92 and get(encoded,b'stsd')[48:52]==struct.pack('>HH',h,w),
                'Unexpected HEVC dimensions')
        tk = tk[:72]+words(w<<16,0,1<<30,h<<16,w<<16)
    aperture = box(b'tapt',b''.join(box(k,words(0,h<<16,w<<16))
                                  for k in (b'clef',b'prof',b'enof')))
    return replace(t,{b'mdia':md,b'tkhd':tk[:12]+words(0,0)+tk[20:],
                      b'meta':b'',b'tapt':aperture})


def flags(meta,uid):
    # Retain playback-related entries only. No make, model, system or date.
    keys = list(children(get(meta,b'keys')[16:]))[:5]
    values = list(children(get(meta,b'ilst')[8:]))[:5]
    require(keys[2].endswith(b'content.identifier'),'Unexpected key order')
    values[2] = box(words(3),box(b'data',words(1,0)+uid))
    return box(b'meta',get(meta,b'hdlr')+box(b'keys',words(0,5)+b''.join(keys))+
               box(b'ilst',b''.join(values)))


def profile(camera):
    extract_template(camera)
    native = read(camera.read_bytes())[1][1]
    orig = tracks(native)
    moov = list(children(native))[-1]
    prefix = next(children(native))
    orientation = payload(orig[2],native)
    info = payload(orig[3],native)
    start = len(prefix)+8
    # Only timing is used from track 1. Discard its original sample descriptions,
    # sizes, offsets, timestamps and all camera-specific track metadata.
    video = rebuild(orig[0],0)
    md = get(video,b'mdia')
    mi = get(md,b'minf')
    st = box(b'stbl',get(table(video),b'stts'))
    video = replace(video,{b'mdia':replace(md,{b'minf':replace(mi,{b'stbl':st})})})
    others = b''.join(rebuild(t,p) for t,p in zip(orig[1:],(0,start,start+len(orientation),0)))
    mv = get(moov,b'mvhd')
    return (prefix+box(b'mdat',orientation+info)+box(b'moov',mv[:12]+words(0,0)+mv[20:]+
            video+others+flags(get(moov,b'meta'),b'0'*36)))


def load_profile():
    path = LIB/'timeline.bin'
    data = path.read_bytes() if path.exists() else profile(ROOT/'inbox/success.livp')
    require(hashlib.sha256(data).hexdigest()=='0631c4ed6f85987ecfd951cf746f2ab42c3ffb211361fd3250dec2ed42e7d86a',
            'Invalid local timeline profile')
    if not path.exists():
        with path.open('xb') as f:
            f.write(data)
    return data


def dense_timing(t,info=False):
    """Experimental 159-frame timing. Keep the original marker and movie duration."""
    from itertools import groupby
    times=[round(i*852/85) for i in range(85)]+[852+round(i*734/74) for i in range(75)]
    runs=[words(len(list(g)),d) for d,g in groupby(b-a for a,b in zip(times,times[1:]))]
    changes={b'stts':box(b'stts',words(0,len(runs))+b''.join(runs))}
    if info:
        changes[b'stsz']=box(b'stsz',words(0,144,159))
    md=get(t,b'mdia')
    mi=get(md,b'minf')
    mi=replace(mi,{b'stbl':replace(table(t),changes)})
    return replace(t,{b'mdia':replace(md,{b'minf':mi})})


GRID = 'setpts=PTS-STARTPTS,fps=60'


def grid_count(source):
    # Count on the same normalized time grid used for sampling, including VFR sources.
    progress=subprocess.check_output(FF+['-protocol_whitelist','file,pipe','-i',str(source.resolve()),
        '-map','0:v:0','-vf',GRID,'-an','-progress','pipe:1','-f','null','-'],text=True)
    return int(dict(line.split('=',1) for line in progress.splitlines() if '=' in line)['frame'])


LOCK_MARKER = 85
LOCK_FRAMES = 159
COMPAT_START = 77


def action_indices(count, action=None, start_frame=COMPAT_START):
    require(type(start_frame) is int and 0 <= start_frame < LOCK_MARKER, 'Invalid lock window')
    length=LOCK_MARKER-start_frame+1
    require(count>=length,f'Provide at least {length} frames at 60 fps')
    action = {} if action is None else action
    require(isinstance(action,dict) and not set(action)-{'start','end','frames'},
            f'Action accepts start/end seconds or {length} frame numbers')
    if 'frames' in action:
        indices=action['frames']
        require(len(action)==1 and isinstance(indices,list) and len(indices)==length and
                all(type(i) is int and 0<=i<count for i in indices) and
                sorted(set(indices))==indices,f'Expected {length} increasing in-range 60 fps indices')
    else:
        start,end=action.get('start',0),action.get('end',(count-1)/60)
        require(all(type(t) in (int,float) and 0<=t<count/60 for t in (start,end)),
                'Action times must reference frames inside the video')
        first,last=round(start*60),round(end*60)
        require(first+length-1<=last<count,f'Action needs {length} frames including the endpoint')
        indices=[first+round(i*(last-first)/(length-1)) for i in range(length)]
    return indices


def action_filter(source, action=None, start_frame=COMPAT_START):
    indices=action_indices(grid_count(source),action,start_frame)
    print(f'Source frames on the 60 fps grid for output {start_frame}..{LOCK_MARKER}:',indices)
    select='+'.join(f'eq(n\\,{i})' for i in indices)
    return (f'{GRID},select={select},setpts=N,'
            f'tpad=start_mode=clone:start={start_frame}:stop_mode=clone:stop={LOCK_FRAMES-LOCK_MARKER-1},'
            'settb=1/60,setpts=N')


def stabilize_live_photo_info(info, frame):
    """Freeze the empirically tested byte range to prevent zoom on wake."""
    count, size = 159, 144
    start, stop = 76, 112
    require(len(info)==count*size,'Unexpected Live Photo metadata layout')
    require(type(frame) is int and 0 <= frame < count,'Invalid Live Photo marker frame')
    reference = info[frame*size+start:frame*size+stop]
    stable = bytearray(info)
    for offset in range(0,len(info),size):
        stable[offset+start:offset+stop] = reference
    return bytes(stable)


def prepare_timeline(native, compact, dense):
    orig = tracks(native)
    info=payload(orig[3],native)
    if dense:
        require(len(info)==71*144,'Unexpected profile size')
        info=b''.join(info[i*144:(i+1)*144] for i in (round(k*70/158) for k in range(159)))
        orig[0]=dense_timing(orig[0])
        orig[3]=dense_timing(orig[3],True)
    marker = number(get(orig[4],b'edts elst'),16)
    runs = struct.iter_unpack('>II',get(table(orig[0]),b'stts')[16:])
    ticks = [d for n,d in runs for _ in range(n)]
    frame = next(i for i in range(len(ticks)) if sum(ticks[:i+1])>marker)
    if compact and dense:
        info = stabilize_live_photo_info(info,frame)
    return orig,info,marker,ticks,frame


def build(source,fullscreen=False,compact=False,wide1080=False,dense=False,retime=False,action=None,
          start_frame=COMPAT_START):
    require(action is None or retime,'Cannot resample a prearranged timeline')
    require(not retime or (compact and dense),'Key action requires the compact dense timeline')
    require(sum((fullscreen,compact,wide1080))<=1,'Choose only one display size')
    w,h = ((1284,2778) if fullscreen else (856,1852) if compact else
           (1080,2336) if wide1080 else (1440,1920))
    require(source.is_file() and source.suffix.lower() in ('.mp4','.mov'),'Expected local MP4/MOV')
    native = load_profile()
    orig,info,marker,ticks,frame = prepare_timeline(native,compact,dense)
    if retime:
        require(frame==LOCK_MARKER and len(ticks)==LOCK_FRAMES,'Unexpected dense timeline')
    moov = list(children(native))[-1]
    uid = str(uuid.uuid4()).upper().encode()
    with tempfile.TemporaryDirectory() as folder:
        clip = Path(folder)/'encoded.mov'
        timing=action_filter(source,action,start_frame) if retime else f'setpts=PTS-STARTPTS,fps={60 if dense else 35}'
        vf = (f'{timing},scale={w}:{h}:force_original_aspect_ratio=increase,'
              f'crop={w}:{h},setsar=1,transpose=cclock')
        if not dense:
            vf+=',tpad=stop_mode=clone:stop=1'
        subprocess.run(FF+['-protocol_whitelist','file,pipe','-i',str(source.resolve()),'-map','0:v:0',
                           '-vf',vf,*(['-r','60'] if retime else []),
                           '-frames:v',str(len(ticks)),'-an','-map_metadata','-1',
                           '-c:v','libx265','-preset','fast','-crf','16','-pix_fmt','yuv420p',
                           '-x265-params','bframes=0:keyint=30:pools=4:log-level=error',
                           '-tag:v','hvc1',str(clip)],check=True)
        encoded = clip.read_bytes()
        vt = tracks(encoded)[0]
        require(number(get(table(vt),b'stsz'),16)==len(ticks),'Insufficient input frames')
        raw_video = payload(vt,encoded)
        silence = bytes(2*number(get(table(orig[1]),b'stsz'),16))
        transform = (box(words(1),b'\xff')+box(words(2),struct.pack('>9d',1,0,0,0,1,0,0,0,1))
                     +box(words(3),struct.pack('>2f',h,w)))
        data = [raw_video,silence,payload(orig[2],native),info,transform]
        prefix = next(children(native))
        offset = len(prefix)+8
        new_tracks = []
        for i,t in enumerate(orig):
            new_tracks.append(rebuild(t,offset,table(vt) if i==0 else None,(w,h)))
            offset += len(data[i])
        mv = get(moov,b'mvhd')
        movie = (prefix+box(b'mdat',b''.join(data))+box(b'moov',mv[:12]+words(0,0)+mv[20:]+
                 b''.join(new_tracks)+flags(get(moov,b'meta'),uid)))
        target = Path(folder)/'output.mov'
        target.write_bytes(movie)
        subprocess.run(FF+['-i',str(target),'-map','0:v','-map','0:a','-fps_mode','passthrough',
                           '-enc_time_base:v','1:600','-f','null','-'],check=True)
        def still(path):
            return subprocess.check_output(FF+['-i',str(path),'-vf',f'select=eq(n\\,{frame})',
                                            '-frames:v','1','-f','image2pipe','-c:v','png','-'])
        photo = cover(still(clip),uid,rotate=True)
        pillow_heif.register_heif_opener()
        im = Image.open(io.BytesIO(photo))
        shown = Image.open(io.BytesIO(still(target))).convert('RGB')
        error = ImageStat.Stat(ImageChops.difference(im,shown)).mean
        require(im.size==shown.size==(w,h) and max(error)<3,'Frame mismatch')
        print('Marker, frame, error:',marker,frame,error)
    name = 'LIVE_'+uid[:8].decode()+'.HEIC'
    stamp = datetime.datetime.now().timetuple()[:6]
    raw = package([(zipfile.ZipInfo(name+ext,stamp),d) for ext,d in
                   [('.heic',photo),('.mov',movie)]])
    require(all(payload(t,movie)==d for t,d in zip(tracks(movie),data)),'Payload mismatch')
    return raw
