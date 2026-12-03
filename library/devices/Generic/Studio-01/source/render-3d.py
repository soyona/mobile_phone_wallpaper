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
    **{key:tuple(value) for key,value in MATERIAL_CONFIG['cameraOptics'].items()},
    'recess': (.009, .011, .014, .48),
    **{key:tuple(value) for key,value in MATERIAL_CONFIG['bottomInterior'].items()},
}

def select_material(color='silver'):
    global ACTIVE_COLOR
    ACTIVE_COLOR=color.lower()
    MAT.update({key:tuple(value) for key,value in MATERIALS[color.lower()].items()})
    r, g, b, rough = MAT['metal_side']
    tint = D['sideAssembly']['antennaBands']['metalTint']
    MAT['antenna_band'] = (r*tint, g*tint, b*tint, min(rough+.12, 1))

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

def bottom_face(mesh, left, right, y, low, high):
    """Replace the straight bottom rail with a perforated planar mesh.

    Each rectangular cell is triangulated to its aperture boundary; no metal
    faces span the opening. Recesses and the tongue occupy actual 3D depth.
    """
    cfg=D['bottomAssembly']; zc=cfg['depthCenter']
    holes=[(0,'port',cfg['port']['width']/2,cfg['port']['height']/2,cfg['port'])]
    for name in ('grille','screws'):
        spec=cfg[name]
        holes.extend((x,name,spec['radius'],spec['radius'],spec) for x in spec['centers'])
    holes.sort()
    bounds=[left]+[(a[0]+a[2]+b[0]-b[2])/2 for a,b in zip(holes,holes[1:])]+[right]
    def ring(x,z,theta,hx,hz,level,ny=1,radial=0):
        # A capsule is the Minkowski sum of a horizontal segment and circle.
        u=np.cos(theta); v=np.sin(theta); half=hx-hz
        # Intersect rays from the capsule centre with its boundary.
        disc=np.maximum(hz*hz-half*half*v*v,0)
        end=half*np.abs(u)+np.sqrt(disc)
        middle=hz/np.maximum(np.abs(v),1e-9)
        r=np.where(middle*np.abs(u)<=half,middle,end)
        dx=r*u; dz=r*v
        nx=dx-np.clip(dx,-half,half); nz=dz
        length=np.maximum(np.hypot(nx,nz),1e-9)
        return mesh.add(np.column_stack((x+dx,np.full(len(u),level),z+dz)),
                        np.column_stack((radial*nx/length,np.full(len(u),ny),radial*nz/length)))
    def cap(ids,x,z,level,mat):
        center=mesh.add([(x,level,z)],[(0,1,0)])[0]
        for i in range(len(ids)):
            mesh.f.append((center,ids[(i+1)%len(ids)],ids[i],mat))
    for i,(x,name,hx,hz,spec) in enumerate(holes):
        a,b=bounds[i:i+2]
        assert a<x-hx and x+hx<b and low<zc-hz and zc+hz<high, 'Overlapping bottom aperture cells'
        corners=[(a,low),(b,low),(b,high),(a,high)]
        theta=np.unique(np.concatenate((np.arange(96)*2*np.pi/96,
                 [np.arctan2(z-zc,xx-x)%(2*np.pi) for xx,z in corners])))
        u,v=np.cos(theta),np.sin(theta)
        tx=np.where(u>=0,b-x,a-x)/np.where(abs(u)>1e-9,u,1e-9)
        tz=np.where(v>=0,high-zc,low-zc)/np.where(abs(v)>1e-9,v,1e-9)
        t=np.minimum(np.where(tx>0,tx,np.inf),np.where(tz>0,tz,np.inf))
        outer=mesh.add(np.column_stack((x+t*u,np.full(len(u),y),zc+t*v)),
                       np.tile((0,1,0),(len(u),1)))
        rim=ring(x,zc,theta,hx,hz,y)
        mesh.strip(outer,rim,'metal_side')
        bevel=spec['bevel']; depth=spec['depth']
        inner=ring(x,zc,theta,hx-bevel,hz-bevel,y-bevel,.45,-.89)
        mesh.strip(rim,inner,'silver_polished')
        wall=ring(x,zc,theta,hx-bevel,hz-bevel,y-depth,0,-1)
        mesh.strip(inner,wall,'port_wall')
        floor=ring(x,zc,theta,hx-bevel,hz-bevel,y-depth)
        cap(floor,x,zc,y-depth,'port_floor')
        if name=='port':
            tw=spec['tongueWidth']/2; th=spec['tongueHeight']/2
            base=ring(x,zc,theta,tw,th,y-depth,0,1)
            tip=ring(x,zc,theta,tw,th,y-8,0,1)
            mesh.strip(base,tip,'port_tongue')
            cap(ring(x,zc,theta,tw,th,y-8),x,zc,y-8,'port_tongue')
        elif name=='screws':
            head=ring(x,zc,theta,hx-4,hz-4,y-4)
            # Six-lobe recessed drive, with a dark recessed floor.
            r=3.5+1.4*np.cos(6*theta)
            pts=lambda level: np.column_stack((x+r*u,np.full(len(u),level),zc+r*v))
            drive=mesh.add(pts(y-4),np.tile((0,1,0),(len(u),1)))
            mesh.strip(head,drive,'screw_head')
            inset=mesh.add(pts(y-6),np.tile((0,1,0),(len(u),1)))
            mesh.strip(drive,inset,'port_wall')
            cap(inset,x,zc,y-6,'port_floor')

def strip_side_with_antenna(mesh, start, end, metal):
    """Split one metallic strip at the shared antenna-band heights."""
    y0, y1 = mesh.v[start[0]][1],mesh.v[end[0]][1]
    cfg = D['sideAssembly']['antennaBands']
    begin = B['y']-H/2
    bands = [(begin+offset, begin+offset+cfg['height']) for offset in cfg['offsets']]
    lo, hi = sorted((y0,y1))
    assert all(lo < a < b < hi for a,b in bands)
    cuts = sorted((y for band in bands for y in band), reverse=y1<y0)
    sections = [start]
    for y in cuts:
        t=(y-y0)/(y1-y0)
        section=[]
        for a,b in zip(start,end):
            av,bv=np.asarray(mesh.v[a]),np.asarray(mesh.v[b])
            an,bn=np.asarray(mesh.n[a]),np.asarray(mesh.n[b])
            section.append(int(mesh.add([av+(bv-av)*t],[an+(bn-an)*t])[0]))
        sections.append(section)
    sections.append(end)
    for i,((a,b),(c,d)) in enumerate(zip(sections,sections[1:])):
        mat='antenna_band' if i%2 else metal
        mesh.f.extend(((a,c,d,mat),(a,d,b,mat)))


def create_mesh(include_screen=True):
    m=Mesh()
    # Main body dimensions exclude side-key travel.
    rect=(B['x'],B['y'],B['width'],B['height'])
    def body_ring(d,z,angle):
        return rr(m,(rect[0]+d,rect[1]+d,rect[2]-2*d,rect[3]-2*d),B['cornerRadius']-d,z,angle,exponent=B['cornerExponent'])
    # Front metal ends near the tonal break measured on the reference bezel.
    # The inset shoulder rolls into the gasket within the existing display opening.
    profile = [(9,-132.96,168,'metal_side'), (3,-129,137,'metal_side'),
               (0,-120,90,'metal_side'), (0,12,90,'metal_side'),
               (2,21,76,'silver_satin'), (6,27.7,61,'silver_satin'),
               (12,31.8,45,'silver_satin'), (17,34,29,'silver_polished'),
               (21.5,34,10,'silver_satin'),
               (24.5,34,0,'graphite_gasket'), (28,36,28,'dark_glass'),
               (33,38,0,'dark_glass'), (40,33,0,'dark_glass')]
    rings=[body_ring(d,z,a) for d,z,a,_ in profile]
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        metal=profile[i+1][3]
        if metal not in ('metal_side','silver_satin','silver_polished'):
            m.strip(a,b,metal)
            continue
        for j,first in enumerate(a):
            nxt=(j+1)%len(a)
            if i==2 and j==73:
                # The long bottom segment contains the ports instead of a solid strip.
                bottom_face(m,m.v[a[nxt]][0],m.v[first][0],m.v[first][1],
                            profile[i][1],profile[i+1][1])
                continue
            x0,y0,_=m.v[first]
            x1,y1,_=m.v[a[nxt]]
            if np.isclose(x0,x1) and abs(y1-y0)>B['height']/2:
                strip_side_with_antenna(m,(first,b[j]),(a[nxt],b[nxt]),metal)
            else:
                m.f.extend(((first,a[nxt],b[nxt],metal),(first,b[nxt],b[j],metal)))
    m.cap(rings[0],(0,0),profile[0][1],(0,0,-1),'metal_side')
    sr=rr(m,(S['x'],S['y'],S['width'],S['height']),S['cornerRadius'],33,0,exponent=S['cornerExponent'])
    m.strip(rings[-1],sr,'dark_glass')
    if include_screen: m.cap(sr,(0,0),33,(0,0,1),'dark_glass')
    # Form each capsule in its pressing plane (depth x height), then
    # rotate it into the left/right rail. The dark seat surrounds the cap.
    for spec in D['sideAssembly']['buttons']:
        side, offset, height, width, protrusion = (spec[k] for k in ('side','offset','height','width','protrusion'))
        key = Mesh()
        cy = B['y'] + offset + height/2
        rings = []
        for inset, lift, angle, mat in [(0,-1,90,'recess'),(0,1,70,'recess'),
                (3,2,65,'graphite_gasket'),(4,6,52,'silver_satin'),(7,9,0,'silver_polished')]:
            lift *= protrusion/9
            rect = (W/2-width/2+inset, cy-height/2+inset, width-2*inset, height-2*inset)
            ring = rr(key, rect, width/2-inset, lift, angle, 18)
            if rings: key.strip(rings[-1],ring,mat)
            rings.append(ring)
        key.cap(rings[-1],(0,cy-H/2),protrusion,(0,0,1),'silver_satin')
        base=len(m.v)
        for u,y,lift in key.v: m.v.append((side*(B['width']/2+lift),y,-51-side*u))
        for u,y,lift in key.n: m.n.append((side*lift,y,-side*u))
        m.f.extend((a+base,b+base,c+base,mat) for a,b,c,mat in key.f)
    # The horizontal optical window is an opaque part of the same mesh;
    # its projected visibility also defines the display exclusion mask.
    ap=D['cameraAssembly']['aperture']
    ar=(ap['x'],ap['y'],ap['width'],ap['height'])
    base=rr(m,ar,ap['radius'],33.05,0)
    top=rr(m,ar,ap['radius'],ap['planeZ'],0)
    m.strip(base,top,'camera_window')
    m.cap(top,(ap['x']+ap['width']/2-W/2,ap['y']+ap['height']/2-H/2),ap['planeZ'],(0,0,1),'camera_window')
    c=S['camera']; x,y,r=c['cx'],c['cy'],c['radius']
    lens=[]
    profile=D['cameraAssembly']['profile']
    assert profile[0][0]==r
    for rad,z,ang,mat in profile:
        lens.append((circle(m,x,y,rad,z,ang),mat))
    for i in range(len(lens)-1):m.strip(lens[i][0],lens[i+1][0],lens[i+1][1])
    m.cap(lens[-1][0],(x-W/2,y-H/2),profile[-1][1],(0,0,1),'camera_glass')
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
    rig_key = entry.get('colorRigs', {}).get(ACTIVE_COLOR, entry['rig'])
    data = LIGHTING['rigs'][rig_key]
    gain = entry.get('colorLightGain', {}).get(ACTIVE_COLOR, 1)
    lights=[]
    for light in data['lights']:
        p=np.array(light['position'],np.float32)
        if entry.get('mirrorX'):p[0]*=-1
        lights.append((rotation.T@p, float(light['power'])*gain, float(light['spread']), float(light['fill'])*gain))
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
    profile = MATERIAL_CONFIG["surfaceProfiles"][f"smooth-{ACTIVE_COLOR}"]
    n=n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-7)
    metal=mat.startswith('silver') or mat in ('metal_side','antenna_band')
    grain=np.zeros(len(pos),np.float32)
    if metal:
        role=SURFACE['roles']['metal_side' if mat=='antenna_band' else mat]
        f1,f2=SURFACE['frequency'];w1,w2=SURFACE['weight']
        grain=w1*metal_noise(pos,f1)+w2*metal_noise(pos,f2)
        # Microfacet normal variation affects reflection only, never the mesh/mask.
        bump=np.column_stack((grain,metal_noise(pos+19.3,f1),metal_noise(pos-7.9,f2)))
        bump-=np.sum(bump*n,axis=1,keepdims=True)*n
        n+=bump*(role['normalVariation']*profile.get('normalVariationScale',1))
        n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-7)
    direction=np.broadcast_to(view,n.shape)
    ndv=np.clip(np.sum(n*direction,axis=1),0,1)
    R=2*ndv[:,None]*n-direction
    r,g,b,rough=MAT[mat]
    if metal:
        rough *= profile.get('roughnessScale',1)
        rough += SURFACE['roughnessVariation']*profile.get('roughnessVariationScale',1)*grain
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
    metal=mat.startswith('silver') or mat in ('metal_side','antenna_band')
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
        linear*=1+(role['albedoVariation']*profile.get('albedoVariationScale',1))*grain[:,None]
    else:
        fresnel=.04+.28*(1-ndv)**5
        linear=np.array([r,g,b],dtype=np.float32)[None,:]*(.25+.45*ndv[:,None])+env[:,None]*fresnel[:,None]*.13
        if mat=='camera_glass':
            # Generic anti-reflection coating: split broad reflected light into
            # cool cyan and violet lobes. Both follow the 3D normal/view ray.
            cyan=np.exp(-((R[:,0]+.16)**2+(R[:,1]+.29)**2)/.075)
            violet=np.exp(-((R[:,0]-.13)**2+(R[:,1]-.27)**2)/.065)
            linear+=cyan[:,None]*np.array([.002,.025,.034],np.float32)
            linear+=violet[:,None]*np.array([.020,.004,.043],np.float32)
            linear+=panel_reflection[:,None]*np.array([.002,.004,.009],np.float32)
        elif mat in ('camera_baffle','camera_recess','camera_seal','camera_window'):
            # Matte optical-black surfaces suppress broad specular wash.
            linear*=.42
    # Filmic tone mapping then sRGB encoding.
    linear=np.clip(linear,0,None)
    mapped=(linear*(2.51*linear+.03))/(linear*(2.43*linear+.59)+.14)
    rgb=np.where(mapped<=.0031308,12.92*mapped,1.055*np.maximum(mapped,0)**(1/2.4)-.055)
    return np.rint(np.clip(rgb,0,1)*255).astype(np.uint8)

def render(mesh,width,height,scale,rotation,focus=None,canvas=None,offset=(0,0)):
    v=np.asarray(mesh.v,np.float32); normals=np.asarray(mesh.n,np.float32)
    cam=v@rotation.T; view=rotation[2].astype(np.float32)
    cw,ch=canvas or (width,height)
    xy=cam[:,:2]*scale+np.array([cw/2,ch/2],dtype=np.float32)
    if focus is not None:
        xy-=(np.asarray(focus,dtype=np.float32)@rotation.T)[:2]*scale
    depth=np.full((height,width),-np.inf,np.float32)
    rgba=np.zeros((height,width,4),np.uint8)
    # Front-most geometry sorted for fewer shaded hidden pixels.
    faces=sorted(mesh.f,key=lambda f:float(np.mean(cam[list(f[:3]),2])),reverse=True)
    for ia,ib,ic,mat in faces:
        ids=np.array([ia,ib,ic]); q=xy[ids]; z=cam[ids,2]
        # Per-triangle interpolated surface normals with Z-buffer visibility.
        if np.max(normals[ids]@view)<-.001:continue
        x0=max(0,int(np.floor(q[:,0].min()))-offset[0]); x1=min(width-1,int(np.ceil(q[:,0].max()))-offset[0])
        y0=max(0,int(np.floor(q[:,1].min()))-offset[1]); y1=min(height-1,int(np.ceil(q[:,1].max()))-offset[1])
        if x1<x0 or y1<y0:continue
        ax,ay=q[0]; bx,by=q[1]; cx,cy=q[2]
        den=(by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
        if abs(den)<1e-6:continue
        X=np.arange(x0+offset[0],x1+offset[0]+1,dtype=np.float32)[None,:]+.5
        Y=np.arange(y0+offset[1],y1+offset[1]+1,dtype=np.float32)[:,None]+.5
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
    # Independent geometry preview uses the same finite camera as production.
    from importlib.util import spec_from_file_location, module_from_spec
    from types import SimpleNamespace
    spec=spec_from_file_location('studio_views',ROOT/'source/compose-scenes.py')
    views=module_from_spec(spec);spec.loader.exec_module(views)
    v=views.VIEWS['three-quarter']; w,h=1080,1440
    rot=views.rotation(v).astype(np.float32); rig=studio_rig('three-quarter',rot)
    renderer=SimpleNamespace(shade=lambda pos,n,view,mat:shade(pos,n,view,mat,rig=rig))
    hi=views.render_perspective(renderer,create_mesh(True),w*2,h*2,.73,rot,v['cameraDistance'],v.get('cameraY',0))
    bg=Image.new('RGBA',(w,h),'#18191c')
    bg.alpha_composite(Image.fromarray(hi).resize((w,h),Image.Resampling.LANCZOS))
    bg.convert('RGB').save(ROOT/'previews/three-quarter-geometry.png')
    print('Three-quarter perspective geometry verification render: 1080x1440')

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
