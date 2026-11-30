"""Validate V2.0 mesh and pixel compatibility with V1.1."""
from pathlib import Path
import numpy as np
from PIL import Image
b=Path(__file__).resolve().parent.parent
v=b/'versions/v1.1.0'
f=np.asarray(Image.open(b/'bezels/front-silver.png'))
o=np.asarray(Image.open(v/'bezels/front-silver.png'))
m=np.asarray(Image.open(b/'masks/screen-mask.png'))
m0=np.asarray(Image.open(v/'masks/screen-mask.png'))
p=np.asarray(Image.open(b/'previews/front-silver-demo.png'))
p0=np.asarray(Image.open(v/'previews/front-silver-demo.png'))
assert f.shape==o.shape==(3840,2160,4)
assert p.shape==(3840,2160,3)
assert np.array_equal(f[:,:,3],o[:,:,3])
assert np.array_equal(m,m0)
inside=(m==255)&(f[:,:,3]==0)
assert np.array_equal(p[inside],p0[inside])
print("PASS: 4K, exact legacy alpha/mask, all fully visible wallpaper pixels.")
vertices,norms,faces=[],[],[]
for line in (b/'model/studio-01.obj').read_text().splitlines():
    if line.startswith('v '):vertices.append([float(x) for x in line.split()[1:]])
    elif line.startswith('vn '):norms.append([float(x) for x in line.split()[1:]])
    elif line.startswith('f '):faces.append([int(x.split('//')[0])-1 for x in line.split()[1:]])
vv,nn,ff=map(np.array,(vertices,norms,faces))
assert np.isfinite(vv).all() and np.isfinite(nn).all()
assert ff.min()>=0 and ff.max()<len(vv)
assert np.ptp(vv[:,2])>1.4
geo=np.cross(vv[ff[:,1]]-vv[ff[:,0]],vv[ff[:,2]]-vv[ff[:,0]])
assert np.all(np.linalg.norm(geo,axis=1)>1e-8)
assert np.all((geo*nn[ff].mean(1)).sum(1)>=-1e-6)
print(f"PASS: real 3D mesh, {len(vv)} vertices, {len(ff)} triangles, signed normals and nonzero Z depth.")
