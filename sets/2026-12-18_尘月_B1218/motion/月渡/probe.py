"""Local frame and timing probes for B1218. Does not modify the shared encoder."""
from pathlib import Path
import sys, subprocess as sp, itertools,struct,io,zipfile,csv
M=Path(__file__).resolve().parent
root=M.parents[3]
sys.path.insert(0,str(root/'script/livp'))
import timeline as tl
from timeline import get,table,replace,box,words,number,tracks,FF
from size_probe import larger_still
from PIL import Image,ImageDraw,ImageFont,ImageChops,ImageStat
import numpy as np
D=root/'.tmp/B1218/月渡/时间轴实验'
D.mkdir(parents=True,exist_ok=True)
original=tl.prepare_timeline
def remap(t,ticks):
    runs=[words(len(list(g)),d) for d,g in itertools.groupby(ticks)]
    st=replace(table(t),{b'stts':box(b'stts',words(0,len(runs))+b''.join(runs))})
    md=get(t,b'mdia')
    mi=replace(get(md,b'minf'),{b'stbl':st})
    return replace(t,{b'mdia':replace(md,{b'minf':mi})})
def timing(native,compact,dense):
    ts,info,mark,ticks,idx=original(native,compact,dense)
    if mode in ('A1','A3'):
        # Keep the marker, total time and sample count fixed.
        n,span=(8,240) if mode=='A1' else (24,80)
        pts=[round(i*(852-span)/(85-n)) for i in range(85-n)]+[852-span+round(i*span/n) for i in range(n+1)]
        ticks=[b-a for a,b in zip(pts,pts[1:])]+ticks[85:]
        for k in (0,3): ts[k]=remap(ts[k],ticks)
    if mode=='A2':
        idx=97
        mark=sum(ticks[:idx])
        t=ts[4]; ed=get(t,b'edts'); el=get(ed,b'elst'); tk=get(t,b'tkhd')
        ts[4]=replace(t,{b'edts':replace(ed,{b'elst':el[:16]+words(mark)+el[20:]}),b'tkhd':tk[:28]+words(mark+1)+tk[32:]})
    assert sum(ticks)==1586 and min(ticks)>0 and sum(ticks[:idx])==mark
    return ts,info,mark,ticks,idx
tl.prepare_timeline=timing
big=ImageFont.truetype('C:/Windows/Fonts/consolab.ttf',154)
small=ImageFont.truetype('C:/Windows/Fonts/consolab.ttf',44)
def make(mode):
    _,_,mark,ticks,idx=timing(tl.load_profile(),True,True)
    pts=np.r_[0,np.cumsum(ticks[:-1])]
    with (D/(mode+'.csv')).open('w',newline='') as f:
        csv.writer(f).writerows([['frame','pts600','duration600','marker']]+[[i,p,ticks[i],int(i==idx)] for i,p in enumerate(pts)])
    src=D/(mode+'.mp4')
    # Same picture indices in every test. Only labels identify the clock.
    dec=sp.Popen(FF+['-i',str(M/'master.mp4'),'-vf','scale=856:1852','-pix_fmt','gray','-f','rawvideo','-'],stdout=sp.PIPE)
    enc=sp.Popen(FF+['-y','-f','rawvideo','-s','856x1852','-pix_fmt','gray','-r','60','-i','-','-c:v','libx264','-preset','veryfast','-crf','8','-pix_fmt','yuv420p',str(src)],stdin=sp.PIPE)
    j=-1
    for i,p in enumerate(pts):
        target=round(349*np.clip((i-57)/28,0,1))
        while j<target:
            raw=dec.stdout.read(856*1852); j+=1
        im=Image.frombytes('L',(856,1852),raw)
        draw=ImageDraw.Draw(im)
        draw.text((428,1315),f'{mode}  {round(p/0.6):04d} ms',font=small,fill=225,anchor='mm',stroke_width=3,stroke_fill=0)
        draw.text((428,1444),f'{i:03d}',font=big,fill=255,anchor='mm',stroke_width=4,stroke_fill=0)
        draw.line((78,1558,778,1558),fill=120,width=3)
        x=78+round(700*np.clip((i-55)/45,0,1))
        draw.ellipse((x-11,1547,x+11,1569),fill=255)
        if i==idx: still=im.resize((2140,4630)).convert('RGB')
        enc.stdin.write(im.tobytes())
    dec.stdout.read();enc.stdin.close()
    assert dec.wait()==enc.wait()==0
    compact=tl.build(src,compact=True,dense=True)
    if mode=='A2':
        (pi,photo),(vi,movie)=tl.read(compact)
        uid=Image.open(io.BytesIO(photo)).getexif().get_ifd(34665)[37500][32:-1]
        assert len(uid)==36 and movie.count(uid)==1 and mark==971
        buf=io.BytesIO()
        still.transpose(Image.Transpose.ROTATE_90).save(buf,format='PNG')
        data=tl.package([(pi,tl.cover(buf.getvalue(),uid,rotate=True)),(vi,movie)])
    else:
        data=larger_still(compact,still)
    (_,a),(_,v)=tl.inspect(data)
    ts=tracks(v)
    assert number(get(ts[4],b'edts elst'),16)==mark
    for k in (0,3):
        assert [d for count,d in struct.iter_unpack('>II',get(table(ts[k]),b'stts')[16:]) for _ in range(count)]==ticks
    mov=D/(mode+'.mov');mov.write_bytes(v)
    cmd=FF+['-i',str(mov),'-map','0:v','-fps_mode','passthrough','-enc_time_base:v','1:600']
    raw=sp.check_output(cmd+['-vf','scale=214:463','-pix_fmt','gray','-f','rawvideo','-'])
    frames=np.frombuffer(raw,np.uint8).reshape(159,463,214)
    assert np.all(np.max(np.abs(np.diff(frames[:,335:380].astype(int),axis=0)),axis=(1,2))>50)
    ref=Image.open(io.BytesIO(a))
    assert v.count(ref.getexif().get_ifd(34665)[37500][32:-1])==1
    assert ref.size==(2140,4630)
    err=ImageStat.Stat(ImageChops.difference(ref.convert('L').resize((214,463)),Image.fromarray(frames[idx]))).mean[0]
    assert err<3
    Image.fromarray(np.hstack(frames[[61,70,77,81,85,97]])).save(D/(mode+'.png'))
    with (D/(mode+'.livp')).open('xb') as out: out.write(data)
    print(mode,idx,mark,err,flush=True)
for mode in sys.argv[1:]: make(mode)

