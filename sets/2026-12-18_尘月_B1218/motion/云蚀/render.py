from pathlib import Path
import json,sys,zipfile,subprocess as sp
import numpy as np
from PIL import Image
import imageio_ffmpeg
M=Path(__file__).resolve().parent
S=M.parents[1]/'wallpapers/02'
D=M.parents[3]/'.tmp/B1218/云蚀'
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

# Static camera and full moon. Texture the sphere on a supersampled grid.
MX,MY=542,779
def lunar_plate(k):
    n=int(180*k)
    yy,xx=(np.mgrid[:n,:n]+.5)/k-90
    rho=np.hypot(xx,yy)/81
    rng=np.random.default_rng(3921)
    albedo=np.asarray(Image.fromarray(tex.astype('f')).resize((int(162*k),)*2,Image.Resampling.BICUBIC))
    plate=np.zeros((n,n),'f')
    a=(n-len(albedo))//2
    plate[a:a+len(albedo),a:a+len(albedo)]=albedo
    return np.clip(((.79*plate+34)+rng.normal(0,11,plate.shape))*(.83+.17*np.sqrt(np.maximum(0,1-rho*rho)))*smooth((1-rho)*81*k+.5),0,250)
# Advect one optical-depth field. The upper wisps are thinner than the central bank.
def atmosphere():
    rng=np.random.default_rng(121871)
    w,h=2750,1000
    y,x=np.ogrid[:h,:w]
    x=(x.astype('f')+.5)/2.5-MX
    y=(y.astype('f')+.5)/2.5-200
    def noise(a,b):
        grid=rng.standard_normal((round(400/b),round(1100/a))).astype('f')
        return np.asarray(Image.fromarray(grid).resize((w,h),Image.Resampling.BICUBIC))
    f=sum(a*noise(dx,dy) for a,dx,dy in [(1,83,34),(.6,40,14),(.35,18,7),(.21,8,3),(.13,3,1.6),(.055,1,.8)])
    z=y+.245*x+4*np.sin(.034*x)+6*f
    edge=29+.88*z+13*f+8*np.sin(z*.075)
    bank=3.8*smooth((edge-x+27)/52)*np.exp(-((z-4)/66)**4)
    wisps=1.07*np.exp(-((z-50)/7)**2)*smooth((105-x+8*f)/61)+.85*np.exp(-((z+57)/9)**2)*smooth((72-x+10*f)/62)
    depth=(bank+wisps)*np.exp(.54*f)*smooth((156-np.abs(y))/48)
    trans=np.exp(-depth)
    return Image.fromarray(trans.astype('f')),Image.fromarray((np.sqrt(trans)*(1-trans)*np.clip(.7+.2*f+.34*noise(.9,.9),0,2)).astype('f'))
tr,edge=atmosphere()
def sample(field,dx,k):
    scale=2.5/k
    return np.asarray(field.transform((int(856*k),int(400*k)),Image.Transform.AFFINE,
        (scale,0,dx*2.5,0,scale,0),Image.Resampling.BILINEAR))
direct=lighting(MX,MY,0)
ambient=lighting(MX,MY,np.pi)
# Penumbra: filter the same optical field and project at different depths.
from PIL import ImageFilter
soft=np.array(tr.point(lambda p:p*255).convert('L').filter(ImageFilter.GaussianBlur(64)).resize((1100,400)),float)/255
shadow_y=np.clip((209+.17*(Y-1080)+10*np.sin(X/71)).astype(int),0,399)
shadow_x=MX-31+.185*(X-440)+.04*(Y-1150)
def assets(k):
    y,x=np.ogrid[:int(400*k),:int(856*k)]
    scatter=152*np.exp(-np.hypot((x+.5)/k-MX,(y+.5)/k-200)/92)
    return terrain(k),lunar_plate(k),scatter.astype('f')
# Derive both display resolutions from one plate, including the half-pixel vertical offset.
high=assets(2.5)
canvas=Image.new('L',(2140,4630))
canvas.paste(Image.fromarray(high[1].astype('uint8')),(1130,round(579*2.5)+275))
down=np.array(canvas.resize((856,1852),Image.Resampling.LANCZOS).crop((452,689,632,869)))
low=(terrain(1),down,assets(1)[2])
def frame(n,k=1,lock=False):
    u=min(1,n/339)
    # Moderate ease out, no repeated fade or camera motion.
    dx=26+170*(u+.12*u*u*(1-u)+.88*u**7*(1-u))
    src,moon,scatter=low if k==1 else high
    a=np.zeros((int(1852*k),int(856*k)),np.uint8)
    sky(a,k,323+26*u if lock else u*349,MX,MY,0,lock)
    sx0=shadow_x+dx
    ix=sx0.astype(int)
    visibility=soft[shadow_y,ix]*(ix+1-sx0)+soft[shadow_y,ix+1]*(sx0-ix)
    field=ambient+(direct-ambient)*(.07+.93*visibility)
    gain=np.asarray(Image.fromarray(field.astype('f')).resize(src.shape[::-1],Image.Resampling.BILINEAR))
    a[int(900*k):]=np.minimum(255,src*gain+.5)
    top=round((MY-200)*k)
    patch=a[top:top+int(400*k)]
    l=int((MX-90)*k); b=int(110*k)
    patch[b:b+len(moon),l:l+len(moon)]=moon
    opacity=sample(tr,dx,k)
    halo=sample(edge,dx,k)*scatter
    sky_part=patch[:int(337*k)]
    sky_part[:]=np.clip(sky_part*opacity[:len(sky_part)]+halo[:len(sky_part)]+.5,0,255)
    return Image.fromarray(a)
keys=np.linspace(0,339,14)
def preview():
    sheet=Image.new('L',(7*158,2*340),20)
    crop=Image.new('L',(4*302,2*232),20)
    for i,n in enumerate(keys):
        im=frame(n,lock=True)
        sheet.paste(im.resize((156,338)),(158*(i%7),340*(i//7)))
        if i in [0,2,4,6,8,10,12,13]:
            j=i//2 if i<13 else 7
            crop.paste(im.crop((392,664,692,894)),(302*(j%4),232*(j//4)))
    sheet.save(D/'keys.png')
    crop.save(D/'detail.png')
def encode(file,frames):
    with sp.Popen([ff,'-loglevel','error','-y','-f','rawvideo','-pix_fmt','gray','-s','856x1852','-r','60','-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:v','libx264','-preset','veryfast','-crf','8','-movflags','+faststart',str(M/file)],stdin=sp.PIPE) as p:
        for im in frames: p.stdin.write(im.tobytes())
        p.stdin.close()
        if p.wait(): raise RuntimeError('encode')
if __name__=='__main__':
    preview()
    if 'test' in sys.argv: sys.exit()
    frame(349,2.5).convert('RGB').save(M/'still.png')
    pics=[frame(n,lock=True) for n in keys]
    encode('key.mp4',(pics[min(13,max(0,i-72))] for i in range(159)))
    encode('master.mp4',(frame(n) for n in range(360)))
    (M/'motion.json').write_text(json.dumps(dict(master='master.mp4',still='still.png',prearranged='key.mp4'),indent=2)+'\n')

