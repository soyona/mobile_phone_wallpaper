"""Reusable Studio-01 scene assets and wallpaper composition.

Build reusable 3D-projected RGBA/visible screen assets; use a mathematically
matched inverse projection to texture them. All colors reuse the original model and screen geometry; the accepted
screen masks and silhouette remain unchanged.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import sys
import os, tempfile, time
sys.dont_write_bytecode=True
import numpy as np
from PIL import Image, ImageChops, ImageFilter, ImageOps
from canvas_background import BACKGROUND_HELP, create_canvas
import lockscreen

ROOT=Path(__file__).resolve().parent.parent
D=json.loads((ROOT/'device.json').read_text(encoding='utf-8-sig'))
SC=json.loads((ROOT/'scenes.json').read_text(encoding='utf-8-sig'))
W,H=SC['canvas']; S=D['screen']; DISPLAY=(S['width'],S['height'])
VIEWS=SC['views']
assert SC['deviceVersion']==D['version']=='2.1.0'
COLORS=tuple(D['supportedColors'])

def resolve_colors(color,colors,count):
    chosen=[color]*count if colors is None else list(colors)
    if len(chosen)!=count or any(c.lower() not in COLORS for c in chosen):
        raise ValueError(f'Expected {count} color(s) from {COLORS}')
    return [c.lower() for c in chosen]

def bezel_path(view,color='silver'):
    color=resolve_colors(color,None,1)[0]
    original=Path(view['bezel'])
    if color=='silver':return ROOT/original
    if view['mapping']=='front':return ROOT/D['colorAssets'][color]['front']
    return ROOT/SC['bezelPattern'].format(view=original.parent.name,color=color)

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

def projection_matrix(view):
    # Homography: local screen texture coordinates -> perspective output.
    r=rotation(view); z=view['screenPlaneZ']; dist=view['cameraDistance']; eye_y=view.get('cameraY',0)
    base=np.array([S['x']-W/2,S['y']-H/2,z])
    t=r@base; denom=np.array([-r[2,0],-r[2,1],dist-t[2]])
    x=np.array([r[0,0],r[0,1],t[0]])
    y=np.array([r[1,0],r[1,1],t[1]-eye_y])
    focal=dist*view['scale']
    return np.stack((focal*x+(W/2)*denom,focal*y+(H/2+eye_y*view['scale'])*denom,denom))

def perspective_inverse(view):
    inv=np.linalg.inv(projection_matrix(view))
    inv/=inv[2,2]
    return tuple(inv.flatten()[:8])

def render_perspective(R,mesh,width,height,scale,rot,distance,eye_y=0,canvas=None,offset=(0,0)):
    # Perspective camera, z-buffer and perspective-correct interpolated 3D surfaces.
    v=np.asarray(mesh.v,np.float32); normals=np.asarray(mesh.n,np.float32)
    cam=v@rot.T; view=rot[2].astype(np.float32)
    eye=np.array([0,eye_y,distance],np.float32)@rot
    recip=1/(distance-cam[:,2])
    cw,ch=canvas or (width,height)
    xy=(cam[:,:2]-np.array([0,eye_y],np.float32))*(distance*scale*recip[:,None])+np.array([cw/2,ch/2+eye_y*scale],np.float32)
    depth=np.full((height,width),-np.inf,np.float32)
    rgba=np.zeros((height,width,4),np.uint8)
    faces=sorted(mesh.f,key=lambda f:float(np.mean(cam[list(f[:3]),2])),reverse=True)
    for ia,ib,ic,mat in faces:
        ids=np.array([ia,ib,ic]);q=xy[ids];z=recip[ids]
        # A visible-facing triangle may be oblique to the central view; depth handles occlusion.
        if np.max(normals[ids]@view)<-.35:continue
        x0=max(0,int(np.floor(q[:,0].min()))-offset[0]);x1=min(width-1,int(np.ceil(q[:,0].max()))-offset[0])
        y0=max(0,int(np.floor(q[:,1].min()))-offset[1]);y1=min(height-1,int(np.ceil(q[:,1].max()))-offset[1])
        if x1<x0 or y1<y0:continue
        ax,ay=q[0];bx,by=q[1];cx,cy=q[2]
        den=(by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
        if abs(den)<1e-6:continue
        X=np.arange(x0+offset[0],x1+offset[0]+1,dtype=np.float32)[None,:]+.5
        Y=np.arange(y0+offset[1],y1+offset[1]+1,dtype=np.float32)[:,None]+.5
        wa=((by-cy)*(X-cx)+(cx-bx)*(Y-cy))/den
        wb=((cy-ay)*(X-cx)+(ax-cx)*(Y-cy))/den;wc=1-wa-wb
        zz=wa*z[0]+wb*z[1]+wc*z[2]
        sub=depth[y0:y1+1,x0:x1+1]
        inside=(wa>=-1e-5)&(wb>=-1e-5)&(wc>=-1e-5)&(zz>sub+1e-10)
        if not inside.any():continue
        iy,ix=np.nonzero(inside)
        weights=np.column_stack((wa[inside],wb[inside],wc[inside]))*z[None,:]
        weights/=weights.sum(axis=1,keepdims=True)
        pos=weights@v[ids]
        # Actual perspective eye in object coordinates, not one central view vector.
        direction=eye[None,:]-pos
        direction/=np.maximum(np.linalg.norm(direction,axis=1,keepdims=True),1e-7)
        col=R.shade(pos,weights@normals[ids],direction,mat)
        sub[inside]=zz[inside]
        rgba[iy+y0,ix+x0,:3]=col;rgba[iy+y0,ix+x0,3]=255
    return rgba

def build_views(selected=None,color='silver'):
    """Tag true 3D display triangles before depth rendering, not inferred from outline."""
    R=load_module('studio_render','render-3d.py')
    color=resolve_colors(color,None,1)[0]
    R.select_material(color)
    R.write_mtl(ROOT/'model',color)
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
    # Sentinel color cannot arise from the supported metal and glass material palettes.
    mark=np.array([255,0,255],np.uint8)
    old_shade=R.shade
    def shade(pos,n,view,mat):
        if mat=='__display__':return np.broadcast_to(mark,(len(pos),3))
        return old_shade(pos,n,view,mat,R.PANELS,rig)
    R.shade=shade
    for key in (selected or ('three-quarter','three-quarter-mirror','three-quarter-upright-right','three-quarter-upright-left','three-quarter-low-left','fan-left','fan-right','flat','flat-right')):
        v=VIEWS[key]
        rig=R.studio_rig(v.get('lightingView',key),rotation(v).astype(np.float32))
        if v['mapping']=='perspective':
            hi=render_perspective(R,mesh,W*3//2,H*3//2,v['scale']*1.5,rotation(v).astype(np.float32),v['cameraDistance'],v.get('cameraY',0))
        else:
            hi=R.render(mesh,W*3//2,H*3//2,v['scale']*1.5,rotation(v).astype(np.float32))
        display=(hi[:,:,3]==255)&np.all(hi[:,:,:3]==mark,axis=2)
        assert display.sum()>1000000
        high_mask=Image.fromarray(display.astype(np.uint8)*255)
        hi[display]=0
        f=Image.fromarray(hi).resize((W,H),Image.Resampling.LANCZOS)
        mask=high_mask.resize((W,H),Image.Resampling.LANCZOS)
        # RGB and alpha at display boundary independently antialiased; combined by coverage.
        dest=bezel_path(v,color)
        dest.parent.mkdir(parents=True,exist_ok=True)
        mask_path=ROOT/v['mask']
        if mask_path.exists():
            with Image.open(mask_path) as existing:
                assert np.array_equal(np.asarray(mask),np.asarray(existing)), f'{key}: mask changed'
        elif color=='silver':mask.save(mask_path,optimize=True)
        else:raise FileNotFoundError(mask_path)
        previous=dest if dest.exists() else ROOT/v['bezel']
        if previous.exists():
            with Image.open(previous) as existing:
                assert np.array_equal(np.asarray(f.getchannel('A')),np.asarray(existing.getchannel('A'))), f'{key}: silhouette changed'
        # Write complete PNG first; another color or composer never sees a partial file.
        fd,tmp=tempfile.mkstemp(prefix=dest.stem+'-',suffix='.png',dir=dest.parent)
        os.close(fd)
        try:
            f.save(tmp,optimize=True)
            for attempt in range(20):
                try:os.replace(tmp,dest);break
                except PermissionError:
                    if attempt==19:raise
                    time.sleep(.1)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
        del hi,display,high_mask
        print(f'Built {color}/{key}: depth-tested 3D geometry and projected screen mask')

def fit_texture(path,fit,centering=(.5,.5),size=DISPLAY,mark=None):
    with Image.open(path) as im:
        src=ImageOps.exif_transpose(im).convert('RGB')
    if fit == 'cover':
        fitted = ImageOps.fit(src, size, Image.Resampling.LANCZOS, centering=tuple(centering))
        return mark.apply(fitted) if mark else fitted
    fitted=ImageOps.contain(src,size,Image.Resampling.LANCZOS)
    if mark:
        mark.apply(fitted)
    screen=Image.new('RGB',size,'#000000')
    screen.paste(fitted,((size[0]-fitted.width)//2,(size[1]-fitted.height)//2))
    return screen

def project_texture(texture,view):
    if view['mapping']=='front':
        projected=Image.new('RGB',(W,H))
        projected.paste(texture,(S['x'],S['y']))
        return projected
    if view['mapping']=='perspective':
        return texture.transform((W,H),Image.Transform.PERSPECTIVE,perspective_inverse(view),Image.Resampling.BICUBIC,fillcolor=(0,0,0))
    return texture.transform((W,H),Image.Transform.AFFINE,inverse_projection(view),Image.Resampling.BICUBIC,fillcolor=(0,0,0))

def layer(wallpaper,view_id,fit,centering=(.5,.5),color='silver',*,borderless=False,
          single_front=None,**screen_options):
    view=VIEWS[view_id]
    if view.get('layout')=='hand-grip':
        return handheld_layer(wallpaper,view,fit,centering,color,**screen_options)
    with Image.open(bezel_path(view,color)) as img:
        frame=np.asarray(img.convert('RGBA'))
    with Image.open(ROOT/view['mask']) as img:
        mask=np.asarray(img.convert('L'))
    assert frame.shape==(H,W,4) and mask.shape==(H,W)
    # Pixel coverage is complementary: blend both surfaces, not two overlapping alpha layers.
    # This avoids a dark seam at the antialiased screen edge.
    a=frame[:,:,3].astype(np.float32)/255
    m=mask.astype(np.float32)/255
    m=np.minimum(m,1-a)
    total=a+m
    if borderless:
        return borderless_front(wallpaper, fit, centering, frame, total, **screen_options)
    marks = screen_options.pop('marks', None)
    fitted = fit_texture(wallpaper, fit, centering, mark=marks[0] if marks else None)
    texture = np.asarray(project_texture(lockscreen.apply(fitted, **screen_options), view))
    coverage = np.rint(total * 255).astype('uint8')
    if single_front is not None:
        # Both outputs retain the full device bounds, even after hiding the rails.
        bounds = Image.fromarray(coverage).getbbox()
    out=np.zeros_like(frame)
    safe=np.where(total>0,total,1)
    for c in range(3):
        out[:,:,c]=np.rint((frame[:,:,c]*a+texture[:,:,c]*m)/safe).astype(np.uint8)
    out[:,:,3]=coverage
    result = Image.fromarray(out)
    if single_front == 'front-borderless':
        screen = Image.fromarray(texture).convert('RGBA')
        screen.putalpha(Image.fromarray(np.rint(m * 255).astype('uint8')))
        result = screen_with_camera(screen, result)
    return result.crop(bounds) if single_front is not None else result

def borderless_front(wallpaper, fit, centering, frame, coverage, **screen_options):
    marks = screen_options.pop('marks', None)
    silhouette = Image.fromarray(np.rint(coverage * 255).astype(np.uint8))
    left, top, right, bottom = silhouette.getbbox()
    if fit == 'contain':
        # Fit the silhouette to the artwork. Keep the original corners and camera at native scale.
        body = D['body']
        left, width = body['x'], body['width']
        with Image.open(wallpaper) as image:
            src = ImageOps.exif_transpose(image).convert('RGB')
        height = round(width * src.height / src.width)
        texture = src.resize((width, height), Image.Resampling.LANCZOS)
        if marks:
            marks[0].apply(texture)
        inset = S['y'] - top
        viewport = (S['x'] - left, inset, DISPLAY[0], height - 2 * inset)
        result = lockscreen.apply(texture, status_viewport=viewport, **screen_options).convert('RGBA')
        aperture = D['cameraAssembly']['aperture']
        x, y = aperture['x'] - 4, aperture['y'] - 4
        camera = frame[y:y + aperture['height'] + 8, x:x + aperture['width'] + 8]
        result.alpha_composite(Image.fromarray(camera), (x - left, y - top))
        cap = min(height // 2, (bottom - top) // 2)
        mask = Image.new('L', result.size, 255)
        mask.paste(silhouette.crop((left, top, left + width, top + cap)), (0, 0))
        mask.paste(silhouette.crop((left, bottom - cap, left + width, bottom)), (0, height - cap))
        result.putalpha(mask)
        return result
    texture = fit_texture(wallpaper, fit, centering, (right - left, bottom - top),
                          mark=marks[0] if marks else None)
    status_viewport = (S['x'] - left, S['y'] - top, *DISPLAY)
    texture = lockscreen.apply(texture, status_viewport=status_viewport, **screen_options)
    result = Image.new('RGBA', (W, H))
    result.paste(texture, (left, top))

    # Preserve the rendered optical module and its antialiased edge.
    aperture = D['cameraAssembly']['aperture']
    x, y = aperture['x'], aperture['y']
    box = (x - 4, y - 4, x + aperture['width'] + 4, y + aperture['height'] + 4)
    result.alpha_composite(Image.fromarray(frame[box[1]:box[3], box[0]:box[2]]), box[:2])
    result.putalpha(silhouette)
    return result


def handheld_device(wallpaper, view, fit, centering, color, size, **screen_options):
    pose = VIEWS[view['deviceView']]
    device = layer(wallpaper, view['deviceView'], fit, centering, color, **screen_options)
    sw, sh = DISPLAY
    texture_corners = np.array([[0,0,1], [sw,0,1], [sw,sh,1], [0,sh,1]])
    if pose['mapping'] == 'front':
        source = texture_corners[:, :2] + (S['x'], S['y'])
    else:
        projected = texture_corners @ projection_matrix(pose).T
        source = projected[:, :2]/projected[:, 2:]
    scale = size[0]/1440
    rows, targets = [], []
    for (x, y), (u, v) in zip(np.asarray(view['screenQuad'])*scale, source):
        rows.extend(((x,y,1,0,0,0,-u*x,-u*y), (0,0,0,x,y,1,-v*x,-v*y)))
        targets.extend((u,v))
    coeff = np.linalg.solve(rows, targets)
    return device.transform(size, Image.Transform.PERSPECTIVE, coeff, Image.Resampling.BICUBIC)


def handheld_layer(wallpaper, view, fit, centering=(.5,.5), color='silver', **screen_options):
    with Image.open(ROOT/view['handOverlay']) as asset:
        size = (W, W*asset.height//asset.width)
        fingers = asset.convert('RGBA').resize(size, Image.Resampling.LANCZOS)
    scene = Image.new('RGBA', size)
    with Image.open(ROOT/view['handUnderlay']) as asset:
        width = round(size[1]*asset.width/asset.height)
        scene.paste(asset.convert('RGBA').resize((width,size[1]), Image.Resampling.LANCZOS))
    device = handheld_device(wallpaper, view, fit, centering, color, size, **screen_options)
    hand_alpha = scene.getchannel('A')
    contact = device.getchannel('A').filter(ImageFilter.GaussianBlur(7*W/2160))
    shadow = Image.new('RGBA', size)
    shadow.putalpha(contact.point(lambda value: round(value*.38)))
    scene = Image.alpha_composite(scene, shadow)
    scene.putalpha(hand_alpha)
    scene.alpha_composite(device)
    scene.alpha_composite(fingers)
    out = Image.new('RGBA', (W,H))
    out.paste(scene, (view['horizontalOffset'],view['publicationTop']))
    return out


def slot_layer(paths, slot, fit, colors, device_clocks=None, **screen_options):
    index = slot['input']
    if screen_options.get('marks'):
        screen_options['marks'] = [screen_options['marks'][index]]
    if device_clocks is not None:
        screen_options.update(device_clocks[index])
    return layer(paths[index], slot['view'], fit, slot.get('textureCentering', (.5, .5)),
                 colors[index], side_slot=slot['view'] in ('fan-left', 'fan-right'),
                 **screen_options)


def front_device_layer(paths, slot, fit, colors, device_clocks, borderless, **screen_options):
    device = slot_layer(paths, slot, fit, colors, device_clocks, borderless=borderless, **screen_options)
    if borderless and fit == 'contain':
        return device
    alpha = device.getchannel('A')
    bounds = alpha.getbbox()
    if borderless:
        # Retain placement bounds while removing pixels outside the main body rails.
        body = D['body']
        left = body['x']
        right = left + body['width']
        alpha.paste(0, (0, 0, left, H))
        alpha.paste(0, (right, 0, W, H))
        device.putalpha(alpha)
    return device.crop(bounds)


def resize_borderless_layer(layer, size, *, contain=False, angle=0):
    # Keep the texture and silhouette independent through scaling and rotation.
    texture = layer.convert('RGB')
    if contain:
        texture = ImageOps.contain(texture, size, Image.Resampling.LANCZOS)
    else:
        texture = texture.resize(size, Image.Resampling.LANCZOS)
    coverage = layer.getchannel('A').resize(texture.size, Image.Resampling.BOX)
    if angle:
        texture = texture.rotate(angle, Image.Resampling.BICUBIC, expand=True)
        coverage = coverage.rotate(angle, Image.Resampling.BILINEAR, expand=True)
    texture.putalpha(coverage)
    return texture


def fit_publication_layer(canvas, layer, framing, *, area_coverage=False):
    width, height = canvas.size
    scale = min(width * framing['maxWidth'] / layer.width, height * framing['maxHeight'] / layer.height)
    size = (round(layer.width * scale), round(layer.height * scale))
    if area_coverage:
        scaled = resize_borderless_layer(layer, size)
    else:
        scaled = layer.resize(size, Image.Resampling.LANCZOS)
    return scaled, ((width - scaled.width) // 2, round(height * framing['centerY'] - scaled.height / 2))


def screen_with_camera(screen, framed):
    # The antialiased mask extends a few samples outside the texture. Do not
    # expose the black backing pixels there when the metal bezel is hidden.
    x, y = S['x'], S['y']
    clipped = Image.new('RGBA', screen.size)
    clipped.paste(screen.crop((x, y, x + DISPLAY[0], y + DISPLAY[1])), (x, y))
    aperture = D['cameraAssembly']['aperture']
    x, y = aperture['x'], aperture['y']
    box = (x - 4, y - 4, x + aperture['width'] + 4, y + aperture['height'] + 4)
    # The camera's antialiasing is already blended with the screen in framed.
    # Re-applying the bezel alpha here would expose the background at the rim.
    clipped.paste(framed.crop(box), box[:2])
    return clipped


def composite_single_front(canvas, path, fit, color, view, **screen_options):
    device = layer(path, 'front', fit, color=color, single_front=view, **screen_options)
    placement = fit_publication_layer(canvas, device, SC['publicationFraming']['front'])
    if view == 'front-borderless':
        composite_devices(canvas, [placement], VIEWS['front-duo-borderless']['shadows'])
    else:
        canvas.alpha_composite(*placement)


def composite_front_duo(canvas, paths, fit, colors, device_clocks=None, *, borderless=False, **screen_options):
    view = VIEWS['front-duo']
    width, height = canvas.size
    if borderless:
        screen_options['clock_uses_status_viewport'] = True
        screen_options['date_uses_status_viewport'] = True
    devices = [front_device_layer(paths, slot, fit, colors, device_clocks, borderless, **screen_options)
               for slot in view['layers']]

    gap = round(width * view['gap'])
    scale = min((width * view['maxWidth'] - gap) / sum(device.width for device in devices),
                height * view['maxHeight'] / max(device.height for device in devices))
    scaled_devices = []
    for device in devices:
        size = (round(device.width * scale), round(device.height * scale))
        scaled_devices.append(
            resize_borderless_layer(device, size) if borderless else device.resize(size, Image.Resampling.LANCZOS)
        )
    devices = scaled_devices
    x = (width - sum(device.width for device in devices) - gap) // 2
    placements = []
    for device in devices:
        y = (height - device.height) // 2
        placements.append((device, (x, y)))
        x += device.width + gap
    shadows = (VIEWS['front-duo-borderless']['shadows'] if borderless else
               [{'offset': (0, .004), 'blur': .009, 'opacity': .22}])
    composite_devices(canvas, placements, shadows)


def composite_front_trio(canvas, paths, fit, colors, device_clocks=None, **screen_options):
    view = VIEWS['front-trio-borderless']
    width, height = canvas.size
    placements = []
    for slot in view['layers']:
        device = front_device_layer(paths, slot, fit, colors, device_clocks, True, **screen_options)
        scale = min(width * view['heroWidth'] / device.width,
                    height * view['heroHeight'] / device.height) * slot['scale']
        size = (round(device.width * scale), round(device.height * scale))
        device = resize_borderless_layer(device, size, angle=slot['angle'])
        x = round(width * slot['centerX'] - device.width / 2)
        y = round(height / 2 + width * slot['offsetY'] - device.height / 2)
        placements.append((device, (x, y)))
    composite_devices(canvas, placements, VIEWS['front-duo-borderless']['shadows'])


def composite_front_six(canvas, paths, fit, colors, device_clocks=None, **screen_options):
    view = VIEWS['front-six-borderless']
    columns = view['columns']
    rows = view['count'] // columns
    width, height = canvas.size
    gap = round(width * view['gap'])
    placements = []
    for index in range(view['count']):
        slot = {'input': index, 'view': 'front'}
        device = front_device_layer(paths, slot, fit, colors, device_clocks, True,
                                    clock_uses_status_viewport=True, **screen_options)
        if index == 0:
            scale = min((width * view['maxWidth'] - (columns - 1) * gap) / (columns * device.width),
                        (height * view['maxHeight'] - (rows - 1) * gap) / (rows * device.height))
            tile_w, tile_h = round(device.width * scale), round(device.height * scale)
            left = (width - columns * tile_w - (columns - 1) * gap) // 2
            top = (height - rows * tile_h - (rows - 1) * gap) // 2
        row, column = divmod(index, columns)
        position = (left + column * (tile_w + gap), top + row * (tile_h + gap))
        tile = resize_borderless_layer(device, (tile_w, tile_h), contain=fit == 'contain')
        placements.append((tile, (position[0] + (tile_w - tile.width) // 2,
                                  position[1] + (tile_h - tile.height) // 2)))
    composite_devices(canvas, placements, view['shadows'])


def composite_devices(canvas, placements, shadows):
    width = canvas.width
    for settings in shadows:
        dx, dy = (round(width * offset) for offset in settings['offset'])
        shadow_mask = Image.new('L', canvas.size)
        for device, (x, y) in placements:
            alpha = device.getchannel('A')
            box = (x + dx, y + dy, x + dx + device.width, y + dy + device.height)
            shadow_mask.paste(ImageChops.lighter(shadow_mask.crop(box), alpha), box[:2])
        shadow_mask = shadow_mask.filter(ImageFilter.GaussianBlur(width * settings['blur']))
        opacity = settings['opacity']
        shadow = Image.new('RGBA', canvas.size)
        shadow.putalpha(shadow_mask.point(lambda alpha: round(alpha * opacity)))
        canvas.alpha_composite(shadow)
    for device, position in placements:
        canvas.alpha_composite(device, position)


def compose_scene(wallpapers,output,view='front',fit='cover',background='#000000',color='silver',colors=None,device_clocks=None,**screen_options):
    paths=[Path(p) for p in wallpapers]; output=Path(output)
    if len(paths)!=VIEWS[view]['count']:raise ValueError(f'{view} requires {VIEWS[view]["count"]} wallpaper(s)')
    if any(output.resolve()==p.resolve() for p in paths):raise ValueError('Output must not overwrite input')
    if output.suffix.lower()!='.png':raise ValueError('Output must be PNG')
    chosen=resolve_colors(color,colors,len(paths))
    lockscreen.capture_datetime(screen_options)
    # Exact backward compatibility for the accepted single-device front.
    if view=='front':
        load_module('studio_compose','compose.py').compose(paths[0],output,fit,background,chosen[0],**screen_options)
        return
    canvas=create_canvas((W, H), background)
    if view == 'front-borderless':
        if device_clocks is not None:
            screen_options.update(device_clocks[0])
        native = load_module('studio_compose','compose.py')
        screen, frame, icc = native.native_layers(paths[0], fit, chosen[0], **screen_options)
        framed = native.composite_native(canvas, screen, frame)
        composite_devices(canvas, [(screen_with_camera(screen, framed), (0, 0))],
                          VIEWS['front-duo-borderless']['shadows'])
        if icc:
            canvas.info['icc_profile'] = icc
    elif view == 'front-duo' or VIEWS[view].get('layout') == 'front-duo':
        composite_front_duo(canvas, paths, fit, chosen, device_clocks,
                            borderless=VIEWS[view].get('borderless', False), **screen_options)
    elif view == 'front-trio-borderless':
        composite_front_trio(canvas, paths, fit, chosen, device_clocks, **screen_options)
    elif view == 'front-six-borderless':
        composite_front_six(canvas, paths, fit, chosen, device_clocks, **screen_options)
    elif view=='multi-device':
        for slot in VIEWS[view]['layers']:
            img=slot_layer(paths,slot,fit,chosen,device_clocks,**screen_options)
            scale=slot['scale']; w,h=round(W*scale),round(H*scale)
            img=img.resize((w,h),Image.Resampling.LANCZOS)
            cx,cy=slot['center']; pos=(round(cx-w/2),round(cy-h/2))
            bbox=img.getbbox()
            assert bbox and bbox[0]+pos[0]>=0 and bbox[1]+pos[1]>=0 and bbox[2]+pos[0]<=W and bbox[3]+pos[1]<=H,"Device clipped by canvas"
            canvas.alpha_composite(img,pos)
    else:
        img = layer(paths[0], view, fit, color=chosen[0], **screen_options)
        if VIEWS[view].get('wristEdge') == 'bottom':
            canvas.alpha_composite(img, (0, H - img.getbbox()[3]))
        else:
            canvas.alpha_composite(img)
    output.parent.mkdir(parents=True,exist_ok=True)
    canvas.convert('RGB').save(output)
    print(f'{output} | {view} | {W} x {H} RGB PNG | fit={fit}')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('wallpapers',type=Path,nargs='*')
    p.add_argument('--output',type=Path)
    p.add_argument('--view',choices=tuple(k for k,v in VIEWS.items() if not v.get('internal')),default='front')
    p.add_argument('--fit',choices=('cover','contain'),default='cover')
    p.add_argument('--background',default='#000000',help=BACKGROUND_HELP)
    p.add_argument('--build-assets',action='store_true')
    p.add_argument('--build-fan',action='store_true',help='Only rebuild the two inward-facing perspective views')
    p.add_argument('--build-flat',action='store_true',help='Only rebuild both flat-lay perspective directions')
    choices=p.add_mutually_exclusive_group()
    choices.add_argument('--color',type=str.lower,choices=COLORS,default='silver')
    choices.add_argument('--colors',type=str.lower,choices=COLORS,nargs='+',help='Per-device colors in wallpaper input order')
    p.add_argument('--build-colors',action='store_true',help='Build all non-default color assets, preserving Silver and masks')
    p.add_argument('--build-color',action='store_true',help='Rebuild all independent views for --color')
    p.add_argument('--build-views',nargs='+',choices=('front','three-quarter','three-quarter-mirror','three-quarter-upright-right','three-quarter-upright-left','three-quarter-low-left','fan-left','fan-right','flat','flat-right'),help='Rebuild selected independent views for --color')
    p.add_argument('--rebuild-all-colors',action='store_true',help='Rebuild all color/view assets, preserving geometry and masks')
    lockscreen.add_arguments(p)
    a=p.parse_args()
    all_views=('front','three-quarter','three-quarter-mirror','three-quarter-upright-right','three-quarter-upright-left','three-quarter-low-left','fan-left','fan-right','flat','flat-right')
    if a.rebuild_all_colors or a.build_colors:
        for color in COLORS:
            if a.rebuild_all_colors or color!='silver':build_views(all_views,color)
    elif a.build_views:build_views(a.build_views,a.color)
    elif a.build_color:build_views(all_views,a.color)
    elif a.build_assets:build_views(color=a.color)
    elif a.build_flat:build_views(('flat','flat-right'),a.color)
    elif a.build_fan:build_views(('fan-left','fan-right'),a.color)
    if a.wallpapers:
        if not a.output:p.error('--output is required')
        compose_scene(a.wallpapers,a.output,a.view,a.fit,a.background,a.color,a.colors,**lockscreen.options(a))
    elif not (a.build_assets or a.build_fan or a.build_flat or a.build_colors or a.rebuild_all_colors or a.build_color or a.build_views):p.error('provide wallpapers or --build-assets')
