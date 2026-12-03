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
p.add_argument('--colors-only',action='store_true',help='Validate all color assets and render a publication contact sheet')
p.add_argument('--quarter-only',action='store_true',help='Validate all perspective three-quarter views, shared masks and projected texture')
p.add_argument('--front-reference',type=Path)
p.add_argument('--sample-directory',type=Path,default=root/'previews')
args=p.parse_args()
W,H=m.W,m.H;S=m.S;views=m.VIEWS
QUARTER_VIEWS=('three-quarter','three-quarter-mirror','three-quarter-upright-right','three-quarter-upright-left', 'three-quarter-low-left')

if args.quarter_only:
    import tempfile
    pub=m.load_module('studio_publication','compose-publication.py')
    sw,sh=m.DISPLAY
    points=np.array([[0,0],[sw,0],[sw,sh],[0,sh]],dtype=float)
    samples=np.array([[130,180],[sw-130,180],[710,1583],[130,sh-180]],dtype=float)
    source=m.fit_texture(args.wallpapers[0],'cover')
    for key in QUARTER_VIEWS:
        v=views[key]; assert v['mapping']=='perspective' and v['cameraDistance']>0
        r=m.rotation(v); d=v['cameraDistance']; eye=v.get('cameraY',0); scale=v['scale']
        def direct(uv):
            local=np.column_stack((uv[:,0]+S['x']-W/2,uv[:,1]+S['y']-H/2,np.full(len(uv),v['screenPlaneZ'])))
            cam=local@r.T
            return (cam[:,:2]-[0,eye])*scale*d/(d-cam[:,2,None])+[W/2,H/2+eye*scale]
        corners=direct(points); length=np.linalg.norm(np.roll(corners,-1,axis=0)-corners,axis=1)
        assert 1.05 < max(length[1],length[3])/min(length[1],length[3]) < 1.15
        if 'upright' in key:
            assert np.isclose(length[0],length[2])
            assert np.max(np.abs(corners[[2,3],0]-corners[[1,0],0]))/max(length[1],length[3]) < .03
        else:
            assert 1.02 < max(length[0],length[2])/min(length[0],length[2]) < 1.10
        assert (length[1]>length[3]) == (key in ('three-quarter','three-quarter-upright-right')), 'Near and far sides reversed'
        if key == 'three-quarter-low-left':
            bottom_center = r @ np.array([0, m.D['body']['height'] / 2, 0])
            assert np.dot(r[:, 1], np.array([0, eye, d]) - bottom_center) > 0, 'Camera cannot see the bottom face'
        inv=np.linalg.inv(m.projection_matrix(v)); q=direct(samples)
        back=np.column_stack((q,np.ones(len(q))))@inv.T
        assert np.allclose(back[:,:2]/back[:,2,None],samples,atol=1e-6)
        mask=np.asarray(Image.open(root/v['mask']).convert('L'))
        base=np.asarray(Image.open(m.bezel_path(v)).convert('RGBA'))
        bbox=Image.fromarray(np.maximum(base[:,:,3],mask)).getbbox()
        assert bbox and 0<bbox[0]<bbox[2]<W and 0<bbox[1]<bbox[3]<H
        for x,y in q: assert mask[round(y),round(x)]==255
        camera=np.array([[S['camera']['cx']-S['x'],S['camera']['cy']-S['y']]])
        x,y=direct(camera)[0]; assert mask[round(y),round(x)]==0 and base[round(y),round(x),3]==255
        inside=(mask==255)&(base[:,:,3]==0)
        for color in m.COLORS:
            frame=np.asarray(Image.open(m.bezel_path(v,color)).convert('RGBA'))
            assert np.array_equal(frame[:,:,3],base[:,:,3]), (key,color,'silhouette mismatch')
            for mode in ('wallpaper','lockscreen'):
                screen_options = {"screen_mode": mode}
                m.lockscreen.capture_datetime(screen_options)
                expected=np.asarray(m.project_texture(m.lockscreen.apply(source,**screen_options),v))
                actual=np.asarray(m.layer(args.wallpapers[0],key,'cover',color=color,**screen_options))
                assert np.array_equal(actual[inside,:3],expected[inside]),(key,color,mode,'texture mismatch')
                assert np.array_equal(actual[frame[:,:,3]==255,:3],frame[frame[:,:,3]==255,:3])
            print(f'PASS: {key}/{color}: shared geometry, wallpaper and lockscreen mapping')
        print(f'PASS: {key}: right/left={length[1]/length[3]:.4f}, top/bottom={length[0]/length[2]:.4f}, camera occluded, body fully in canvas')
    with tempfile.TemporaryDirectory() as tmp:
        for key in QUARTER_VIEWS:
            for profile,size in pub.PROFILES.items():
                out=Path(tmp)/f'{key}-{profile}.png'
                pub.compose(args.wallpapers[:1],out,key,profile=profile,screen_mode='lockscreen')
                with Image.open(out) as im:assert im.size==size and im.mode=='RGB'
    print('PASS: all three-quarter views, four colors, wallpaper/lockscreen and all publication profiles')
    sys.exit(0)

if args.colors_only:
    import tempfile
    from PIL import ImageDraw, ImageFont, ImageFilter
    pub=m.load_module('studio_publication','compose-publication.py')
    lighting_qa=m.load_module('studio_lighting_qa','verify-lighting.py')
    lighting_qa.run(args.sample_directory)
    for wallpaper in args.wallpapers:
        with Image.open(wallpaper) as im:assert im.size==(W,H) and im.mode=='RGB'
    for key in ('front','three-quarter','three-quarter-mirror','three-quarter-upright-right','three-quarter-upright-left','three-quarter-low-left','fan-left','fan-right','flat','flat-right'):
        view=views[key]
        with Image.open(m.bezel_path(view)) as image:
            silver=np.asarray(image.convert('RGBA'))
        with Image.open(root/view['mask']) as image:
            mask=np.asarray(image.convert('L'))
        assert silver.shape==(H,W,4) and mask.shape==(H,W)
        assert mask.max()==255 and mask.min()==0
        bbox=Image.fromarray(np.maximum(mask,silver[:,:,3])).getbbox()
        assert bbox and 0<bbox[0]<bbox[2]<W and 0<bbox[1]<bbox[3]<H
        for color in m.COLORS[1:]:
            with Image.open(m.bezel_path(view,color)) as image:
                assert image.mode=='RGBA' and image.size==(W,H)
                actual=np.asarray(image)
            assert np.array_equal(actual[:,:,3],silver[:,:,3]), (key,color,'geometry')
            assert not np.array_equal(actual,silver), (key,color,'material unchanged')
            # Shared lens/glass and projected texture remain independent of metal color.
            if key=='front':
                cx,cy=S['camera']['cx'],S['camera']['cy']
                assert np.array_equal(actual[cy,cx],silver[cy,cx]), (color,'lens changed')
        print(f'PASS: {key}: four colors share identical silhouette and screen mask')
    rim_x=int(m.D['body']['x']); rim_y=H//2
    palette={}
    for color in m.COLORS:
        with Image.open(m.bezel_path(views['front'],color)) as im:
            palette[color]=np.asarray(im)[rim_y-60:rim_y+60,rim_x:rim_x+22,:3].mean(axis=(0,1))
    assert palette['black'].mean()<palette['silver'].mean()*.55
    assert palette['glacier'][2]>palette['glacier'][0]+10
    assert palette['burgundy'][0]>palette['burgundy'][2]+20
    print('PASS: grayscale black, cool Glacier and warm Burgundy metal tones')
    bands = m.D['sideAssembly']['antennaBands']
    body = m.D['body']
    # Sample across the metal face at both sides and both heights in the front view.
    for color in m.COLORS:
        with Image.open(m.bezel_path(views['front'],color)) as image:
            for offset in bands['offsets']:
                center = round(body['y'] + offset + bands['height']/2)
                for edge in (rim_x+4, round(body['x']+body['width'])-20):
                    strip = np.asarray(image.crop((edge,center-25,edge+16,center+25)).convert('L'))
                    surrounding = (strip[:10].mean() + strip[-10:].mean())/2
                    assert surrounding - strip[20:30].mean() > 5, (color,offset,edge,'front antenna band lost')
    print('PASS: both antenna bands visible on both edges of the front view, all colors')
    args.sample_directory.mkdir(parents=True,exist_ok=True)
    # Inspect actual native-resolution corner and rail crops, never resynthesized art.
    detail=Image.new('RGB',(4*450,916),'#111317')
    labels=ImageDraw.Draw(detail); heading=ImageFont.load_default(size=23); small=ImageFont.load_default(size=15)
    labels.text((15,12),'STUDIO-01 | METAL SURFACE / NATIVE 4K ASSET CROPS',font=heading,fill='white')
    for i,color in enumerate(m.COLORS):
        path=m.bezel_path(views['fan-left'],color)
        with Image.open(path) as im:
            corner=im.crop((400,285,850,985))
            strip=im.crop((440,2100,510,2350))
            assert np.asarray(strip)[:,:,3].min()==255
            gray=strip.convert('L')
            raw=np.asarray(gray,dtype=np.float32)
            smooth=np.asarray(gray.filter(ImageFilter.GaussianBlur(1.8)),dtype=np.float32)
            grain=float(np.std(raw-smooth))
            assert .5 < grain < 5.0, (color,'micrograin out of range',grain)
            print(f'PASS: {color} native rail micrograin RMS {grain:.2f} levels')
            x=i*450
            labels.text((x+14,48),color.upper(),font=heading,fill='white')
            detail.paste(corner,(x,82),corner)
            patch=strip.crop((0,70,70,130)).resize((140,120),Image.Resampling.NEAREST)
            detail.paste(patch,(x+18,790),patch)
            labels.text((x+170,806),'Rail texture / 2x',font=small,fill='white')
    detail.save(args.sample_directory/'material-details.png')
    names=('front', *QUARTER_VIEWS, 'multi-device', 'flat-left', 'flat-right', 'handheld')
    tw,th=270,360
    grid=Image.new('RGB',(len(names)*tw,len(m.COLORS)*(th+34)+28),'#23262b')
    draw=ImageDraw.Draw(grid)
    font=ImageFont.load_default(size=16)
    for n,key in enumerate(names):draw.text((n*tw+10,8),key,fill='white',font=font)
    args.sample_directory.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='studio-colors-') as tmp:
        tmp=Path(tmp)
        for row,color in enumerate(m.COLORS):
            y=28+row*(th+34)
            draw.text((10,y+8),color.upper(),fill='white',font=font)
            for col,key in enumerate(names):
                paths=args.wallpapers if key=='multi-device' else args.wallpapers[:1]
                dest=tmp/f'{color}-{key}.png'
                pub.compose(paths,dest,key,color=color)
                with Image.open(dest) as im:
                    assert im.size==(1080,1440) and im.mode=='RGB' and im.format=='PNG'
                    grid.paste(im.resize((tw,th),Image.Resampling.LANCZOS),(col*tw,y+34))
            print(f'PASS: {color}: all {len(names)} XHS scenes')
        mixed=args.sample_directory/'xhs-mixed-colors.png'
        pub.compose(args.wallpapers,mixed,'multi-device',colors=['silver','black','burgundy'])
        with Image.open(mixed) as im:
            assert im.size==(1080,1440) and im.mode=='RGB'
            actual_mixed=np.asarray(im)
        expected_mixed=Image.new('RGBA',(2160,2880),'#000000')
        expected_colors={0:'silver',1:'black',2:'burgundy'}
        for slot in views['multi-device']['layers']:
            index=slot['input']; factor=slot['scale']
            part=m.layer(args.wallpapers[index],slot['view'],'cover',slot.get('textureCentering',(.5,.5)),expected_colors[index])
            w,h=round(W*factor),round(H*factor)
            part=part.resize((w,h),Image.Resampling.LANCZOS)
            x,y=slot['center']
            expected_mixed.alpha_composite(part,(round(x-w/2),round(y-h/2+(2880-H)/2)))
        expected_mixed=expected_mixed.convert('RGB').resize((1080,1440),Image.Resampling.LANCZOS)
        assert np.array_equal(actual_mixed,np.asarray(expected_mixed)), 'Mixed-color input order or layer mismatch'
        print('PASS: mixed color slots: center Silver, left Black, right Burgundy')
        implicit,explicit=tmp/'default.png',tmp/'silver.png'
        pub.compose(args.wallpapers[:1],implicit)
        pub.compose(args.wallpapers[:1],explicit,color='silver')
        assert implicit.read_bytes()==explicit.read_bytes(), 'Default Silver changed'
        # Master front and projected angled wallpaper pixels remain identical in the opaque screen interior.
        for key in ('front','three-quarter'):
            masks=np.asarray(Image.open(root/views[key]['mask']).convert('L'))
            frame=np.asarray(Image.open(m.bezel_path(views[key])).convert('RGBA'))
            inside=(masks==255)&(frame[:,:,3]==0)
            expected=np.asarray(m.project_texture(m.fit_texture(args.wallpapers[0],'cover'),views[key]))
            for color in m.COLORS:
                result=tmp/f'master-{key}-{color}.png'
                pub.compose(args.wallpapers[:1],result,key,profile='master-9x16',color=color)
                with Image.open(result) as im:
                    assert im.size==(W,H)
                    assert np.array_equal(np.asarray(im)[inside],expected[inside]), (color,key,'wallpaper changed')
        for profile,size in [('master-3x4',(2160,2880)),('master-9x16',(2160,3840))]:
            result=tmp/f'mixed-{profile}.png'
            pub.compose(args.wallpapers,result,'multi-device',profile=profile,colors=['silver','black','burgundy'])
            with Image.open(result) as im:assert im.size==size and im.mode=='RGB'
        for invalid in (['silver','bad','black'],['black','silver']):
            try:m.resolve_colors('silver',invalid,3)
            except ValueError:pass
            else:raise AssertionError('Invalid colors accepted')
    grid.save(args.sample_directory/'color-scenes.png')
    print('PASS: all bezel assets and XHS scenes, mixed colors, default Silver, 4K screen pixels, invalid-color rejection')
    sys.exit(0)

assert views['flat-left']==views['flat'], 'flat must remain compatible with flat-left'
assert views['flat-right']['rotation']==[views['flat']['rotation'][0],views['flat']['rotation'][1],-views['flat']['rotation'][2]]
for src in args.wallpapers:
    with Image.open(src) as im:assert im.size==(W,H) and im.mode=='RGB'
for key in ['front','three-quarter','multi-device','flat','flat-right','handheld']:
    with Image.open(args.sample_directory/f'scene-{key}.png') as im:
        assert im.size==(W,H) and im.mode=='RGB' and im.format=='PNG'
if args.front_reference:
    assert (args.sample_directory/'scene-front.png').read_bytes()==args.front_reference.read_bytes()
    print('PASS: front output bit-identical to accepted production reference')
for key in ('three-quarter','three-quarter-mirror','three-quarter-upright-right','three-quarter-upright-left','three-quarter-low-left','fan-left','fan-right','flat','flat-right'):
    view=views[key]
    f=np.asarray(Image.open(root/view['bezel']).convert('RGBA'))
    mask=np.asarray(Image.open(root/view['mask']).convert('L'))
    assert f.shape==(H,W,4) and mask.shape==(H,W)
    assert mask.max()==255 and mask.min()==0
    bbox=Image.fromarray(np.maximum(mask,f[:,:,3])).getbbox()
    assert bbox and 0<bbox[0]<bbox[2]<W and 0<bbox[1]<bbox[3]<H, 'Device clipped by canvas'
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
    if key in ('three-quarter','flat','flat-right'):
        out=np.asarray(Image.open(args.sample_directory/f'scene-{key}.png'))
        expected=np.asarray(m.project_texture(m.fit_texture(args.wallpapers[0],'cover'),view))
        inside=(mask==255)&(f[:,:,3]==0);outside=(mask==0)&(f[:,:,3]==0)
        assert np.array_equal(out[inside],expected[inside])
        assert np.array_equal(out[f[:,:,3]==255],f[f[:,:,3]==255,:3])
        assert not out[outside].any()
    print(f'PASS: {key}: projected coordinates, round screen mask, occluded lens, valid screen center')
# Handheld: validate the independent foreground grip and preserved device pixels.
v=views['handheld']; device=m.handheld_device(args.wallpapers[0],v,'cover')
with Image.open(root/v['handOverlay']) as im:
    hand=im.convert('RGBA'); assert hand.size==(W,H)
with Image.open(root/v['handUnderlay']) as im:
    under=im.convert('RGBA'); assert under.size==(W,H)
alpha=np.asarray(hand)[:,:,3]; d=np.asarray(device)
for asset in (hand,under):
    rgba=np.asarray(asset,dtype=np.int16)
    assert not ((rgba[:,:,3]>32)&(rgba[:,:,1]>rgba[:,:,0]+8)).any(), 'Green-key edge contamination'
# The front layer contains just the grip, never the old slab's bottom edge.
assert alpha[round(v['deviceOffset'][1]+(S['y']+S['height'])*v['deviceScale'])-12:].max()==0, 'Foreground residue at lower phone rail'
assert under.getchannel('A').getbbox()[3]==H, 'Wrist must exit bottom edge'
assert ((alpha>128)&(d[:,:,3]>128)).any(), 'Grip does not overlap phone'
scale=v['deviceScale']; display=Image.new('L',(W,H))
with Image.open(root/views[v['deviceView']]['mask']) as im:
    display.paste(im.convert('L').resize((round(W*scale),round(H*scale)),Image.Resampling.LANCZOS),tuple(v['deviceOffset']))
mask=np.asarray(display).astype(np.float32)
visibility=1-float((mask*(alpha.astype(np.float32)/255)).sum()/mask.sum())
assert visibility>=.95, f'Hand obscures too much screen: {visibility:.2%} visible'
assert alpha[:round(v['deviceOffset'][1]+(S['y']+S['height']/2)*scale)].max()==0, 'Upper screen obscured'
actual=np.asarray(Image.open(args.sample_directory/'scene-handheld.png'))
unchanged=(d[:,:,3]==255)&(alpha==0)
assert np.array_equal(actual[unchanged],d[unchanged,:3]), 'Visible device recolored or redrawn'
stack=Image.alpha_composite(Image.alpha_composite(under,device),hand)
expected=Image.alpha_composite(Image.new('RGBA',(W,H),'#000000'),stack)
assert np.array_equal(actual,np.asarray(expected.convert('RGB'))), 'Handheld layer order mismatch'
with Image.open(args.sample_directory/'xhs-handheld.png') as im:
    assert im.size==(1080,1440) and im.mode=='RGB' and im.format=='PNG'
    assert np.asarray(im)[-1].any(), 'Wrist does not reach publication bottom edge'
print(f'PASS: handheld: {visibility:.1%} visible display, original phone intact, grip overlap and wrist framing')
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
print('PASS: six scene outputs (2160x3840 RGB PNG), mapping, device visibility, and layer order')
