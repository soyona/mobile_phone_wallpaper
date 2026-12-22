from pathlib import Path
import json,sys,zipfile,subprocess as sp
import numpy as np
from PIL import Image
import imageio_ffmpeg
M=Path(__file__).resolve().parent
S=M.parents[1]/'wallpapers/02'
D=M.parents[3]/'.tmp/B1218/月渡'
D.mkdir(exist_ok=True,parents=True)
ff=imageio_ffmpeg.get_ffmpeg_exe()
old=D/'old.mov'
with zipfile.ZipFile(S/'月隐_iPhone_Live.livp') as z:
    old.write_bytes(z.read(next(n for n in z.namelist() if n.endswith('.mov'))))
def run(*args):
    sp.run([ff,'-loglevel','error','-y',*map(str,args)],check=True)
run('-i',old,'-vf',r'select=eq(n\,77),scale=856:1852,crop=220:220:390:730','-frames:v',1,D/'moon.png')
tex=np.array(Image.open(D/'moon.png').convert('L'),float)[33:195,31:193]
# Grain is bound to the lunar surface, never regenerated per frame.
grain=np.random.default_rng(121802).standard_normal(tex.shape)
# Local grain contrast and the terminator share a fixed lunar coordinate system.
# Band-limit the texture to reduce contrast changes at fractional pixel positions.
grain=.78*grain+.17*sum(np.roll(grain,step,axis) for axis in (0,1) for step in (-1,1))
tex=np.clip(177+.72*(tex-185)+grain*43,0,251)
base=Image.open(S/'iPhone_8K.png').convert('L')
def smooth(t):
    t=np.clip(t,0,1)
    return t*t*(3-2*t)
def pose(t):
    # End on the measured outer limb of the approved crescent.
    return 198+168*t+176*t*t,1218-605*t+166*t*t
# Sample the path by distance, with gentle acceleration at moonrise.
grid=np.linspace(0,1,2049)
px,py=pose(grid)
arc=np.r_[0,np.cumsum(np.hypot(np.diff(px),np.diff(py)))]
def travel(n):
    u=min(1,n/349)
    dist=u+.68*u*u*(1-u)+.32*u**5*(1-u)
    return np.interp(dist*arc[-1],arc,grid)
# Projected contours ordered from the horizon to the foreground
curves=[
[1088,1083,1110,1135,1101,1076,1084,1093,1110,1100,1090,1080,1070],
[1100,1118,1155,1173,1152,1120,1106,1086,1040,1002,973,970,995],
[1210,1200,1180,1160,1140,1137,1110,1081,1034,997,976,973,1001],
[1143,1152,1186,1220,1246,1264,1280,1300,1310,1322,1320,1308,1280],
[1305,1290,1282,1298,1320,1350,1388,1400,1380,1360,1340,1320,1315],
[1420,1440,1450,1470,1490,1510,1530,1550,1570,1580,1590,1610,1640]]
X=np.arange(0,856,4)+2
Y=np.arange(900,1852,4)[:,None]+2
ridges=[np.interp(X,np.linspace(0,856,len(c)),c) for c in curves]
# Trace the valley against the original 856 px reference.
rx=[0,42,68,92,113,139,162,183,213,231,250,281,306,340,365,393,430,465,500]
ry=[1092,1082,1087,1084,1092,1106,1114,1121,1130,1132,1127,1116,1104,1085,1086,1077,1084,1092,1094]
ridges[0]=np.interp(X,rx,ry)
ridges[1]=np.interp(X,[0,80,155,220,290,355,400,445,500,550,610,655,690,720,755,780,820,856],
[1110,1140,1179,1162,1141,1136,1136,1125,1100,1067,1022,999,989,975,965,968,979,995])
def lighting(mx,my,phase):
    az=(mx-428)*.00165
    alt=max(.01,(1130-my)*.00093)
    field=np.zeros((len(Y),len(X)))
    flux=(.5+.5*np.cos(phase))**.55*smooth((1220-my)/215)
    for i,r in enumerate(ridges):
        slope=np.gradient(r,4)+.17*np.sin(X/23+i)*np.exp(-((Y-r)/65)**2)
        # Project intervening ridges along the moon direction.
        vis=np.ones_like(field)
        for j,b in enumerate(ridges[:i]):
            depth=86*(i-j)
            horizon=np.interp(X+depth*np.tan(az),X,b)
            # Penumbra descends over the receiving slope as altitude increases.
            clearance=horizon+depth*np.tan(alt)/np.cos(az)-Y
            vis*=smooth(.5+clearance/(19+.065*depth))
        off=Y-r
        tilt=.75*np.tanh(off/62)
        dot=(slope*np.sin(az)*np.cos(alt)+np.sin(alt)-tilt*np.cos(az)*np.cos(alt))/np.sqrt(1+slope**2+tilt**2)
        lit=vis*np.maximum(dot,0)
        edge=np.exp(-(off/30)**2)
        valley_weight=np.exp(-((X-212)/140)**2-((Y-1130)/65)**2)
        ambient=.285+.21*np.exp(-i*.46)+.14*edge*np.exp(-i*.34)
        relief=[.79,1.03,1.05,.97,.88,.8][i]
        level=ambient+relief*flux*(.09+4.6*lit/(1+2.8*valley_weight)+edge*vis*.82)
        weight=smooth((off+24)/40) if i else 1
        field=field*(1-weight)+weight*level
    valley=np.exp(-((X-212)/160)**2-((Y-1130)/80)**2)
    field+=valley*(.025+.13*flux)*np.exp(-((X-mx)/245)**2)
    field-=valley*.88*np.maximum(field-.78,0)
    return field*(1-.15*smooth((Y-1270)/410))
def terrain(k):
    return np.asarray(base.resize((int(856*k),int(1852*k)),Image.Resampling.LANCZOS),dtype='f')[int(900*k):]
ground=terrain(1)
# Stable subpixel positions, independent scintillation and lunar extinction.
rng=np.random.default_rng(1218)
sx,sy=rng.uniform([8,10],[848,1080],(490,2)).T
keep=sy<np.minimum.reduce([np.interp(sx,X,r) for r in ridges])-28
# Broad clear areas and small fields, away from the clock.
density=.78+.14*np.sin(sx/92+sy/133)+.12*np.cos(sy/79-sx/214)
keep &= rng.random(len(sx)) < density
sx,sy=sx[keep],sy[keep]
rank=rng.random(len(sx))
mag=np.interp(rank,[0,.68,.97,1],[.01,.125,.6,1])
amp=np.select([rank<.68,rank<.97],[.035,.22],default=.32)
offset,rate=rng.uniform(0,6.28,(2,len(sx)))
def star_kernel(k):
    d=int(3*k)
    dy,dx=np.mgrid[-d:d+1,-d:d+1].reshape(2,-1,1)
    x=(sx*k).astype(int)+dx
    y=(sy*k).astype(int)+dy
    rr=((x+.5)/k-sx)**2+((y+.5)/k-sy)**2
    return y,x,np.exp(-rr/(2*(.52+.49*mag)**2))
kernels={k:star_kernel(k) for k in (1,2.5)}
def sky(a,k,n,mx,my,phase,lock):
    y,x,kernel=kernels[k]
    sec=min(n,349)/60
    wave=offset+sec*(2.0+rate*1.75)
    flicker=1+amp*smooth((349-n)/(12 if lock else 58))*(.74*np.sin(wave)+.26*np.sin(2.21*wave))
    quiet=1-.7*np.exp(-((sy-284)/165)**2-((sx-428)/340)**4)
    distance=np.hypot(sx-mx,sy-my)
    light=(1+np.cos(phase))*.5
    fade=smooth((distance-81)/42)*(1-.65*light*np.exp(-(distance/242)**2))
    power=(49+135*mag)*quiet*flicker*fade*(1-.19*light)
    np.maximum.at(a,(y,x),np.minimum(255,kernel*power+.5).astype('uint8'))

# Exact original crescent crop for the settling phase, sampled in moon coordinates.
crescent={k:base.resize((int(856*k),int(1852*k)),Image.Resampling.LANCZOS).crop(
    (int(448*k),int(686*k),int(636*k),int(872*k))) for k in (1,2.5)}
def frame(n,k=1,star_tick=None):
    t=travel(n)
    mx,my=pose(t)
    # Ease from full to half at wake frame 79, then settle on the original limb.
    progress=np.interp(t,grid,arc)/arc[-1]
    phase=2.46*smooth((progress-.224)/.734)
    a=np.zeros((int(1852*k),int(856*k)),np.uint8)
    src=ground if k==1 else terrain(k)
    gain=np.asarray(Image.fromarray(lighting(mx,my,phase).astype('f')).resize(src.shape[::-1],Image.Resampling.BILINEAR))
    a[int(900*k):]=np.minimum(255,src*gain+.5)
    # Occluded moon lights only a narrow, textured strip of the far ridge.
    if my>940:
        xx=(np.arange(a.shape[1])+.5)/k
        yy=(np.arange(int(1060*k),int(1150*k))[:,None]+.5)/k
        h=np.interp(xx,rx,ry)
        d=np.hypot(xx-mx,h-my)
        rim=np.exp(-((yy-h-1.1)/1.85)**2)*np.exp(-(d/99)**4)
        band=a[int(1060*k):int(1150*k)]
        band[:]=np.minimum(255,band+(26+.38*band)*rim+.5)
    sky(a,k,n if star_tick is None else star_tick,mx,my,phase,star_tick is not None)
    l=int((mx-90)*k); top=int((my-90)*k)
    side=int(180*k)
    patch=a[top:top+side,l:l+side]
    mix=smooth((progress-.796)/.169)
    if mix<1:
        y,x=(np.mgrid[top:top+side:.25,l:l+side:.25]+.125)/k
        u=(x-mx)/81; v=(y-my)/81
        q=1-u*u-v*v
        mu=np.sqrt(np.maximum(q,0))
        sun=mu*np.cos(phase)+(-.64*u+.768*v)*np.sin(phase)
        iy=np.clip(((v+1)*81).astype(int),0,161)
        ix=np.clip(((u+1)*81).astype(int),0,161)
        # Bilinear lookup before coverage integration avoids nearest-neighbour jumps.
        fx=np.clip((u+1)*81-.5,0,160.999)
        fy=np.clip((v+1)*81-.5,0,160.999)
        x0=fx.astype(int);y0=fy.astype(int)
        dx=fx-x0;dy=fy-y0
        val=((1-dx)*tex[y0,x0]+dx*tex[y0,x0+1])*(1-dy)+((1-dx)*tex[y0+1,x0]+dx*tex[y0+1,x0+1])*dy
        # A narrow stippled boundary rather than a uniform cut.
        dot=sun+.038*np.sin(phase)*grain[iy,ix]
        shade=np.clip((dot+.032)/(mu+.085),0,1)**.58*smooth((dot+.04)/.12)
        mask=(q>0)*(y<np.interp(x,rx,ry))
        patch[:]=np.where(mask,val*shade,patch.repeat(4,0).repeat(4,1)).reshape(side,4,side,4).mean((1,3))
    if mix>0:
        ox=l+(542-mx)*k-int(448*k)
        oy=top+(779-my)*k-int(686*k)
        moon=crescent[k].transform((side,side),Image.Transform.AFFINE,(1,0,ox,0,1,oy),Image.Resampling.BICUBIC)
        yy,xx=np.ogrid[top:top+side,l:l+side]
        inner=((xx+.5)/k-mx)**2+((yy+.5)/k-my)**2<86**2
        patch[inner]=np.rint((1-mix)*patch[inner]+mix*np.asarray(moon)[inner])
    return Image.fromarray(a)
# The measured wake interval is 72..85 inclusive. Roll off over the last three steps.
distances=np.r_[0,np.cumsum([1]*10+[.86,.46,.14])]
distances=distances/distances[-1]*(arc[-1]-64)+64
keys=np.interp(distances,np.interp([travel(i) for i in range(350)],grid,arc),np.arange(350))
if __name__=='__main__':
    print(arc[-1],distances,keys)
    sheet=Image.new('L',(7*158,2*340))
    for i,n in enumerate(keys):
        sheet.paste(frame(n,star_tick=323+2*i).resize((156,338)),(158*(i%7),340*(i//7)))
    sheet.save(D/'short.png')
    if 'test' in sys.argv: sys.exit()
    frame(349,2.5).convert('RGB').save(M/'still.png')
    with sp.Popen([ff,'-loglevel','error','-y','-f','rawvideo','-pix_fmt','gray','-s','856x1852','-r','60','-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:v','libx264','-preset','veryfast','-crf','9','-movflags','+faststart',str(M/'master.mp4')],stdin=sp.PIPE) as p:
        for n in range(360): p.stdin.write(frame(n).tobytes())
        p.stdin.close()
        if p.wait(): raise RuntimeError('encode')
    
    
    
