"""Platform-specific publication composition; retains independent 9:16 source assets."""
import argparse
import importlib.util
import sys
from pathlib import Path
from PIL import Image, ImageColor
sys.dont_write_bytecode=True

ROOT=Path(__file__).resolve().parent.parent
spec=importlib.util.spec_from_file_location('studio_scenes',ROOT/'source/compose-scenes.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

PROFILES={'xhs':(1080,1440),'master-3x4':(2160,2880),'master-9x16':(2160,3840)}

def compose(wallpapers,output,view='front',fit='cover',background='#000000',profile='xhs'):
    paths=[Path(p) for p in wallpapers];output=Path(output)
    if len(paths)!=m.VIEWS[view]['count']:raise ValueError('Invalid wallpaper count')
    if output.suffix.lower()!='.png' or any(output.resolve()==p.resolve() for p in paths):raise ValueError('Require independent PNG output')
    if profile=='master-9x16':
        return m.compose_scene(paths,output,view,fit,background)
    # Compose on a 2x publication master, never stretch or crop a device.
    W,H=2160,2880
    canvas=Image.new('RGBA',(W,H),ImageColor.getcolor(background,'RGBA'))
    if view=='multi-device':
        # Preserve the approved inward-fan positions and occlusion; fit group width.
        for slot in m.VIEWS[view]['layers']:
            im=m.layer(paths[slot['input']],slot['view'],fit,slot.get('textureCentering',(.5,.5)))
            w,h=round(m.W*slot['scale']),round(m.H*slot['scale'])
            im=im.resize((w,h),Image.Resampling.LANCZOS)
            cx,cy=slot['center']
            x,y=round(cx-w/2),round(cy-h/2+(H-m.H)/2)
            bb=im.getchannel('A').getbbox()
            assert bb and 0<=x+bb[0] and 0<=y+bb[1] and x+bb[2]<=W and y+bb[3]<=H
            canvas.alpha_composite(im,(x,y))
    else:
        im=m.layer(paths[0],view,fit)
        bb=im.getchannel('A').getbbox()
        assert bb
        im=im.crop(bb)
        factor=min(W*.92/im.width,H*.90/im.height)
        im=im.resize((round(im.width*factor),round(im.height*factor)),Image.Resampling.LANCZOS)
        canvas.alpha_composite(im,((W-im.width)//2,(H-im.height)//2))
    output.parent.mkdir(parents=True,exist_ok=True)
    result=canvas.convert('RGB')
    if result.size!=PROFILES[profile]:result=result.resize(PROFILES[profile],Image.Resampling.LANCZOS)
    result.save(output)
    print(f'{output} | {view} | {profile} | {result.size} RGB PNG')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('wallpapers',nargs='+',type=Path)
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--view',choices=('front','three-quarter','multi-device'),default='front')
    p.add_argument('--fit',choices=('cover','contain'),default='cover')
    p.add_argument('--background',default='#000000')
    p.add_argument('--profile',choices=tuple(PROFILES),default='xhs')
    a=p.parse_args();compose(a.wallpapers,a.output,a.view,a.fit,a.background,a.profile)
