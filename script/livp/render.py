"""Generate experimental HEVC Live Photos from a known local metadata template."""
import subprocess
import sys
import uuid
import datetime
import hashlib
import json
import base64
from livp import (Path, struct, io, zipfile, require, number, words, box, children,
                  kind, get, tracks, table, codec, read, package)

ROOT = Path(__file__).resolve().parents[2]
LIB = ROOT/'.runtime/livp'
sys.path[:0] = [str(LIB/p) for p in ('','ffmpeg')]
W,H,N,STEP = 1284,2778,120,10
DURATION=N*STEP

def replace(parent, changes):
    return box(kind(parent), b''.join(changes.get(kind(c),c) for c in children(parent[8:])))

def minimal_exif(uid):
    note = (b'Apple iOS\0\0\1MM' + struct.pack('>HHHIII', 1, 17, 2, 37, 32, 0)
            + uid + b'\0')
    # Orientation 6, ExifIFD at 38, Apple MakerNote at 56 (TIFF-relative).
    return (b'Exif\0\0MM\0*' + words(8) + struct.pack('>HHHIHH', 2, 274, 3, 1, 6, 0)
            + struct.pack('>HHIII', 0x8769, 4, 1, 38, 0)
            + struct.pack('>HHHIII', 1, 0x927c, 7, len(note), 56, 0) + note)


def cover(png, uid, rotate=False):
    from PIL import Image
    import pillow_heif
    # TIFF IFD0 -> Exif IFD -> Apple MakerNote. Tag 17 uses a MakerNote-relative offset.
    note = (b'Apple iOS\0\0\1MM' + struct.pack('>HHHIII',1,17,2,37,32,0)
            + uid + b'\0')
    exif = (b'Exif\0\0MM\0*'+words(8)+struct.pack('>HHHIII',1,0x8769,4,1,26,0)
            +struct.pack('>HHHIII',1,0x927c,7,len(note),44,0)+note)
    if rotate:
        exif=minimal_exif(uid)
    buf=io.BytesIO()
    # The extracted frame is already in the encoded (landscape) orientation.
    pixels=Image.open(io.BytesIO(png)).convert('RGB')
    pixels.info.clear()
    pillow_heif.from_pillow(pixels).save(buf,quality=94,exif=exif)
    data=buf.getvalue()
    require(uid in data,"HEIC ID missing")
    return data

def live_samples(st,mov):
    # The native template uses 144-byte, fixed-size, timed metadata samples.
    sz=get(st,b'stsz')
    require(number(sz,12)==144 and number(sz,16)==71,"Expected the verified 71-frame template")
    mapping=dict((c,n) for c,n,_ in struct.iter_unpack('>III',get(st,b'stsc')[16:]))
    samples=[]
    for i,(offset,) in enumerate(struct.iter_unpack('>I',get(st,b'stco')[16:]),1):
        if i in mapping:
            count=mapping[i]
        for j in range(count):
            pos=offset+j*144
            sample=mov[pos:pos+144]
            require(len(sample)==144 and number(sample,0)==144,"Invalid live metadata")
            samples.append(sample)
    require(len(samples)==71,"Bad template chunk mapping")
    return b''.join(samples[i*71//N] for i in range(N))

def metadata_track(t,offset,n,step):
    # Keep the sample description and video reference, retime samples and rewrite offsets.
    tk=get(t,b'tkhd')
    md=get(t,b'mdia')
    hd=get(md,b'mdhd')
    mi=get(md,b'minf')
    duration=n*step
    tk=tk[:12]+words(0,0)+tk[20:28]+words(duration)+tk[32:]
    hd=hd[:12]+words(0,0,600,duration)+hd[28:]
    st=box(b'stbl',get(table(t),b'stsd')+
           box(b'stts',words(0,1,n,step))+box(b'stsc',words(0,1,1,n,1))+
           box(b'stsz',words(0,144 if n==N else 105,n))+
           box(b'stco',words(0,1,offset)))
    md=replace(md,{b'mdhd':hd,b'minf':replace(mi,{b'stbl':st})})
    return replace(t,{b'tkhd':tk,b'edts':b'',b'mdia':md})

def extract_template(path):
    raw=path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() ==
            'aa39ceb6d47d4b5bfc21fc9169cd3245f2afd23d6fb0f8b80585e1cbdad8b30f',
            "This experimental converter requires the verified success.livp")
    template=read(raw)[1][1]
    source=tracks(template)
    info,still=source[-2:]
    require(b'live-photo-info' in table(info) and b'still-image-time' in table(still),
            "Missing template metadata")
    samples=live_samples(table(info),template)
    return info,still,samples

def wallpaper_template(frame_count=N):
    # Metadata only from pudding0503/live-photo-batch, see LICENSE.live-photo-batch.
    data=json.loads(Path(__file__).with_name('wallpaper.json').read_text())
    info,sample,still,mark=(base64.b64decode(data[k],validate=True)
                            for k in ('info','sample','still','mark'))
    require(len(sample)==144 and len(mark)==89,"Unexpected metadata profile")
    return info,still,sample*frame_count,mark

def wallpaper_track(t,offset,live,frame_count=N):
    # Retain the template's still edit list and native metadata timescale.
    md=get(t,b'mdia')
    mi=get(md,b'minf')
    changes={b'stco':box(b'stco',words(0,1,offset))}
    edits=get(t,b'edts')
    tk=get(t,b'tkhd')
    if live:
        duration=frame_count*STEP
        hd=get(md,b'mdhd')
        scale=number(hd,20)
        require(scale%60==0,"Non-integral frame duration")
        tick=scale//60
        changes.update({b'stts':box(b'stts',words(0,1,frame_count,tick)),
                        b'stsc':box(b'stsc',words(0,1,1,frame_count,1)),
                        b'stsz':box(b'stsz',words(0,144,frame_count))})
        md=replace(md,{b'mdhd':hd[:24]+words(frame_count*tick)+hd[28:]})
        tk=tk[:28]+words(duration)+tk[32:]
        edits=box(b'edts',box(b'elst',words(0,1,duration,0,65536)))
    mi=replace(mi,{b'stbl':replace(table(t),changes)})
    ref=box(b'tref',box(b'cdsc',words(1)))
    return box(b'trak',tk+edits+ref+replace(md,{b'minf':mi}))

def assemble(video,template,uid,rotate=False,*,frame_count=N):
    require(template is None or frame_count==N,"Native template requires its original frame count")
    if template is None:
        info,still,samples,mark=wallpaper_template(frame_count)
    else:
        info,still,samples=template
        mark=(box(words(1),b'\xff')+box(words(2),struct.pack('>9d',1,0,0,0,1,0,0,0,1))
              +box(words(3),struct.pack('>2f',W,H)))
    boxes=list(children(video))
    require(kind(boxes[-1])==b'moov',"Expected non-faststart MOV")
    moov=boxes.pop()
    mv=get(moov,b'mvhd')
    require((number(mv,20),number(mv,24))==(600,frame_count*STEP),"Unexpected source duration")
    mv=mv[:-4]+words(4 if template is None else 6)
    v=tracks(video)[0]
    require(codec(v)==b'hvc1' and number(get(table(v),b'stsz'),16)==frame_count,"Unexpected video")
    if rotate:
        tk=get(v,b'tkhd')
        require(len(tk)==92 and tk[-8:]==words(H<<16,W<<16),"Unexpected landscape geometry")
        # QuickTime 16.16 affine matrix, clockwise display with positive x translation.
        matrix=words(0,65536,0,0xffff0000,0,0,W<<16,0,1<<30)
        v=replace(v,{b'tkhd':tk[:48]+matrix+tk[-8:]})
    offset=sum(map(len,boxes))+8
    boxes.append(box(b'mdat',samples+mark))
    # Only write the new pairing ID. Never propagate camera owner, location or source dates.
    handler=box(b'hdlr',words(0,0)+b'mdta'+words(0,0,0)+b'\0')
    keys=box(b'keys',words(0,1)+box(b'mdta',b'com.apple.quicktime.content.identifier'))
    values=box(b'ilst',box(words(1),box(b'data',words(1,0)+uid)))
    if template is None:
        timed=wallpaper_track(info,offset,True,frame_count)+wallpaper_track(still,offset+len(samples),False)
    else:
        timed=metadata_track(info,offset,N,STEP)+metadata_track(still,offset+len(samples),1,1)
    boxes.append(box(b'moov',mv+v+timed+box(b'meta',handler+keys+values)))
    return b''.join(boxes)

def render(source,template=None,rotate=False):
    import imageio_ffmpeg
    import tempfile
    ff=[imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-nostdin']
    uid=str(uuid.uuid4()).upper().encode()
    require(not (rotate and template),"Rotation test requires the public wallpaper template")
    ref=extract_template(template) if template else None
    with tempfile.TemporaryDirectory() as folder:
        path=str(Path(folder)/'clip.mov')
        require(source.is_file(),"Missing input video")
        inputs=['-protocol_whitelist','file,pipe','-i',str(source.resolve())]
        vf=f'setpts=PTS-STARTPTS,fps=60,scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1'
        if rotate:
            vf+=',transpose=cclock'
        subprocess.run(ff+inputs+['-map','0:v:0','-map_metadata','-1','-an','-vf',vf,
            '-frames:v',str(N),'-c:v','libx265','-preset','fast','-crf','17',
            '-x265-params','log-level=error:bframes=0:pools=4','-tag:v','hvc1',
            '-pix_fmt','yuv420p','-video_track_timescale','600','-movie_timescale','600',path],check=True)
        video=assemble(Path(path).read_bytes(),ref,uid,rotate)
        png=subprocess.check_output(ff+['-i',path,'-frames:v','1','-f','image2pipe','-c:v','png','-'])
        photo=cover(png,uid,rotate)
        check=Path(folder)/'output.mov'
        check.write_bytes(video)
        subprocess.run(ff+['-xerror','-i',str(check),'-map','0:v:0','-f','null','-'],check=True)
    name='LIVE_'+uid[:8].decode()+'.HEIC'
    return package([(zipfile.ZipInfo(name+ext,datetime.datetime.now().timetuple()[:6]),data)
                    for ext,data in [('.heic',photo),('.mov',video)]])
