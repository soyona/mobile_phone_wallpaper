"""Render a neutral analytic contour or a Cycles scene directly at a catalog size."""
import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np
from PIL import Image
import workspace

SCRIPT = Path(__file__).resolve().parent
SIZES = json.loads((SCRIPT/'wallpaper-sizes.json').read_text('utf-8'))


def contour(size, radius, band, tilt):
    """Elliptic rim with subpixel coverage and a continuous interior falloff."""
    w,h = size
    pixels = np.zeros((h,w),np.uint8)
    x = np.arange(w,dtype=np.float64) + .5 - w/2
    r = min(w,h)*radius
    c,s = math.cos(math.radians(tilt)),math.sin(math.radians(tilt))
    for top in range(0,h,128):
        y = np.arange(top,min(top+128,h))[:,None] + .5 - h/2
        u,v = x*c+y*s, (-x*s+y*c)/.52
        length = np.hypot(u,v)
        d = r-length
        normal = np.hypot(u,v/.52)/np.maximum(length,1e-9)
        coverage = np.clip(.5+d/np.maximum(normal,1e-9),0,1)
        light = .06+.94*np.square(.5-.5*np.clip(v/r,-1,1))
        value = coverage*light*np.exp(-np.maximum(d,0)/(band*r))
        pixels[top:top+128] = np.rint(255*value).astype(np.uint8)
    return Image.fromarray(pixels).convert('RGB')


def cycles(size, args, tmp):
    local = SCRIPT.parent/'.runtime/blender-4.5.3-windows-x64/blender.exe'
    exe = args.blender or (local if local.is_file() else shutil.which('blender'))
    if not exe:
        raise ValueError('Supply --blender with the executable path')
    out = tmp/'frame.png'
    cmd = [exe,'--background','--factory-startup','--disable-autoexec']
    if args.scene:
        cmd.append(args.scene.resolve(strict=True))
    subprocess.run(cmd+['--python-exit-code','1','--python',SCRIPT/'static-cycles.py','--',
                        str(size[0]),str(size[1]),str(args.samples),str(out),
                        'scene' if args.scene else 'fixture'],check=True,cwd=tmp)
    with Image.open(out) as image:
        if image.size != size or image.mode != 'L':
            raise ValueError(f'Expected 8-bit gray {size}, got {image.mode} {image.size}')
        return image.convert('RGB')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('kind',choices=['contour','cycles'])
    p.add_argument('--target',choices=SIZES,required=True)
    p.add_argument('--delivery',required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--radius',type=float,default=.43)
    p.add_argument('--band',type=float,default=.08)
    p.add_argument('--tilt',type=float,default=-28)
    p.add_argument('--scene',type=Path)
    p.add_argument('--blender',type=Path)
    p.add_argument('--samples',type=int,default=16)
    a = p.parse_args()
    if a.delivery not in SIZES[a.target] or a.output.suffix.lower() != '.png':
        p.error('Invalid delivery or PNG path')
    if not (0<a.radius<=1 and 0<a.band<=1 and math.isfinite(a.tilt) and a.samples>0):
        p.error('Invalid rendering parameters')
    if a.scene and (a.kind != 'cycles' or a.scene.suffix.lower() != '.blend'):
        p.error('--scene requires cycles and a .blend file')
    if a.blender:
        a.blender = a.blender.resolve(strict=True)
    size = tuple(SIZES[a.target][a.delivery])
    dest = workspace.output(a.output,[a.scene] if a.scene else [])
    if dest.exists():
        p.error('Output already exists')
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        image = contour(size,a.radius,a.band,a.tilt) if a.kind=='contour' else cycles(size,a,Path(tmp))
        with image, dest.open('xb') as f:
            image.save(f,'PNG')
    print(f'{a.kind} | {size} | {dest} | visual review required')


if __name__ == '__main__':
    main()
