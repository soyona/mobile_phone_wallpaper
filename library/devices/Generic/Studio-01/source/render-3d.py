"""Studio-01: original 3D mesh and orthographic studio product render.

Software rasterization with depth testing, smooth 3D normals and reflected rays
intersecting rectangular studio softboxes. No external models or image assets.
NumPy + Pillow only. The front uses the established antialiased silhouette
and screen opening for exact wallpaper interoperability.
"""
from pathlib import Path
import json, math, argparse, shutil
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
D = json.loads((ROOT/'device.json').read_text(encoding='utf-8-sig'))
B, S = D['body'], D['screen']
W, H = D['canvas']['width'], D['canvas']['height']
MAT = {
    'silver_satin': (0.82, 0.83, 0.85, .31),
    'silver_polished': (0.89, 0.90, 0.92, .13),
    'metal_side': (0.73, 0.75, 0.77, .37),
    'graphite_gasket': (.035, .041, .046, .40),
    'dark_glass': (.018, .022, .026, .17),
    'lens': (.008, .016, .025, .11),
    'recess': (.009, .011, .014, .48),
}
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

def rr(mesh,rect,r,z,angle,steps=36):
    x,y,w,h=rect
    p=[]; n=[]
    a=math.radians(angle)
    for cx,cy,t in [(x+w-r,y+r,-90),(x+w-r,y+h-r,0),(x+r,y+h-r,90),(x+r,y+r,180)]:
        for t1 in np.linspace(t,t+90,steps+1):
            t2=math.radians(t1); dx,dy=math.cos(t2), math.sin(t2)
            p.append((cx+r*dx-W/2,cy+r*dy-H/2,z))
            n.append((math.sin(a)*dx,math.sin(a)*dy,math.cos(a)))
    return mesh.add(p,n)

def circle(mesh,cx,cy,r,z,angle,steps=96):
    t=np.arange(steps)*2*np.pi/steps; a=math.radians(angle)
    return mesh.add(np.column_stack((cx-W/2+r*np.cos(t),cy-H/2+r*np.sin(t),np.full(steps,z))),
                    np.column_stack((np.sin(a)*np.cos(t),np.sin(a)*np.sin(t),np.full(steps,np.cos(a)))))

def create_mesh(include_screen=True):
    m=Mesh()
    # True Z depth: 0.100 body-width thickness; distinct machined bevel geometry.
    rect=(B['x'],B['y'],B['width'],B['height'])
    def body_ring(d,z,angle):
        return rr(m,(rect[0]+d,rect[1]+d,rect[2]-2*d,rect[3]-2*d),B['cornerRadius']-d,z,angle)
    profile=[(8,-106,180,'metal_side'),(3,-103,135,'metal_side'),
             (0,-94,90,'metal_side'),(0,12,90,'metal_side'),
             (1,25,77,'silver_polished'),(3.2,34,61,'silver_polished'),
             (7,41,42,'silver_polished'),(11,45,18,'silver_satin'),
             (17,45.7,0,'silver_satin'),(21.5,44.4,-18,'silver_satin'),
             (25,40,-45,'silver_polished'),(28,34,-65,'silver_polished'),
             (31,31,-52,'graphite_gasket'),(37,32,-8,'graphite_gasket'),
             (44,33,0,'dark_glass')]
    rings=[body_ring(d,z,a) for d,z,a,_ in profile]
    for i in range(len(rings)-1):
        mat=profile[i+1][3]
        if mat=='silver_polished':mat='silver_satin'
        m.strip(rings[i],rings[i+1],mat)
    m.cap(rings[0],(0,0),-106,(0,0,-1),'metal_side')
    sr=rr(m,(S['x'],S['y'],S['width'],S['height']),S['cornerRadius'],33,0)
    m.strip(rings[-1],sr,'dark_glass')
    if include_screen: m.cap(sr,(0,0),33,(0,0,1),'dark_glass')
    # Distinct solid side-key volumes. Front projected dimensions match V1.1.
    for x,y,w,h,r in [(309,904,20,142,7),(309,1083,20,142,7),(1831,1109,20,252,8)]:
        bounds=(x,y,w,h)
        keys=[]
        for d,z,ang in [(1.2,-52,150),(0,-44,90),(0,8,90),(1.6,14,55),(3.2,17,0)]:
            keys.append(rr(m,(x+d,y+d,w-2*d,h-2*d),max(r-d,1),z,ang,10))
        for i in range(len(keys)-1):m.strip(keys[i],keys[i+1],'silver_satin')
        m.cap(keys[-1],(x+w/2-W/2,y+h/2-H/2),17,(0,0,1),'silver_satin')
        m.cap(keys[0],(x+w/2-W/2,y+h/2-H/2),-52,(0,0,-1),'metal_side')
    # Earpiece and recessed optical unit are part of the 3D model.
    ep=rr(m,(1019,321,122,5),2.5,34.1,0,10)
    m.cap(ep,(1080-W/2,323.5-H/2),34.1,(0,0,1),'recess')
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

def export_obj(mesh):
    # Coordinates converted to conventional Y-up, Z-forward, scale 1 unit = 100 px.
    model=ROOT/'model'; model.mkdir(exist_ok=True)
    with (model/'studio-01.obj').open('w',encoding='utf-8') as out:
        out.write('mtllib studio-01.mtl\no Studio-01\n')
        for x,y,z in mesh.v:out.write(f'v {x/100:.6f} {-y/100:.6f} {z/100:.6f}\n')
        for x,y,z in mesh.n:out.write(f'vn {x:.6f} {-y:.6f} {z:.6f}\n')
        current=None
        for a,b,c,mat in mesh.f:
            if current!=mat:out.write(f'usemtl {mat}\n');current=mat
            ids=[int(a)+1,int(c)+1,int(b)+1]
            out.write('f '+' '.join(f'{i}//{i}' for i in ids)+'\n')
    with (model/'studio-01.mtl').open('w',encoding='utf-8') as out:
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
def shade(pos,n,view,mat,panels=PANELS):
    n=n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-7)
    ndv=np.clip(n@view,0,1)
    R=2*ndv[:,None]*n-view
    r,g,b,rough=MAT[mat]
    env=.105+.055*np.clip(R[:,2],0,1)
    reflected=np.zeros(len(pos),np.float32)
    for axis,plane,center,extent,power in panels:
        axes=[a for a in range(3) if a!=axis]
        rv=R[:,axis]
        t=(plane-pos[:,axis])/np.where(np.abs(rv)>1e-5,rv,1e-5)
        hit=pos[:,axes]+t[:,None]*R[:,axes]
        # Softbox edge rolloff models finite roughness, avoiding razor-sharp graphic stripes.
        dist=np.abs((hit-np.array(center,dtype=np.float32))/np.array(extent,dtype=np.float32)*2)
        excess=np.maximum(dist-(1-rough*.22),0)
        soft=np.exp(-np.sum(excess**2,axis=1)/(2*(.10+rough*.85)**2))
        soft*=.4+.6*np.exp(-.45*np.sum(dist**2,axis=1))
        reflected=np.maximum(reflected,power*.54*soft*(t>0)*(np.abs(rv)>1e-5))
    env+=reflected
    metal=mat.startswith('silver') or mat=='metal_side'
    if metal:
        fresnel=.84+.16*(1-ndv)**5
        linear=(env*fresnel*.72+.049+.09*ndv)[:,None]*np.array([r,g,b],dtype=np.float32)
        if mat=='silver_satin':
            # Very faint microfacet anisotropy from machining; tied to world geometry.
            tex=.008*np.sin(pos[:,2]*2.19+pos[:,0]*.13+pos[:,1]*.021)
            linear+=tex[:,None]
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

def render_front():
    # Established anti-aliased alpha is preserved exactly; shaded mesh RGB is new.
    reference=ROOT/'versions/v1.1.0/bezels/front-silver.png'
    target=np.asarray(Image.open(reference).convert('RGBA'))[:,:,3]
    shutil.copyfile(ROOT/'versions/v1.1.0/masks/screen-mask.png',ROOT/'masks/screen-mask.png')
    # 1.5x spatial supersampling smooths small bevel detail and specular boundaries.
    high=render(create_mesh(False),W*3//2,H*3//2,1.5,np.eye(3,dtype=np.float32))
    frame=np.asarray(Image.fromarray(high).resize((W,H),Image.Resampling.LANCZOS)).copy()
    del high
    valid=frame[:,:,3]>0
    missing=(target>0)&~valid
    original_missing=int(missing.sum())
    # Extend mesh color for subpixel edge coverage only, never borrow old RGB.
    for _ in range(4):
        if not missing.any():break
        for dy,dx in [(-1,0),(1,0),(0,-1),(0,1),(-1,-1),(-1,1),(1,-1),(1,1)]:
            sy,sx=np.nonzero(missing)
            if not len(sy):break
            ny=np.clip(sy+dy,0,H-1); nx=np.clip(sx+dx,0,W-1)
            ok=valid[ny,nx]
            frame[sy[ok],sx[ok],:3]=frame[ny[ok],nx[ok],:3]
            valid[sy[ok],sx[ok]]=True; missing[sy[ok],sx[ok]]=False
    if missing.any():raise RuntimeError(f'Unfilled 3D geometry: {missing.sum()} pixels')
    frame[:,:,3]=target
    frame[target==0,:3]=0
    Image.fromarray(frame).save(ROOT/'bezels/front-silver.png',optimize=True)
    print('Front 3D render: 2160x3840; subpixel edge extensions:',original_missing)

def render_angle():
    # Independent three-quarter verification view of the same 3D mesh.
    w,h=1080,1440
    hi=render(create_mesh(True),w*2,h*2,.73,angle_matrix(-10,-28,8))
    a=np.asarray(Image.fromarray(hi).resize((w,h),Image.Resampling.LANCZOS))
    bg=Image.new('RGBA',(w,h),'#18191c')
    bg.alpha_composite(Image.fromarray(a))
    bg.convert('RGB').save(ROOT/'previews/three-quarter-geometry.png')
    print('Three-quarter geometry verification render: 1080x1440')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--front-only',action='store_true')
    args=parser.parse_args()
    mesh=create_mesh(True);export_obj(mesh)
    print('3D mesh:',len(mesh.v),'vertices;',len(mesh.f),'triangles')
    render_front()
    if not args.front_only:render_angle()
