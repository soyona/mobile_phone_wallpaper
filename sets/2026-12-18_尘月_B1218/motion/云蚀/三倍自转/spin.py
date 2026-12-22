"""Twenty-one degrees around a tilted lunar axis. Read the approved scene without editing it."""
import sys, json, shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageChops
M=Path(__file__).resolve().parent
approved=M.parent/'星空'
sys.path.insert(0,str(approved))
import render as scene
D=scene.D.parent/'三倍自转'
D.mkdir(exist_ok=True,parents=True)
base=scene.low
static=scene.frame
plate=scene.high[1].astype('f')
radius=202.5
Y,X=(np.mgrid[:450,:450].astype('f')-224.5)/radius
R=np.hypot(X,Y)
inside=R<1
x,y=X[inside],Y[inside]
z=np.sqrt(np.maximum(0,1-x*x-y*y))
tilt=np.radians(7)
ax,ay=np.sin(tilt),np.cos(tilt)
dot=ax*x+ay*y
# Fix the subpixel limb coverage. A tiny unobserved sliver blends into the limb.
cover=scene.smooth((1-R[inside])*radius+.5)
def spin(n):
    u=min(1,n/339)
    theta=np.radians(21)*(1-u*u*(3-2*u))
    if theta==0: return base[1]
    c,s=np.cos(theta),np.sin(theta)
    # Inverse Rodrigues rotation of the visible hemisphere into the approved view.
    a=x*c+ay*z*s+ax*dot*(1-c)
    b=y*c-ax*z*s+ay*dot*(1-c)
    depth=z*c+(ax*y-ay*x)*s
    factor=np.minimum(1,.991/np.maximum(1e-6,np.hypot(a,b)))
    U=224.5+radius*a*factor
    V=224.5+radius*b*factor
    i,j=U.astype(int),V.astype(int)
    du,dv=U-i,V-j
    sample=(plate[j,i]*(1-du)+plate[j,i+1]*du)*(1-dv)+(plate[j+1,i]*(1-du)+plate[j+1,i+1]*du)*dv
    sample*=cover*(.9+.1*z)/(.9+.1*np.abs(depth))
    alpha=scene.smooth(np.minimum(z,depth)/.155)
    # Restore the exact approved plate as motion settles.
    value=plate.copy()
    value[inside]+=alpha*(sample-plate[inside])
    im=Image.fromarray(np.clip(value,0,255).astype('uint8'))
    # Match the 0.5 HD pixel vertical offset of the approved plate.
    canvas=Image.new('L',(460,465))
    canvas.paste(im,(5,8))
    down=canvas.resize((184,186),Image.Resampling.LANCZOS).crop((2,3,182,183))
    weight=scene.smooth(theta/.002)
    return np.rint(base[1]*(1-weight)+np.asarray(down)*weight).astype('uint8')
def frame(n,lock=False):
    scene.low=(base[0],spin(n),base[2])
    try: return static(n,lock=lock)
    finally: scene.low=base
def generate():
    assert ImageChops.difference(scene.still,Image.open(approved/'still.png').convert('L')).getbbox() is None
    pics=[]
    for n in scene.keys:
        before=static(n,lock=True)
        after=frame(n,lock=True)
        box=ImageChops.difference(before,after).getbbox()
        if box: assert box[0]>=452 and box[1]>=689 and box[2]<=632 and box[3]<=869
        pics.append(after)
    assert not box
    scene.M=M
    scene.D=D
    scene.frame=frame
    scene.preview()
    shutil.copyfile(approved/'still.png',M/'still.png')
    scene.encode('key.mp4',(pics[min(13,max(0,i-72))] for i in range(159)))
    scene.encode('master.mp4',(frame(n) for n in range(360)))
    (M/'motion.json').write_text(json.dumps(dict(master='master.mp4',still='still.png',prearranged='key.mp4'),indent=2)+'\n')
if __name__=='__main__': generate()
