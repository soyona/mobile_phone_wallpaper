"""Reusable Studio-01 V2.0 scene assets and wallpaper composition.

Build the two 3D-projected RGBA/visible screen assets once; use a mathematically
matched inverse projection to texture them. The model, material and front
production assets remain unchanged.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
import numpy as np
from PIL import Image, ImageColor, ImageOps

ROOT=Path(__file__).resolve().parent.parent
D=json.loads((ROOT/'device.json').read_text(encoding='utf-8-sig'))
SC=json.loads((ROOT/'scenes.json').read_text(encoding='utf-8-sig'))
W,H=SC['canvas']; S=D['screen']; DISPLAY=(S['width'],S['height'])
VIEWS=SC['views']
assert SC['deviceVersion']==D['version']=='2.0.0'

def load_module(name,file):
    spec=importlib.util.spec_from_file_location(name,ROOT/'source'/file)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod

def rotation(view):
    x,y,z=np.radians(view['rotation'])
    X=np.array([[1,0,0],[0,np.cos(x),-np.sin(x)],[0,np.sin(x),np.cos(x)]])
    Y=np.array([[np.cos(y),0,np.sin(y)],[0,1,0],[-np.sin(y),0,np.cos(y)]])
    Z=np.array([[np.cos(z),-np.sin(z),0],[np.sin(z),np.cos(z),0],[0,0,1]])
    return Z@X@Y

def inverse_projection(view):
    """Output pixel coordinates to the local screen texture coordinate system."""
    rot=rotation(view)
    scale=view['scale']; A=scale*rot[:2,:2]
    offset=np.array([W/2,H/2])+scale*rot[:2,2]*view['screenPlaneZ']+A@np.array([S['x']-W/2,S['y']-H/2])
    inv=np.linalg.inv(A); off=-inv@offset
    return (inv[0,0],inv[0,1],off[0],inv[1,0],inv[1,1],off[1])

def build_views():
    """Tag true 3D display triangles before depth rendering, not inferred from outline."""
    R=load_module('studio_render','render-3d.py')
    mesh=R.create_mesh(True)
    vertices=np.asarray(mesh.v)
    screen_center=np.flatnonzero(np.all(np.isclose(vertices,[0,0,33],atol=1e-6),axis=1))
    assert len(screen_center)==1,"Screen center changed"
    center=int(screen_center[0])
    count=0
    for i,(a,b,c,mat) in enumerate(mesh.f):
        if center in (a,b,c) and mat=='dark_glass':
            mesh.f[i]=(a,b,c,'__display__');count+=1
    assert count>100,"Display cap not identified"
    # Sentinel color cannot arise from the existing neutral metal/black/blue lens palette.
    mark=np.array([255,0,255],np.uint8)
    old_shade=R.shade
    def shade(pos,n,view,mat):
        if mat=='__display__':return np.broadcast_to(mark,(len(pos),3))
        return old_shade(pos,n,view,mat)
    R.shade=shade
    for key in ('three-quarter','three-quarter-mirror'):
        v=VIEWS[key]
        hi=R.render(mesh,W*3//2,H*3//2,v['scale']*1.5,rotation(v).astype(np.float32))
        display=(hi[:,:,3]==255)&np.all(hi[:,:,:3]==mark,axis=2)
        assert display.sum()>1000000
        high_mask=Image.fromarray(display.astype(np.uint8)*255)
        hi[display]=0
        f=Image.fromarray(hi).resize((W,H),Image.Resampling.LANCZOS)
        mask=high_mask.resize((W,H),Image.Resampling.LANCZOS)
        # RGB and alpha at display boundary independently antialiased; combined by coverage.
        (ROOT/v['bezel']).parent.mkdir(parents=True,exist_ok=True)
        f.save(ROOT/v['bezel'],optimize=True)
        mask.save(ROOT/v['mask'],optimize=True)
        del hi,display,high_mask
        print(f'Built {key}: depth-tested 3D geometry and projected screen mask')

def fit_texture(path,fit):
    with Image.open(path) as im:
        src=ImageOps.exif_transpose(im).convert('RGB')
    if fit=='cover':return ImageOps.fit(src,DISPLAY,Image.Resampling.LANCZOS)
    fitted=ImageOps.contain(src,DISPLAY,Image.Resampling.LANCZOS)
    screen=Image.new('RGB',DISPLAY,'#000000')
    screen.paste(fitted,((DISPLAY[0]-fitted.width)//2,(DISPLAY[1]-fitted.height)//2))
    return screen

def project_texture(texture,view):
    if view['mapping']=='front':
        projected=Image.new('RGB',(W,H))
        projected.paste(texture,(S['x'],S['y']))
        return projected
    return texture.transform((W,H),Image.Transform.AFFINE,inverse_projection(view),Image.Resampling.BICUBIC,fillcolor=(0,0,0))

def layer(wallpaper,view_id,fit):
    view=VIEWS[view_id]
    with Image.open(ROOT/view['bezel']) as img:
        frame=np.asarray(img.convert('RGBA'))
    with Image.open(ROOT/view['mask']) as img:
        mask=np.asarray(img.convert('L'))
    assert frame.shape==(H,W,4) and mask.shape==(H,W)
    texture=np.asarray(project_texture(fit_texture(wallpaper,fit),view))
    # Pixel coverage is complementary: blend both surfaces, not two overlapping alpha layers.
    # This avoids a dark seam at the antialiased screen edge.
    a=frame[:,:,3].astype(np.float32)/255
    m=mask.astype(np.float32)/255
    m=np.minimum(m,1-a)
    total=a+m
    out=np.zeros_like(frame)
    safe=np.where(total>0,total,1)
    for c in range(3):
        out[:,:,c]=np.rint((frame[:,:,c]*a+texture[:,:,c]*m)/safe).astype(np.uint8)
    out[:,:,3]=np.rint(total*255).astype(np.uint8)
    return Image.fromarray(out)

def compose_scene(wallpapers,output,view='front',fit='cover',background='#000000'):
    paths=[Path(p) for p in wallpapers]; output=Path(output)
    if len(paths)!=VIEWS[view]['count']:raise ValueError(f'{view} requires {VIEWS[view]["count"]} wallpaper(s)')
    if any(output.resolve()==p.resolve() for p in paths):raise ValueError('Output must not overwrite input')
    if output.suffix.lower()!='.png':raise ValueError('Output must be PNG')
    # Exact backward compatibility for the accepted single-device front.
    if view=='front':
        load_module('studio_compose','compose.py').compose(paths[0],output,fit,background)
        return
    canvas=Image.new('RGBA',(W,H),ImageColor.getcolor(background,'RGBA'))
    if view=='multi-device':
        for slot in VIEWS[view]['layers']:
            img=layer(paths[slot['input']],slot['view'],fit)
            scale=slot['scale']; w,h=round(W*scale),round(H*scale)
            img=img.resize((w,h),Image.Resampling.LANCZOS)
            cx,cy=slot['center']; pos=(round(cx-w/2),round(cy-h/2))
            bbox=img.getbbox()
            assert bbox and bbox[0]+pos[0]>=0 and bbox[1]+pos[1]>=0 and bbox[2]+pos[0]<=W and bbox[3]+pos[1]<=H,"Device clipped by canvas"
            canvas.alpha_composite(img,pos)
    else:canvas.alpha_composite(layer(paths[0],view,fit))
    output.parent.mkdir(parents=True,exist_ok=True)
    canvas.convert('RGB').save(output)
    print(f'{output} | {view} | {W} x {H} RGB PNG | fit={fit}')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('wallpapers',type=Path,nargs='*')
    p.add_argument('--output',type=Path)
    p.add_argument('--view',choices=('front','three-quarter','multi-device'),default='front')
    p.add_argument('--fit',choices=('cover','contain'),default='cover')
    p.add_argument('--background',default='#000000')
    p.add_argument('--build-assets',action='store_true')
    a=p.parse_args()
    if a.build_assets:build_views()
    if a.wallpapers:
        if not a.output:p.error('--output is required')
        compose_scene(a.wallpapers,a.output,a.view,a.fit,a.background)
    elif not a.build_assets:p.error('provide wallpapers or --build-assets')
