"""Scene QA: actual 4K files, screen/camera mapping, layer order and visibility."""
import argparse, importlib.util
from pathlib import Path
import sys
sys.dont_write_bytecode=True
import numpy as np
from PIL import Image

root=Path(__file__).resolve().parent.parent
spec=importlib.util.spec_from_file_location('scenes',root/'source/compose-scenes.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
p=argparse.ArgumentParser()
p.add_argument('wallpapers',nargs=3,type=Path)
p.add_argument('--front-reference',type=Path)
p.add_argument('--sample-directory',type=Path,default=root/'previews')
args=p.parse_args()
W,H=m.W,m.H;S=m.S;views=m.VIEWS
for src in args.wallpapers:
    with Image.open(src) as im:assert im.size==(W,H) and im.mode=='RGB'
for key in ['front','three-quarter','multi-device']:
    with Image.open(args.sample_directory/f'scene-{key}.png') as im:
        assert im.size==(W,H) and im.mode=='RGB' and im.format=='PNG'
if args.front_reference:
    assert (args.sample_directory/'scene-front.png').read_bytes()==args.front_reference.read_bytes()
    print('PASS: front output bit-identical to accepted production reference')
for key in ('three-quarter','three-quarter-mirror','fan-left','fan-right'):
    view=views[key]
    f=np.asarray(Image.open(root/view['bezel']).convert('RGBA'))
    mask=np.asarray(Image.open(root/view['mask']).convert('L'))
    assert f.shape==(H,W,4) and mask.shape==(H,W)
    assert mask.max()==255 and mask.min()==0
    rot=m.rotation(view);scale=view['scale']
    def project(x,y,z=33):
        a=rot@np.array([x-W/2,y-H/2,z])
        if view['mapping']=='perspective':
            eye=view.get('cameraY',0)
            return np.array([W/2,H/2+eye*scale])+(a[:2]-np.array([0,eye]))*scale*view['cameraDistance']/(view['cameraDistance']-a[2])
        return np.array([W/2,H/2])+a[:2]*scale
    x,y=project(S['camera']['cx'],S['camera']['cy'])
    assert mask[round(y),round(x)]==0 and f[round(y),round(x),3]==255, 'Camera not occluded'
    x,y=project(S['x']+S['width']/2,S['y']+S['height']/2)
    assert mask[round(y),round(x)]==255 and f[round(y),round(x),3]==0, 'Screen center invalid'
    inv=m.perspective_inverse(view) if view['mapping']=='perspective' else m.inverse_projection(view)
    for sx,sy in [(130,180),(S['width']-130,180),(710,1583),(130,S['height']-180)]:
        x,y=project(S['x']+sx,S['y']+sy)
        den=inv[6]*x+inv[7]*y+1 if view['mapping']=='perspective' else 1
        u=(inv[0]*x+inv[1]*y+inv[2])/den;v=(inv[3]*x+inv[4]*y+inv[5])/den
        assert np.allclose((u,v),(sx,sy),atol=1e-5)
        assert mask[round(y),round(x)]==255
    if key=='three-quarter':
        out=np.asarray(Image.open(args.sample_directory/'scene-three-quarter.png'))
        expected=np.asarray(m.project_texture(m.fit_texture(args.wallpapers[0],'cover'),view))
        inside=(mask==255)&(f[:,:,3]==0);outside=(mask==0)&(f[:,:,3]==0)
        assert np.array_equal(out[inside],expected[inside])
        assert np.array_equal(out[f[:,:,3]==255],f[f[:,:,3]==255,:3])
        assert not out[outside].any()
    print(f'PASS: {key}: projected coordinates, round screen mask, occluded lens, valid screen center')
# Validate independent visible mask coverage for the composed scene, back to front.
slots=views['multi-device']['layers']
actual=np.asarray(Image.open(args.sample_directory/'scene-multi-device.png'))
canvas=Image.new('RGBA',(W,H),'#000000')
placed=[]
for slot in slots:
    v=views[slot['view']];sc=slot['scale'];w,h=round(W*sc),round(H*sc)
    x,y=round(slot['center'][0]-w/2),round(slot['center'][1]-h/2)
    layer=m.layer(args.wallpapers[slot['input']],slot['view'],'cover',slot.get('textureCentering',(.5,.5))).resize((w,h),Image.Resampling.LANCZOS)
    bbox=layer.getbbox();assert bbox and 0<=x+bbox[0] and x+bbox[2]<=W and 0<=y+bbox[1] and y+bbox[3]<=H
    canvas.alpha_composite(layer,(x,y))
    alpha=Image.new('L',(W,H));alpha.paste(layer.getchannel('A'),(x,y))
    q=Image.new('L',(W,H));q.paste(Image.open(root/v['mask']).convert('L').resize((w,h),Image.Resampling.LANCZOS),(x,y))
    placed.append((np.asarray(alpha),np.asarray(q),slot['input']))
assert np.array_equal(actual,np.asarray(canvas.convert('RGB')))
coverage=np.ones((H,W),np.float32)
for alpha,display,index in reversed(placed):
    frac=float((display*coverage).sum()/display.sum())
    assert frac>=.75,f'Wallpaper {index} overly occluded: {frac:.2%}'
    print(f'PASS: multi-device input {index+1}: {frac:.1%} visible screen area, body fully on canvas')
    coverage*=1-alpha.astype(np.float32)/255
print('PASS: three scene outputs (2160x3840 RGB PNG), mapping, device visibility, and layer order')
