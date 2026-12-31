"""Optional native-scale Upscayl candidates beside a preserved baseline."""
import json
from pathlib import Path
import re
import subprocess
import tempfile
from PIL import Image, ImageOps, ImageChops

ROOT = Path(__file__).resolve().parents[1]


def route(source, size, mode):
    ratio = max(size[0]/source.width, size[1]/source.height)
    if mode == 'off' or ratio <= 1:
        return 0, 'baseline'
    if mode == 'auto' and ratio > 4:
        return 0, 'return-to-source'
    if mode == 'auto' and ratio < 1.5:
        return 0, 'optional'
    if source.mode not in ('RGB', 'L') or 'transparency' in source.info:
        return 0, 'manual-format'
    if source.mode == 'RGB':
        r, g, b = source.split()
        if ImageChops.difference(r,g).getbbox() or ImageChops.difference(r,b).getbbox():
            return 0, 'manual-color'
    return (2 if ratio <= 2 else 4), 'compare'


def model_for(scale):
    cfg = json.loads((ROOT/'.runtime/upscayl.local.json').read_text('utf-8-sig'))
    engine = Path(cfg['engine'])
    directory, name = (ROOT/'.runtime/sr2x/models','real-esrgan-2x') if scale == 2 else (
        Path(cfg['models']), cfg['model'])
    if not engine.is_absolute() or not engine.is_file() or not directory.is_absolute():
        raise ValueError('Invalid Upscayl location')
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]*-'+str(scale)+'x', name):
        raise ValueError('Invalid native model name')
    for ext in ('.bin','.param'):
        if not (directory/(name+ext)).is_file():
            raise FileNotFoundError(name+ext)
    return engine, directory, name, cfg['version']


def infer(source, size, scale, model, dest):
    engine, directory, name, _ = model
    with tempfile.TemporaryDirectory(prefix='static-sr-') as tmp:
        inp, out = Path(tmp)/'in.png', Path(tmp)/'out.png'
        w,h = source.size
        if (w+w%2)*(h+h%2)*scale**2 > Image.MAX_IMAGE_PIXELS:
            raise ValueError('Native intermediate exceeds safe size. Crop the source or use a smaller native model.')
        # The native 2x network needs even dimensions. Extend the last edge only.
        with source.convert('RGB') as rgb:
            with Image.new('RGB',(w+w%2,h+h%2)) as padded:
                padded.paste(rgb)
                if w%2:
                    padded.paste(rgb.crop((w-1,0,w,h)),(w,0))
                if h%2:
                    padded.paste(padded.crop((0,h-1,padded.width,h)),(0,h))
                padded.save(inp)
                expected = padded.width*scale, padded.height*scale
        proc = subprocess.run([engine,'-i',inp,'-o',out,'-m',directory,'-n',name,
            '-s',str(scale),'-z',str(scale),'-t','256','-f','png'],cwd=engine.parent,
            stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=1800)
        if proc.returncode or not out.is_file():
            raise ValueError(proc.stdout[-500:].decode(errors='replace'))
        with Image.open(out) as raw:
            if raw.format != 'PNG' or raw.size != expected:
                raise ValueError(f'Unexpected AI output {raw.size}, expected {expected}')
            gray = raw.convert('L')
        if gray.size != (w*scale,h*scale):
            gray = gray.crop((0,0,w*scale,h*scale))
        with gray, ImageOps.fit(gray,size,Image.Resampling.LANCZOS) as fit:
            with fit.convert(source.mode) as result:
                result.save(dest,icc_profile=source.info.get('icc_profile'))


def compare(base, ai, points):
    with Image.open(base) as left, Image.open(ai) as right:
        if left.size != right.size:
            raise ValueError('Comparison size mismatch')
        w,h = left.size
        for i,(x,y) in enumerate(points,1):
            if not (0 <= x < w and 0 <= y < h):
                raise ValueError('Detail outside target')
            n = min(512,w,h)
            a,b = min(max(x-n//2,0),w-n),min(max(y-n//2,0),h-n)
            with Image.new('RGB',(2*n,n)) as pair:
                for j,image in enumerate((left,right)):
                    pair.paste(image.crop((a,b,a+n,b+n)),(j*n,0))
                pair.save(ai.parent/f'compare-{i}.png',icc_profile=left.info.get('icc_profile'))


def build(source, base, size, mode, points):
    scale, status = route(source,size,mode)
    print(f'HD {status} | scale={max(size[0]/source.width,size[1]/source.height):.3f}')
    if not scale:
        if mode == 'required' and status != 'baseline':
            raise ValueError(f'Cannot compare {status} source automatically')
        return
    w,h = size
    points = points or [(w//2,h//2),(w//3,h//3),(2*w//3,2*h//3)]
    folder = Path(tempfile.mkdtemp(prefix=base.stem+'-hd-',dir=base.parent))
    data = dict(source_size=source.size,target=size,baseline=base.name,status='pending',
                ratio=max(size[0]/source.width,size[1]/source.height),points=points)
    ai = folder/'ai.png'
    try:
        try:
            model = model_for(scale)
        except FileNotFoundError:
            if scale != 2 or source.width*source.height*16 > Image.MAX_IMAGE_PIXELS:
                raise
            scale = 4
            model = model_for(scale)
        data.update(model=model[2],version=model[3],native=scale)
        infer(source,size,scale,model,ai)
        compare(base,ai,points)
        data['status'] = 'review-required'
    except (OSError,ValueError,KeyError,TypeError,subprocess.TimeoutExpired) as exc:
        data.update(status='unavailable',error=str(exc))
        print(f'HD unavailable: {exc} | baseline retained, manual review required')
        if mode == 'required':
            raise
    finally:
        (folder/'run.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf-8')
        print(f'HD report: {folder}')
