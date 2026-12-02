"""Rebuild and verify the front optical module from the unified 3D model.

The local render shares the full scene projection, global sampling grid,
depth test and shader. Only an aperture neighborhood is updated.
"""
from pathlib import Path
import sys
import argparse
import numpy as np
from PIL import Image, ImageDraw
sys.dont_write_bytecode=True
from importlib.util import spec_from_file_location, module_from_spec

ROOT=Path(__file__).resolve().parent.parent
KEYS=('front','three-quarter','three-quarter-mirror','fan-left','fan-right','flat','flat-right')

def load(name):
    spec=spec_from_file_location(name,ROOT/'source'/f'{name}.py')
    mod=module_from_spec(spec);spec.loader.exec_module(mod)
    return mod

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rebuild',action='store_true')
    args=parser.parse_args()
    scene=load('compose-scenes')
    R=load('render-3d')
    mesh=R.create_mesh()
    assert sum(f[3].startswith('camera_') for f in mesh.f)>100
    render_mesh=R.create_mesh()
    center=int(np.flatnonzero(np.all(np.isclose(render_mesh.v,[0,0,33],atol=1e-6),axis=1))[0])
    render_mesh.f=[(a,b,c,'__display__' if center in (a,b,c) and mat=='dark_glass' else mat)
                   for a,b,c,mat in render_mesh.f]
    cam=R.S['camera']
    ap=R.D['cameraAssembly']['aperture']
    assert ap['width'] > 2*ap['radius'] and ap['height']==2*ap['radius']
    assert ap['x']+cam['radius']<cam['cx']<ap['x']+ap['width']-cam['radius']
    assert ap['y']+cam['radius']<cam['cy']<ap['y']+ap['height']-cam['radius']
    sheet=Image.new('RGB',(1200,720),'#25282c')
    pen=ImageDraw.Draw(sheet)
    pen.text((20,15),'STUDIO-01 | FRONT OPTICAL MODULE | SEVEN VIEWS',fill='white',font_size=24)
    for i,key in enumerate(KEYS):
        view=scene.VIEWS[key]
        rot=scene.rotation(view).astype(np.float32)
        scale=view['scale']; eye=view.get('cameraY',0);dist=view.get('cameraDistance')
        def project(x,y,z=33):
            p=rot@np.array([x-R.W/2,y-R.H/2,z])
            if view['mapping']=='perspective':
                return np.array([R.W/2,R.H/2+eye*scale])+(p[:2]-[0,eye])*dist*scale/(dist-p[2])
            return np.array([R.W/2,R.H/2])+p[:2]*scale
        # Project all corners of aperture's 3D bounding volume. Pad for
        # Lanczos support and integer alignment to the full 1.5x sample grid.
        corners=np.array([project(x,y,z) for x in (ap['x'],ap['x']+ap['width'])
                          for y in (ap['y'],ap['y']+ap['height']) for z in (33,37.5)])
        lo=(np.floor((corners.min(axis=0)-16)/2)*2).astype(int)
        hi=(np.ceil((corners.max(axis=0)+16)/2)*2).astype(int)
        box=(*lo,*hi)
        w,h=hi-lo
        offset=tuple(lo*3//2)
        canvas=(R.W*3//2,R.H*3//2)
        rig=R.studio_rig(key,rot)
        mask_path=ROOT/view['mask']
        with Image.open(mask_path) as im:screen_mask=im.convert('L')
        # Ignore the outer 8 px of the crop; those pixels depend on samples
        # beyond local render bounds. The entire aperture lies inside.
        region=(slice(8,-8),slice(8,-8))
        for j,color in enumerate(scene.COLORS):
            R.select_material(color)
            path=scene.bezel_path(view,color)
            with Image.open(path) as im:frame=im.convert('RGBA')
            original=R.shade
            mark=np.array([255,0,255],np.uint8)
            R.shade=lambda p,n,d,m:np.broadcast_to(mark,(len(p),3)) if m=='__display__' else original(p,n,d,m,rig=rig)
            try:
                if view['mapping']=='perspective':
                    raw=scene.render_perspective(R,render_mesh,w*3//2,h*3//2,scale*1.5,rot,dist,eye,canvas,offset)
                else:
                    raw=R.render(render_mesh,w*3//2,h*3//2,scale*1.5,rot,canvas=canvas,offset=offset)
            finally:R.shade=original
            display=(raw[:,:,3]==255)&np.all(raw[:,:,:3]==mark,axis=2)
            mask_patch=Image.fromarray(display.astype(np.uint8)*255).resize((w,h),Image.Resampling.LANCZOS)
            raw[display]=0
            patch=Image.fromarray(raw).resize((w,h),Image.Resampling.LANCZOS)
            expected=np.asarray(patch)
            expected_mask=np.asarray(mask_patch)
            actual=np.asarray(frame.crop(box))
            old_mask=np.asarray(screen_mask.crop(box))
            # The optical window replaces display coverage only; total
            # fully opaque body coverage must remain unchanged.
            old_full=(actual[:,:,3].astype(int)+old_mask.astype(int))>=250
            new_full=(expected[:,:,3].astype(int)+expected_mask.astype(int))>=250
            assert not np.any((old_full & ~new_full)[region]),(key,color,'body coverage lost')
            assert not np.any((~old_full & new_full & (expected_mask==255))[region]),(key,color,'body coverage gained outside optical window')
            if args.rebuild:
                updated=actual.copy();updated[region]=expected[region]
                frame.paste(Image.fromarray(updated),box);frame.save(path,optimize=True)
                if j==0:
                    mp=old_mask.copy();mp[region]=expected_mask[region]
                    screen_mask.paste(Image.fromarray(mp),box);screen_mask.save(mask_path,optimize=True)
                else:assert np.array_equal(old_mask[region],expected_mask[region]),(key,color,'mask mismatch')
            else:
                assert np.array_equal(actual[region],expected[region]),(key,color,'stale optical module')
                assert np.array_equal(old_mask[region],expected_mask[region]),(key,color,'stale screen mask')
            # Center of each rounded end, lens center, and capsule midpoint.
            for x,y in [(ap['x']+ap['radius'],ap['y']+ap['height']/2),
                        (ap['x']+ap['width']/2,ap['y']+ap['height']/2),(cam['cx'],cam['cy'])]:
                px,py=np.rint(project(x,y)).astype(int)-lo
                assert expected[py,px,3]==255 and expected_mask[py,px]==0,(key,'window not opaque')
            assert np.any((expected[:,:,2]>expected[:,:,0].astype(int)+10)&(expected[:,:,3]==255)),key
            if j==0:
                bg=Image.new('RGBA',(w,h),'#777777');bg.alpha_composite(patch)
                tile=bg.convert('RGB')
                tile.thumbnail((275,240),Image.Resampling.LANCZOS)
                col,row=i%4,i//4
                sheet.paste(tile,(20+col*295,76+row*330))
                pen.text((20+col*295,48+row*330),key.upper(),fill='white',font_size=18)
        print('PASS:',key,'four colors, capsule, lens and projected display mask',flush=True)
    if args.rebuild:
        for color in scene.COLORS:
            R.select_material(color);R.export_obj(mesh,color)
    sheet.save(ROOT/'previews/camera-detail.png')
    print('PASS: 28 assets; unified optical module and mask alignment verified')

if __name__=='__main__':main()
