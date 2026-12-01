"""Studio-01: original 3D mesh and orthographic studio product render.

Software rasterization with depth testing, smooth 3D normals and reflected rays
intersecting rectangular studio softboxes. No external models or image assets.
NumPy + Pillow only. The front uses the established antialiased silhouette
and screen opening for exact wallpaper interoperability.
"""
from pathlib import Path
import json, math, argparse
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
D = json.loads((ROOT/'device.json').read_text(encoding='utf-8-sig'))
B, S = D['body'], D['screen']
W, H = D['canvas']['width'], D['canvas']['height']
MATERIAL_CONFIG = json.loads((ROOT/'materials.json').read_text(encoding='utf-8'))
MATERIALS = MATERIAL_CONFIG['presets']
SURFACE = MATERIAL_CONFIG['surface']
LIGHTING = json.loads((ROOT/'lighting.json').read_text(encoding='utf-8'))
ACTIVE_COLOR = 'silver'
MAT = {
    **{key:tuple(value) for key,value in MATERIALS['silver'].items()},
    'graphite_gasket': (.024, .024, .025, .40),
    'dark_glass': (.008, .008, .009, .17),
    'lens': (.008, .016, .025, .11),
    'recess': (.009, .011, .014, .48),
}

def select_material(color='silver'):
    global ACTIVE_COLOR
    ACTIVE_COLOR=color.lower()
    MAT.update({key:tuple(value) for key,value in MATERIALS[color.lower()].items()})

select_material()

class Mesh:
    def __init__(self): self.v=[]; self.n=[]; self.f=[]
    def add(self, p,n):
        i=len(self.v); self.v.extend(p); self.n.extend(n); return np.arange(i,len(self.v))
    def strip(self,a,b,m):
        for i in range(len(a)):
            j=(i+1)%len(a)
            self.f.extend([(a[i],a[j],b[j],m),(a[i],b[j],b[i],m)])
    def cap(self,ring,center,z,n,m):
        c=self.add([(*center,z)],[n])[0]
        for i in range(len(ring)):
            a,b=ring[i],ring[(i+1)%len(ring)]
            self.f.append((c,a,b,m) if n[2]>=0 else (c,b,a,m))

def rr(mesh,rect,r,z,angle,steps=36,exponent=2):
    x,y,w,h=rect
    p=[]; n=[]
    a=math.radians(angle)
    for cx,cy,t in [(x+w-r,y+r,-90),(x+w-r,y+h-r,0),(x+r,y+h-r,90),(x+r,y+r,180)]:
        for t1 in np.linspace(t,t+90,steps+1):
            t2=math.radians(t1); dx,dy=math.cos(t2), math.sin(t2)
            u = math.copysign(abs(dx)**(2/exponent), dx)
            v = math.copysign(abs(dy)**(2/exponent), dy)
            p.append((cx+r*u-W/2,cy+r*v-H/2,z))
            dx = math.copysign(abs(u)**(exponent-1), u)
            dy = math.copysign(abs(v)**(exponent-1), v)
            length = math.hypot(dx, dy)
            dx, dy = dx/length, dy/length
            n.append((math.sin(a)*dx,math.sin(a)*dy,math.cos(a)))
    return mesh.add(p,n)

def circle(mesh,cx,cy,r,z,angle,steps=96):
    t=np.arange(steps)*2*np.pi/steps; a=math.radians(angle)
    return mesh.add(np.column_stack((cx-W/2+r*np.cos(t),cy-H/2+r*np.sin(t),np.full(steps,z))),
                    np.column_stack((np.sin(a)*np.cos(t),np.sin(a)*np.sin(t),np.full(steps,np.cos(a)))))

def create_mesh(include_screen=True):
    m=Mesh()
    # Main body dimensions exclude side-key travel.
    rect=(B['x'],B['y'],B['width'],B['height'])
    def body_ring(d,z,angle):
        return rr(m,(rect[0]+d,rect[1]+d,rect[2]-2*d,rect[3]-2*d),B['cornerRadius']-d,z,angle,exponent=B['cornerExponent'])
    # A broad 22 px silver face inside the existing 50 px total inset.
    # Preserve body silhouette, thickness, display plane and screen opening.
    profile = [(9,-132.96,168,'metal_side'), (3,-129,137,'metal_side'),
               (0,-120,90,'metal_side'), (0,12,90,'metal_side'),
               (2,21,76,'silver_satin'), (6,28,58,'silver_satin'),
               (12,32,40,'silver_satin'), (17,34,24,'silver_polished'),
               (22,34,8,'silver_satin'),
               (25,34,0,'graphite_gasket'), (28,36,28,'dark_glass'),
               (33,38,0,'dark_glass'), (40,33,0,'dark_glass')]
    rings=[body_ring(d,z,a) for d,z,a,_ in profile]
    for i in range(len(rings)-1):
        m.strip(rings[i],rings[i+1],profile[i+1][3])
    m.cap(rings[0],(0,0),profile[0][1],(0,0,-1),'metal_side')
    sr=rr(m,(S['x'],S['y'],S['width'],S['height']),S['cornerRadius'],33,0,exponent=S['cornerExponent'])
    m.strip(rings[-1],sr,'dark_glass')
    if include_screen: m.cap(sr,(0,0),33,(0,0,1),'dark_glass')
    # Form each capsule in its pressing plane (depth x height), then
    # rotate it into the left/right rail. The dark seat surrounds the cap.
    for side, offset, height in [(-1,602,136),(-1,837,220),(-1,1115,220),(1,912,347)]:
        key = Mesh()
        cy = B['y'] + offset + height/2
        width = 48
        rings = []
        for inset, lift, angle, mat in [(0,-1,90,'recess'),(0,1,70,'recess'),
                (3,2,65,'graphite_gasket'),(4,6,52,'silver_satin'),(7,9,0,'silver_polished')]:
            rect = (W/2-width/2+inset, cy-height/2+inset, width-2*inset, height-2*inset)
            ring = rr(key, rect, width/2-inset, lift, angle, 18)
            if rings: key.strip(rings[-1],ring,mat)
            rings.append(ring)
        key.cap(rings[-1],(0,cy-H/2),9,(0,0,1),'silver_satin')
        base=len(m.v)
        for u,y,lift in key.v: m.v.append((side*(B['width']/2+lift),y,-51-side*u))
        for u,y,lift in key.n: m.n.append((side*lift,y,-side*u))
        m.f.extend((a+base,b+base,c+base,mat) for a,b,c,mat in key.f)
    c=S['camera']; x,y,r=c['cx'],c['cy'],c['radius']
    lens=[]
    for rad,z,ang,mat in [(r,33.8,0,'graphite_gasket'),(21.2,35,35,'graphite_gasket'),
                         (19.2,35.4,0,'dark_glass'),(17.5,34.3,-35,'recess'),
                         (13.8,34,0,'lens'),(8,36.2,24,'lens'),(1.0,37.5,0,'lens')]:
        lens.append((circle(m,x,y,rad,z,ang),mat))
    for i in range(len(lens)-1):m.strip(lens[i][0],lens[i+1][0],lens[i+1][1])
    m.cap(lens[-1][0],(x-W/2,y-H/2),37.5,(0,0,1),'lens')
    v=np.asarray(m.v,dtype=np.float32)
    m.f=[f for f in m.f if np.linalg.norm(np.cross(v[f[1]]-v[f[0]],v[f[2]]-v[f[0]]))>1e-6]
    return m

def export_obj(mesh, color='silver'):
    # Coordinates converted to conventional Y-up, Z-forward, scale 1 unit = 100 px.
    model=ROOT/'model'; model.mkdir(exist_ok=True)
    if color=='silver':
        write_obj(mesh,model)
    write_mtl(model,color)

def write_obj(mesh,model):
    with (model/'studio-01.obj').open('w',encoding='utf-8') as out:
        out.write('mtllib studio-01.mtl\no Studio-01\n')
        for x,y,z in mesh.v:out.write(f'v {x/100:.6f} {-y/100:.6f} {z/100:.6f}\n')
        for x,y,z in mesh.n:out.write(f'vn {x:.6f} {-y:.6f} {z:.6f}\n')
        current=None
        for a,b,c,mat in mesh.f:
            if current!=mat:out.write(f'usemtl {mat}\n');current=mat
            ids=[int(a)+1,int(c)+1,int(b)+1]
            out.write('f '+' '.join(f'{i}//{i}' for i in ids)+'\n')
def write_mtl(model,color):
    name='studio-01.mtl' if color=='silver' else f'studio-01-{color}.mtl'
    with (model/name).open('w',encoding='utf-8') as out:
        for k,(r,g,b,rough) in MAT.items():
            metallic=1 if k.startswith('silver') or k=='metal_side' else 0
            out.write(f'newmtl {k}\nKd {r} {g} {b}\nKs 0.6 0.6 0.6\nPm {metallic}\nPr {rough}\nNs {(1-rough)*300:.3f}\n\n')

# Studio geometry: direction-facing rectangular luminaires at fixed positions.
# (axis perpendicular to panel, plane coordinate, other-axis center/extents, intensity)
PANELS=[
    (2,2100,(-1370,-750),(900,2300),1.30),
    (2,1900,(1410,420),(700,1800),.85),
    (0,-1650,(-650,780),(2140,960),2.35),
    (0,1680,(620,760),(1640,830),1.52),
    (1,-2500,(-440,830),(1600,1000),2.15),
    (1,2480,(630,760),(1350,840),1.42),
    (0,1660,(-360,-720),(1750,940),1.05),
]
def metal_noise(pos, frequency):
    """Fast deterministic isotropic 3D value noise in model coordinates."""
    q=pos.astype(np.float32)*frequency
    cells=np.floor(q).astype(np.int32)
    f=q-cells; f=f*f*(3-2*f)
    x,y,z=cells.T.astype(np.uint32)
    fx,fy,fz=f.T.astype(np.float32)
    result=np.zeros(len(pos),np.float32)
    for i in (0,1):
        for j in (0,1):
            for k in (0,1):
                h=(x+i)*np.uint32(0x8da6b343)^(y+j)*np.uint32(0xd8163841)^(z+k)*np.uint32(0xcb1ab31f)
                h^=h>>np.uint32(16);h*=np.uint32(0x7feb352d)
                h^=h>>np.uint32(15);h*=np.uint32(0x846ca68b);h^=h>>np.uint32(16)
                v=(h>>np.uint32(8)).astype(np.float32)*(2.0/16777215)-1
                result+=v*(fx if i else 1-fx)*(fy if j else 1-fy)*(fz if k else 1-fz)
    return result

def studio_rig(key,rotation):
    """Resolve a camera-relative softbox rig into object-space light centers."""
    entry=LIGHTING['views'][key]
    data=LIGHTING['rigs'][entry['rig']]
    lights=[]
    for light in data['lights']:
        p=np.array(light['position'],np.float32)
        if entry.get('mirrorX'):p[0]*=-1
        lights.append((rotation.T@p,float(light['power']),float(light['spread']),float(light['fill'])))
    return float(data['legacyWeight']),lights

def rig_response(pos,n,reflection,rig):
    """Angular softbox reflection and Lambertian area-light fill.
    Finite positions provide smooth spatial falloff; no screen-space edge light.
    """
    spec=np.zeros(len(pos),np.float32)
    fill=np.zeros(len(pos),np.float32)
    for center,power,spread,diffuse in rig:
        delta=center[None,:]-pos
        distance=np.maximum(np.linalg.norm(delta,axis=1),1)
        direction=delta/distance[:,None]
        attenuation=np.clip(np.linalg.norm(center)/distance,.45,1.45)**1.35
        ndl=np.maximum(np.sum(n*direction,axis=1),0)
        angular=np.clip(np.sum(reflection*direction,axis=1),-1,1)
        # Broad, soft reflection attenuated on the unlit side of the surface.
        lobe=np.exp((angular-1)/(spread*spread))
        spec+=(power*attenuation*lobe*np.sqrt(ndl))**4
        fill+=diffuse*attenuation*ndl
    return spec**.25,fill

def shade(pos,n,view,mat,panels=PANELS,rig=None):
    n=n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-7)
    metal=mat.startswith('silver') or mat=='metal_side'
    grain=np.zeros(len(pos),np.float32)
    if metal:
        role=SURFACE['roles'][mat]
        f1,f2=SURFACE['frequency'];w1,w2=SURFACE['weight']
        grain=w1*metal_noise(pos,f1)+w2*metal_noise(pos,f2)
        # Microfacet normal variation affects reflection only, never the mesh/mask.
        bump=np.column_stack((grain,metal_noise(pos+19.3,f1),metal_noise(pos-7.9,f2)))
        bump-=np.sum(bump*n,axis=1,keepdims=True)*n
        n+=bump*role['normalVariation']
        n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-7)
    direction=np.broadcast_to(view,n.shape)
    ndv=np.clip(np.sum(n*direction,axis=1),0,1)
    R=2*ndv[:,None]*n-direction
    r,g,b,rough=MAT[mat]
    rough=rough+(SURFACE['roughnessVariation']*grain if metal else 0)
    env=.105+.055*np.clip(R[:,2],0,1)
    reflected=np.zeros(len(pos),np.float32)
    for axis,plane,center,extent,power in panels:
        axes=[a for a in range(3) if a!=axis]
        rv=R[:,axis]
        t=(plane-pos[:,axis])/np.where(np.abs(rv)>1e-5,rv,1e-5)
        hit=pos[:,axes]+t[:,None]*R[:,axes]
        # Softbox edge rolloff models finite roughness, avoiding razor-sharp graphic stripes.
        dist=np.abs((hit-np.array(center,dtype=np.float32))/np.array(extent,dtype=np.float32)*2)
        excess=np.maximum(dist-np.asarray(1-rough*.22)[...,None],0)
        soft=np.exp(-np.sum(excess**2,axis=1)/(2*(.10+rough*.85)**2))
        soft*=.4+.6*np.exp(-.45*np.sum(dist**2,axis=1))
        reflected+=(power*.54*soft*(t>0)*(np.abs(rv)>1e-5))**4
    panel_reflection=reflected**.25
    fill=np.zeros(len(pos),np.float32)
    extra_spec=np.zeros(len(pos),np.float32)
    if metal and rig is not None:
        legacy_weight,lights=rig
        extra_spec,fill=rig_response(pos,n,R,lights)
        response=LIGHTING['response'];exposure=response['colorExposure'][ACTIVE_COLOR]
        extra_spec*=exposure;fill*=exposure
        panel_reflection=(legacy_weight*panel_reflection+extra_spec*response['specularWeight'])
    env+=panel_reflection
    metal=mat.startswith('silver') or mat=='metal_side'
    if metal:
        fresnel=.84+.16*(1-ndv)**5
        linear=(env*fresnel*.72+.049+.09*ndv)[:,None]*np.array([r,g,b],dtype=np.float32)
        # The anodized oxide surface adds a restrained, less tinted reflection.
        # It preserves dark base metal while allowing visible broad bright edge highlights.
        tint=np.array([r,g,b],dtype=np.float32)
        coat=role['coatReflection']*panel_reflection*(.60+.40*(1-ndv)**2)
        if rig is not None:
            gain=LIGHTING['darkMetalReflectionGain'][ACTIVE_COLOR]
            # Fill and oxide-lobe reflection are lighting, not altered pigment.
            linear+=((response['diffuseWeight']*fill)[:,None]*tint)
            coat+=gain*(response['oxideSpecular']*extra_spec+response['oxideFill']*fill)*(.65+.35*(1-ndv)**2)
        linear+=coat[:,None]*(.72+.28*tint)
        # Microfacets change local diffuse and reflected intensity, not screen or alpha.
        linear*=1+role['albedoVariation']*grain[:,None]
    else:
        fresnel=.04+.28*(1-ndv)**5
        linear=np.array([r,g,b],dtype=np.float32)[None,:]*(.25+.45*ndv[:,None])+env[:,None]*fresnel[:,None]*.13
        if mat=='lens':linear+=env[:,None]*np.array([.007,.011,.017],dtype=np.float32)
    # Filmic tone mapping then sRGB encoding.
    linear=np.clip(linear,0,None)
    mapped=(linear*(2.51*linear+.03))/(linear*(2.43*linear+.59)+.14)
    rgb=np.where(mapped<=.0031308,12.92*mapped,1.055*np.maximum(mapped,0)**(1/2.4)-.055)
    return np.rint(np.clip(rgb,0,1)*255).astype(np.uint8)

def render(mesh,width,height,scale,rotation):
    v=np.asarray(mesh.v,np.float32); normals=np.asarray(mesh.n,np.float32)
    cam=v@rotation.T; view=rotation[2].astype(np.float32)
    xy=cam[:,:2]*scale+np.array([width/2,height/2],dtype=np.float32)
    depth=np.full((height,width),-np.inf,np.float32)
    rgba=np.zeros((height,width,4),np.uint8)
    # Front-most geometry sorted for fewer shaded hidden pixels.
    faces=sorted(mesh.f,key=lambda f:float(np.mean(cam[list(f[:3]),2])),reverse=True)
    for ia,ib,ic,mat in faces:
        ids=np.array([ia,ib,ic]); q=xy[ids]; z=cam[ids,2]
        # Per-triangle interpolated surface normals with Z-buffer visibility.
        if np.max(normals[ids]@view)<-.001:continue
        x0=max(0,int(np.floor(q[:,0].min()))); x1=min(width-1,int(np.ceil(q[:,0].max())))
        y0=max(0,int(np.floor(q[:,1].min()))); y1=min(height-1,int(np.ceil(q[:,1].max())))
        if x1<x0 or y1<y0:continue
        ax,ay=q[0]; bx,by=q[1]; cx,cy=q[2]
        den=(by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
        if abs(den)<1e-6:continue
        X=np.arange(x0,x1+1,dtype=np.float32)[None,:]+.5
        Y=np.arange(y0,y1+1,dtype=np.float32)[:,None]+.5
        wa=((by-cy)*(X-cx)+(cx-bx)*(Y-cy))/den
        wb=((cy-ay)*(X-cx)+(ax-cx)*(Y-cy))/den
        wc=1-wa-wb
        zz=wa*z[0]+wb*z[1]+wc*z[2]
        sub=depth[y0:y1+1,x0:x1+1]
        inside=(wa>=-1e-5)&(wb>=-1e-5)&(wc>=-1e-5)&(zz>sub+1e-5)
        if not inside.any():continue
        iy,ix=np.nonzero(inside); weights=np.column_stack((wa[inside],wb[inside],wc[inside]))
        col=shade(weights@v[ids],weights@normals[ids],view,mat)
        sub[inside]=zz[inside]
        rgba[iy+y0,ix+x0,:3]=col
        rgba[iy+y0,ix+x0,3]=255
    return rgba

def angle_matrix(rx,ry,rz=0):
    x,y,z=np.radians([rx,ry,rz])
    X=np.array([[1,0,0],[0,np.cos(x),-np.sin(x)],[0,np.sin(x),np.cos(x)]])
    Y=np.array([[np.cos(y),0,np.sin(y)],[0,1,0],[-np.sin(y),0,np.cos(y)]])
    Z=np.array([[np.cos(z),-np.sin(z),0],[np.sin(z),np.cos(z),0],[0,0,1]])
    return (Z@X@Y).astype(np.float32)

def render_front(color='silver'):
    from importlib.util import spec_from_file_location, module_from_spec
    spec=spec_from_file_location('studio_views',ROOT/'source/compose-scenes.py')
    views=module_from_spec(spec)
    spec.loader.exec_module(views)
    views.build_views(('front',),color=color)

def render_angle():
    # Independent three-quarter verification view of the same 3D mesh.
    w,h=1080,1440
    rot=angle_matrix(-10,-28,8)
    rig=studio_rig('three-quarter',rot)
    global shade
    original=shade
    shade=lambda pos,n,view,mat:original(pos,n,view,mat,rig=rig)
    try:hi=render(create_mesh(True),w*2,h*2,.73,rot)
    finally:shade=original
    a=np.asarray(Image.fromarray(hi).resize((w,h),Image.Resampling.LANCZOS))
    bg=Image.new('RGBA',(w,h),'#18191c')
    bg.alpha_composite(Image.fromarray(a))
    bg.convert('RGB').save(ROOT/'previews/three-quarter-geometry.png')
    print('Three-quarter geometry verification render: 1080x1440')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--front-only',action='store_true')
    parser.add_argument('--color',type=str.lower,choices=tuple(MATERIALS),default='silver')
    args=parser.parse_args()
    select_material(args.color)
    mesh=create_mesh(True);export_obj(mesh,args.color)
    print('3D mesh:',len(mesh.v),'vertices;',len(mesh.f),'triangles')
    render_front(args.color)
    if not args.front_only and args.color=='silver':render_angle()
