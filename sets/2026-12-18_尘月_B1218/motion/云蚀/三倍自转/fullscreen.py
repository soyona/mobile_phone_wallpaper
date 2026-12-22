"""B1218 full-screen promotional Live Photo, independent of the paid lock file."""
from pathlib import Path
import sys,datetime,uuid,io,zipfile,tempfile,subprocess as sp
from PIL import Image,ImageChops,ImageStat
M=Path(__file__).resolve().parent
root=M.parents[4]
sys.path.insert(0,str(root/'script/livp'))
from render import assemble,cover,package,W,H
from livp import inspect
from timeline import FF,grid_count
import pillow_heif
pillow_heif.register_heif_opener()
d=root/'.tmp/B1218/云蚀/全屏宣传'
d.mkdir(parents=True,exist_ok=True)
target=d/'07-云蚀-全屏.livp'
source=M/'master.mp4'
assert grid_count(source)==360 and (W,H)==(1284,2778)
photo=Image.open(M/'still.png').convert('RGB')
assert photo.width*H==photo.height*W
photo=photo.resize((W,H),Image.Resampling.LANCZOS)
buf=io.BytesIO()
photo.save(buf,format='PNG')
uid=str(uuid.uuid4()).upper().encode()
selected='+'.join('eq(n\\,%d)'%round(359*i/89) for i in range(90))
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/'display.mov'
    enc=FF+['-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','60','-i','-','-an','-map_metadata','-1','-c:v','libx265','-preset','fast','-crf','15','-pix_fmt','yuv420p','-x265-params','log-level=error:bframes=0:pools=4','-tag:v','hvc1','-video_track_timescale','600','-movie_timescale','600',str(path)]
    dec=FF+['-i',str(source),'-vf',f'select={selected},scale={W}:{H}:flags=lanczos','-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-']
    rest=photo.tobytes()
    with sp.Popen(dec,stdout=sp.PIPE) as reader,sp.Popen(enc,stdin=sp.PIPE) as writer:
        for i in range(120):
            data=reader.stdout.read(len(rest)) if 26<=i<116 else rest
            assert len(data)==len(rest)
            writer.stdin.write(data)
        writer.stdin.close()
        assert not reader.stdout.read() and reader.wait()==writer.wait()==0
    mov=assemble(path.read_bytes(),None,uid)
    name='LIVE_'+uid[:8].decode()+'.HEIC'
    stamp=datetime.datetime.now().timetuple()[:6]
    raw=package([(zipfile.ZipInfo(name+ext,stamp),a) for ext,a in [('.heic',cover(buf.getvalue(),uid)),('.mov',mov)]])
    (_,a),(_,v)=inspect(raw)
    im=Image.open(io.BytesIO(a))
    assert im.size==(W,H) and im.getexif().get_ifd(34665)[37500][32:-1]==uid and v.count(uid)==1
    path.write_bytes(v)
    changes=[]
    with sp.Popen(FF+['-i',str(path),'-vf','scale=428:926','-fps_mode','passthrough','-pix_fmt','gray','-f','rawvideo','-'],stdout=sp.PIPE) as p:
        for i in range(120):
            frame=Image.frombytes('L',(428,926),p.stdout.read(428*926))
            if i in (25,26,70,119):frame.save(d/f'{i}.png')
            if i: changes.append(ImageChops.difference(frame,prev).getextrema()[1])
            prev=frame
        assert not p.stdout.read() and p.wait()==0
    still=Image.open(io.BytesIO(sp.check_output(FF+['-i',str(path),'-vf',r'select=eq(n\,25)','-frames:v','1','-f','image2pipe','-c:v','png','-'])))
    assert still.size==im.size and max(changes[26:115])>5
    err=ImageStat.Stat(ImageChops.difference(still.convert('RGB'),im.convert('RGB'))).mean
    print(im.size,err,len(raw))
    assert max(err)<3
    with target.open('xb') as f:f.write(raw)

