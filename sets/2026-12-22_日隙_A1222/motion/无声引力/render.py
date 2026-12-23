from pathlib import Path
import sys,json,subprocess
import numpy as np
from PIL import Image
m=Path(__file__).resolve().parent
sys.path.insert(0,str(Path.cwd()/'.runtime/livp/ffmpeg'))
import imageio_ffmpeg
a=np.asarray(Image.open(Path('sets/2026-12-22_日隙_A1222/wallpapers/无声引力.png')).convert('L'))
Y,X=np.mgrid[:1846,:852]
def hd(b):
    return Image.fromarray(b).resize((2140,4630),Image.Resampling.LANCZOS)
hd(a).convert('RGB').save(m/'still.png')
planet=(Y>=1160)&~((X>510)&(Y<1300))
sat=(X>556)&(Y<1010)
tiny=(X>510)&(Y>=1160)&(Y<1300)
sun=(Y<1160)&(Y>=982)&(X>409-.58*(Y-1000))&~sat
jup=~(planet|sat|tiny|sun)
def layer(mask):
    return Image.fromarray(np.where(mask,a,0))
giant=layer(planet)
ring=layer(sat)
moon=layer(tiny)
star=layer(sun)
def shift(im,dx,dy,scale=1,cx=0,cy=0,angle=0):
    c=np.cos(angle)/scale
    s=np.sin(angle)/scale
    return np.asarray(im.transform(im.size,Image.Transform.AFFINE,(c,s,cx-c*(cx+dx)-s*(cy+dy),-s,c,cy+s*(cx+dx)-c*(cy+dy)),Image.Resampling.BILINEAR))
def phase(i):
    t=np.clip((i-6)/144,0,1)
    return .70*(1-t)**2.5*(1+1.2*t)
def loc(v):
    return 82*v,58*v-7.7*np.sin(np.pi*v/.70)
keys=[6,18,30,42,54,66,78,91,103,114,124,132,137,150]
cfg=dict(master='lock.mp4',still='still.png',playback='wake14',action=dict(frames=keys),display=dict(range=[0,179]),plan=dict(size=470,positions=[[round((207+dx)*856/852),round((868+dy)*1852/1846)] for dx,dy in map(loc,map(phase,keys))]),protection=dict(subject=[105,620,841,1470],fixed=[0,0,856,600]))
(m/'motion.json').write_text(json.dumps(cfg,indent=2))
# Inverse orthographic mapping of Jupiter's belts, with a stationary limb.
J=np.where(jup,a,0).astype('f')
yy,xx=np.mgrid[610:1180,0:550].astype('f')

from PIL import ImageFilter
def sample(tex,u,w):
    ix=u.astype(np.int32)
    iy=w.astype(np.int32)
    fx=u-ix
    fy=w-iy
    return (1-fy)*((1-fx)*tex[iy,ix]+fx*tex[iy,ix+1])+fy*((1-fx)*tex[iy+1,ix]+fx*tex[iy+1,ix+1])
def relief(im,r):
    smooth=np.asarray(im.filter(ImageFilter.GaussianBlur(r)),dtype='f')
    return np.clip((np.asarray(im,dtype='f')+18)/(smooth+18),.36,1.95)
# Transport albedo on a sphere, keeping the lighting in observer space.
def spin(texture,x,y,r,angle,tilt,cx,cy):
    c,s=np.cos(tilt),np.sin(tilt)
    lon=x*c-y*s
    lat=x*s+y*c
    z=np.sqrt(np.maximum(0,r*r-lon*lon-lat*lat))
    phi=angle*(1-.18*(lat/r)**2)
    # Mirror longitudes before the source limb to avoid importing space into the albedo.
    band=np.sqrt(np.maximum(1,r*r-lat*lat))
    phi+=np.arctan2(lon,z)
    limit=np.arccos(np.clip(.45*r/band,0,1))
    q=band*np.sin(limit-np.abs(phi-limit))
    ratio=1
    return sample(texture,np.clip(cx+(c*q*ratio+s*lat),0,850),np.clip(cy+(-s*q*ratio+c*lat),0,1844))

# Fit projected ellipsoid to the illuminated limb. One inverse map for all cloud scales.
R=232.13
CX,CY=208.86,867.38
def light(x,y,z):
    mu=(.85*x+.49*y-.42*z)/R
    return 5+205*np.clip((mu+np.sqrt(mu*mu+.022))*.5,0,1)**.82
def surface(u,w,v):
    x=u-CX+.033277*(w-CY)
    y=(w-CY)*.9951
    z=np.sqrt(np.maximum(0,R*R-x*x-y*y))
    c,s=np.cos(.27),np.sin(.27)
    lat=s*x+c*y
    lon=c*x-s*y
    phi=.81*v
    band=np.sqrt(np.maximum(.01,R*R-lat*lat))
    initial=np.arctan2(lon,z)
    longitude=initial+phi
    limit=np.arccos(np.clip(.19*R/band,0,1))
    # Extend past the photographed hemisphere with a narrow strip of nearby belts.
    limit=np.maximum(initial,limit)
    beyond=np.maximum(0,longitude-limit)
    q=band*np.sin(np.minimum(longitude,limit)-.20*np.sin(3.4*beyond))
    lat-=np.sign(lat)*np.sin(4*beyond)*(3+1.5*np.sin(.09*lat))*np.minimum(1,np.abs(lat)/60)
    tx=c*q+s*lat
    ty=-s*q+c*lat
    rr=np.hypot(x,y)
    gain=light(x,y,z)/light(tx,ty,np.sqrt(np.maximum(0,R*R-tx*tx-ty*ty)))
    srcx=CX+tx-.033277*ty/.9951
    srcy=CY+ty/.9951
    val=sample(J,np.clip(srcx,0,850),srcy)*gain
    # Use only geometric coverage in the outermost silhouette pixels.
    rim=rr>=231
    val[rim]=sample(J,u[rim],w[rim])
    return np.clip(val,0,255)

st=relief(ring,4)
ry,rx=np.mgrid[-46:47,-46:47].astype('f')
# Cloud motion follows the measured limb rather than the image axes.
gx=np.arange(852)
edge=1160+np.argmax(np.asarray(giant)[1160:]>24,axis=0)
edge=np.polyval(np.polyfit(gx[:790]/850,edge[:790],6),gx/850)
gy,gxx=np.mgrid[1160:1846,:852].astype('f')
height=gy-edge
flow=122*np.clip((820-gxx)/510,0,1)*np.clip((height-2)/55,0,1)
G=np.asarray(giant)
def frame(v):
    if v<1e-6:return a
    b=shift(star,-14*v,10*v)
    globe=np.array(ring)
    part=globe[899:992,645:738]
    blend=.65*min(1,v*5)*np.clip((41-np.hypot(rx,ry))/10,0,1)*np.clip((np.abs(ry+.303*rx-1)-4)/4,0,1)
    clouds=spin(st,rx,ry,47,-1.12*v,.31,691,945)
    part[:]=np.clip(part*(1+blend*(clouds/(st[899:992,645:738]+1e-6)-1)),0,255)
    b=np.maximum(b,shift(Image.fromarray(globe),-86*v,-54*v-9.1*np.sin(np.pi*v/.70),1-.09*v,692,945,.11*v))
    dx,dy=loc(v)
    x=xx-207-dx
    y=yy-868-dy
    u=np.clip(x+207,0,850)
    w=y+868
    val=surface(u,w,v)
    val*=np.clip(1-v*.32*(1-y/235),.2,1)
    patch=b[610:1180,:550]
    patch[(x*x+y*y<234**2)|(val>12)]=0
    val=np.rint(val).astype('uint8')
    np.maximum(patch,val,out=patch)
    small=shift(moon,-45*v,23*v,1+.04*v,569,1236,-.13*v).copy()
    # Fit atmospheric tangent to the leading illuminated cloud tops.
    cloud=np.array(giant)
    sx=np.minimum(850,gxx+v*flow)
    sy=np.clip(height+np.interp(sx,gx,edge),0,1844)
    moving=sample(G,sx,sy)
    mix=np.clip((1845-sy)/48,0,1)
    cloud[1160:]=moving*mix+cloud[1160:]*(1-mix)
    g=shift(Image.fromarray(cloud),-33*v,-178*v,1+.15*v,0,1190,-.048*v)
    horizon=np.argmax(g>7,axis=0)
    small[(Y>=horizon)&(horizon>0)]=0
    b=np.maximum(b,small)
    g=(g*np.clip((1846-80*v-Y)/65,0,1)**v).astype('uint8')
    b[(Y>=horizon)&(horizon>0)]=0
    result=np.maximum(b,g)
    if v<.005:
        k=v/.005
        outside=np.ones(result.shape,bool)
        outside[610:1180,:550]=~((x*x+y*y<240**2)&(val>0)&((yy<horizon[:550])|(horizon[:550]==0)))
        result[outside]=np.rint(result[outside]*k+a[outside]*(1-k)).astype(np.uint8)
    return result
p=subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-y','-f','rawvideo','-pix_fmt','gray','-s','2140x4630','-r','60','-i','-','-c:v','libx264','-preset','ultrafast','-qp','0','-pix_fmt','yuvj420p',str(m/'master.mp4')],stdin=subprocess.PIPE)
for i in range(180):
    if i<=150: b=frame(phase(i))
    p.stdin.write(hd(b).tobytes())
p.stdin.close()
assert p.wait()==0











