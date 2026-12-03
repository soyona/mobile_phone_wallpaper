"""Verify every native bezel on black and measure projected metal samples.
Diagnostic thresholds are internal production criteria, not Apple specifications.
"""
import argparse, importlib.util, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parent.parent
spec=importlib.util.spec_from_file_location('scene',ROOT/'source/compose-scenes.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
VIEWS = (
    'front', 'three-quarter', 'three-quarter-mirror',
    'three-quarter-upright-right', 'three-quarter-upright-left',
    'three-quarter-low-left', 'fan-left', 'fan-right', 'flat', 'flat-right',
)

def erode(a,n):
    out=a.copy()
    for dx,dy in [(n,0),(-n,0),(0,n),(0,-n),(n,n),(n,-n),(-n,n),(-n,-n)]:
        out&=np.roll(a,(dy,dx),axis=(0,1))
    return out

def project(view,point):
    a=m.rotation(view)@np.array(point);sc=view['scale'];ctr=np.array([m.W/2,m.H/2])
    if view['mapping']=='perspective':
        eye=view.get('cameraY',0)
        return np.rint(ctr+np.array([0,eye*sc])+(a[:2]-np.array([0,eye]))*sc*view['cameraDistance']/(view['cameraDistance']-a[2])).astype(int)
    return np.rint(ctr+a[:2]*sc).astype(int)

def samples(im,key,view):
    B=m.D['body']
    if key=='front':
        points=[(-B['width']/2+11,y,32) for y in (-700,0,700)]
        crops=[im.crop((x-3,y-40,x+4,y+41)) for x,y in (project(view,pt) for pt in points)]
    else:
        if key.startswith('flat'):
            # Measure uninterrupted metal behind the new aperture row.
            points=[(x,B['height']/2,-103) for x in (-410,0,410)]
        else:
            side=np.sign(m.rotation(view)[2,0])
            points=[(side*B['width']/2,y,-65) for y in (-200,400,950)]
        rad=6 if key.startswith('flat') else 10
        crops=[im.crop((x-rad,y-rad,x+rad+1,y+rad+1)) for x,y in (project(view,pt) for pt in points)]
    valid=[]
    for crop in crops:
        if np.asarray(crop)[:,:,3].min()<250:continue
        gray=crop.convert('L');a=np.asarray(gray,np.float32)
        if key=='front':
            # Vertical difference isolates grain from the steep horizontal rim gradient.
            rms=float(np.std(a[2:]-a[:-2])/np.sqrt(2))
        else:
            rms=float(np.std(a-np.asarray(gray.filter(ImageFilter.GaussianBlur(1.5)),np.float32)))
        valid.append((float(a.mean()),rms,crop))
    assert len(valid)==3,(key,'sample outside opaque metal')
    return valid

def run(output,report_only=False):
    output.mkdir(parents=True,exist_ok=True)
    font=ImageFont.load_default(size=14)
    w,h=240,340
    sheet=Image.new('RGB',(w*len(VIEWS),h*len(m.COLORS)+44),'#15171a');draw=ImageDraw.Draw(sheet)
    failures=[]
    def check(ok,reason):
        if not ok:failures.append(reason)
    for i,key in enumerate(VIEWS):
        view=m.VIEWS[key];draw.text((i*w+8,9),key,fill='white',font=font)
        with Image.open(ROOT/view['mask']) as im:mask=np.asarray(im.convert('L'))
        with Image.open(m.bezel_path(view)) as im:alpha=np.asarray(im.getchannel('A'))
        body=np.maximum(alpha,mask)>127
        band=erode(body,3)&~erode(body,12)&(alpha>=250)
        bbox=Image.fromarray(body.astype('uint8')*255).getbbox()
        for j,color in enumerate(m.COLORS):
            with Image.open(m.bezel_path(view,color)) as img:
                im=img.convert('RGBA')
            assert np.array_equal(np.asarray(im.getchannel('A')),alpha)
            val=np.asarray(im.convert('L'))[band]
            dark=float(np.mean(val<24)*100)
            p50=float(np.median(val))
            patches=samples(im,key,view)
            mean=float(np.mean([p[0] for p in patches]))
            rms=float(np.mean([p[1] for p in patches]))
            spread=float(np.ptp([p[0] for p in patches]))
            # Check native geometry and the actual rendered color, not a synthetic swatch.
            check(dark<({'black':35,'burgundy':35}.get(color,27)),f'{key}/{color}: dark contour {dark:.1f}%')
            low,high={'black':(37,135),'burgundy':(40,170),'silver':(90,230),'glacier':(80,225)}[color]
            check(low<mean<high,f'{key}/{color}: rail mean {mean:.1f}')
            check(rms<14,f'{key}/{color}: grain {rms:.2f}')
            if key.startswith('flat'):
                check(spread>=7,f'{key}/{color}: flat reflection spread {spread:.1f}')
            # Recreate proportional black-background display at 1080 x 1440.
            canvas=Image.new('RGB',(1080,1440),'#000000')
            crop=im.crop(bbox);crop.thumbnail((994,1296),Image.Resampling.LANCZOS)
            canvas.paste(crop,((1080-crop.width)//2,(1440-crop.height)//2),crop)
            # The black background image must retain visible perimeter pixels at delivery size.
            thumb=np.asarray(canvas.convert('L'))
            check(np.count_nonzero(thumb>=35)>2000,f'{key}/{color}: delivery-size outline too weak')
            x=i*w;y=44+j*h;tile=Image.new('RGB',(w-4,h-38),'#000000')
            crop=im.crop(bbox);crop.thumbnail((w-12,h-86),Image.Resampling.LANCZOS)
            tile.paste(crop,((tile.width-crop.width)//2,4),crop)
            patch=patches[1][2].resize((48,48),Image.Resampling.NEAREST)
            tile.paste(patch,(6,tile.height-54),patch);sheet.paste(tile,(x+2,y+25))
            draw.text((x+8,y+3),f'{color.upper()} | dark {dark:.0f}%',fill='white',font=font)
            draw.text((x+62,y+h-59),f'Y{mean:.0f}  grain {rms:.1f}',fill='white',font=font)
            print(f'{key}/{color}: contour dark={dark:.1f}% p50={p50:.0f} rail={mean:.1f} grain={rms:.2f} spatial spread={spread:.1f}',flush=True)
    sheet.save(output/'lighting-audit.png')
    v=m.VIEWS['flat-right'];x,y=project(v,(0,m.D['body']['height']/2,-65))
    detail=Image.new('RGB',(1600,300),'#15171a');draw=ImageDraw.Draw(detail);font=ImageFont.load_default(size=18)
    for i,color in enumerate(m.COLORS):
        with Image.open(m.bezel_path(v,color)) as im:
            patch=im.crop((x-190,y-115,x+190,y+115)).convert('RGBA')
        detail.paste(patch,(i*400+10,45),patch)
        draw.text((i*400+10,12),color.upper()+' / 1:1 native 4K crop',fill='white',font=font)
    detail.save(output/'flat-right-material-audit.png')
    for issue in failures: print('FAIL:',issue)
    if failures and not report_only:raise AssertionError(f'{len(failures)} lighting quality checks failed')
    print(f'{len(VIEWS)*len(m.COLORS)} lighting assets inspected; {len(failures)} diagnostic failures.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,default=ROOT/'previews')
    p.add_argument('--report-only',action='store_true')
    a=p.parse_args();run(a.output,a.report_only)
