from pathlib import Path
import sys, subprocess,json
import numpy as np
from PIL import Image
m=Path(__file__).resolve().parent
sys.path.insert(0,str(m.parents[2]/'.runtime/livp/ffmpeg'))
import imageio_ffmpeg
a=np.array(Image.open(m.parent/'wallpapers/日隙.png').convert('L'))
def hd(x):
    return Image.fromarray(x).resize((2140,4630),Image.Resampling.NEAREST)
hd(a).convert('RGB').save(m/'still.png')
y,x=np.mgrid[:1846,:852]
moon=(x>=560)&(y<1120)
my,mx=np.where(moon & (a>0))
base=a.copy()
base[moon]=0
# Separate the photosphere from the nearer cloud deck at the dark gap.
sun=((x-453)**2+(y-1006)**2<106**2)|((x>=330)&(x<560)&(y<1050))
sy,sx=np.where(sun & (base>0))
planet=base.copy()
planet[sun]=0
py,px=np.where(planet>0)
# Curved cloud tracks about the projected spin pole.
radius=np.hypot(px+155,2380-py)
theta=np.arctan2(px+155,2380-py)
seed=np.random.default_rng(1222).random(len(px))
yy,xx=np.mgrid[850:1130,300:650]
# Projected sphere with an inclined rotation axis.
Y,X=np.mgrid[-102:103,-102:103]
disc=X**2+Y**2<=101**2
Z=np.sqrt(np.maximum(0,101**2-X**2-Y**2))
def pos(i):
    t=np.clip((i-6)/144,0,1)
    u=t*(1.30-.30*t**3)
    return round(454+223*u),round(984+22*u-26*np.sin(np.pi*u)),u
keys=[6,16,26,36,46,56,66,76,87,98,110,122,134,150]
cfg=dict(master='master.mp4',still='still.png',playback='wake14',action=dict(frames=keys),display=dict(range=[0,179]),plan=dict(size=228,positions=[[round(x*856/852),round(y*1852/1846)] for x,y,u in map(pos,keys)]),protection=dict(subject=[50,790,800,1350],fixed=[0,0,856,780]))
(m/'motion.json').write_text(json.dumps(cfg,indent=2))
p=subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-y','-f','rawvideo','-pix_fmt','gray','-s','2140x4630','-r','60','-i','-','-c:v','libx264','-preset','ultrafast','-qp','0','-pix_fmt','yuv420p',str(m/'master.mp4')],stdin=subprocess.PIPE)
for i in range(180):
    cx,cy,u=pos(i)
    v=1-u
    b=np.zeros_like(a)
    # Distant sun sweeps down-left while the closer satellite crosses right.
    dx,dy=round(64*v),-round(70*v)
    b[sy+dy,sx+dx]=255
    r=.86*v
    tx=X*np.cos(r)+Y*np.sin(r)
    ty=Y*np.cos(r)-X*np.sin(r)
    lon=.62*v
    rx=tx*np.cos(lon)+Z*np.sin(lon)
    back=Z*np.cos(lon)<tx*np.sin(lon)
    rx[back]=tx[back]
    b[1006+dy+Y[disc],453+dx+X[disc]]=base[1006+np.rint(ty[disc]).astype(int),453+np.rint(rx[disc]).astype(int)]
    patch=b[850:1130,300:650]
    patch[(xx-cx)**2+(yy-cy)**2<=114**2]=0
    lit=np.random.default_rng(1223).random(len(mx)) < u**1.8
    b[my[lit]+cy-1006,mx[lit]+cx-677]=255
    # Small distant moon sinks behind the near limb.
    if v>0:
        qx=round(196-65*u)
        qy=round(986+102*u)
        j,k=np.mgrid[-53:54,-53:54]
        cres=(j*j+k*k<=51**2)&((k+10)**2+(j-3)**2>52**2)
        surface=1017+.105*(qx+k+55*v)+.00042*(qx+k+55*v)**2+99*v
        take=cres & (qy+j<surface)
        b[qy+j[take],qx+k[take]]=255
    # Foreground orbital parallax and differential rotation.
    ang=theta+v*(.076+.012*np.sin(radius/36))
    ix=np.rint(radius*np.sin(ang)-155-155*v).astype(int)
    iy=np.rint(2380-radius*np.cos(ang)+99*v).astype(int)
    keep=(ix>=0)&(ix<852)&(seed<1-.37*np.sin(np.pi*v*.82))
    b[iy[keep],ix[keep]]=255
    if i==150: assert np.array_equal(a,b)
    p.stdin.write(hd(b).tobytes())
p.stdin.close()
assert p.wait()==0




