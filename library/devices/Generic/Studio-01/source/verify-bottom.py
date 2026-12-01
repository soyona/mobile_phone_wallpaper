"""Render bottom structure from the unified model and check cavity coverage."""
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT=Path(__file__).resolve().parent.parent
spec=spec_from_file_location('studio_render', ROOT/'source/render-3d.py')
R=module_from_spec(spec); spec.loader.exec_module(R)
mesh=R.create_mesh()
cfg=R.D['bottomAssembly']
y=R.B['height']/2
z=cfg['depthCenter']
v=np.asarray(mesh.v)
assert len(cfg['grille']['centers'])==10 and len(cfg['screws']['centers'])==2
assert any(mat=='port_tongue' for *_,mat in mesh.f)
assert any(mat=='screw_head' for *_,mat in mesh.f)
assert any(mat=='port_floor' for *_,mat in mesh.f)
assert np.all(v[:,1]<=y+1e-6), 'Bottom components protrude from the body'

# Direct bottom view checks the cavity is dark, opaque, and separate from metal.
# A recessed opening is not a transparent cutout in the composite.
original=R.shade
def detail(color,rx,ry,background):
    R.select_material(color)
    rot=R.angle_matrix(rx,ry)
    rig=R.studio_rig('bottom-detail',rot)
    R.shade=lambda p,n,d,m:original(p,n,d,m,rig=rig)
    try:
        raw=R.render(mesh,1680,450,1.0,rot,focus=(0,y,z))
    finally:
        R.shade=original
    image=Image.fromarray(raw)
    bg=Image.new('RGBA',image.size,background)
    bg.alpha_composite(image)
    return bg.convert('RGB'),raw

colors=tuple(R.MATERIALS)
sheet=Image.new('RGB',(1680,4*330+2*355+94),'#18191c')
draw=ImageDraw.Draw(sheet)
draw.text((24,12),'STUDIO-01 | BOTTOM ASSEMBLY | ORIGINAL 3D GEOMETRY',fill='white',font_size=24)
row=46
for color in colors:
    image, raw=detail(color,90,0,'#000000')
    for x in cfg['grille']['centers']:
        px=840+x
        assert raw[225,px,3]==255, f'{color}: transparent grille cavity'
        hole=raw[225,px,:3].mean()
        rail=raw[225+31,px,:3].mean()
        assert hole<rail, f'{color}: grille not visibly recessed at {x}'
    assert raw[225+18,840,3]==255
    assert raw[225+18,840,:3].mean()<raw[225+46,840,:3].mean(), 'USB cavity lacks contrast'
    # The aperture must extend into both rounded ends, beyond the tongue.
    for dx in (-80,80):
        assert raw[225+12,840+dx,:3].mean()<raw[225+46,840+dx,:3].mean(), 'USB aperture clipped'
    sheet.paste(image.crop((0,60,1680,365)),(0,row+24))
    draw.text((24,row),color.upper()+' / direct bottom / dark background',fill='white',font_size=19)
    row+=330
    print(f'PASS: {color}: ten grille cavities and full-width USB opening',flush=True)
for rx,ry,label in [(76,-18,'LEFT OBLIQUE'),(76,18,'RIGHT OBLIQUE')]:
    image,_=detail('silver',rx,ry,'#d6d8da')
    sheet.paste(image.crop((0,55,1680,385)),(0,row+24))
    draw.text((24,row),label+' / silver / light background',fill='white',font_size=19)
    row+=355
sheet.save(ROOT/'previews/bottom-detail.png')
print('PASS: 10 grille cavities, USB cavity and tongue, screw geometry, four colors, oblique bottom views')
