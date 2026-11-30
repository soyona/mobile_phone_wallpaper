"""Deterministic studio-lit metal material pass for Studio-01.
Geometry and transparency come from the SVG-based bezel; no wallpaper pixels are touched.
Requires NumPy and Pillow.
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
D = json.loads((ROOT / "device.json").read_text(encoding="utf-8-sig"))
path = ROOT / D["assets"]["bezel"]
frame = np.asarray(Image.open(path).convert("RGBA")).copy()
alpha = frame[:, :, 3].copy()

b = D["body"]
cx, cy = b["x"] + b["width"]/2, b["y"] + b["height"]/2
hw, hh, r = b["width"]/2, b["height"]/2, b["cornerRadius"]
yy, xx = np.nonzero(alpha)
x = xx.astype(np.float32) + .5 - cx
y = yy.astype(np.float32) + .5 - cy

# Signed distance and the outward normal of the original rounded-rectangle contour.
qx = np.abs(x) - (hw-r)
qy = np.abs(y) - (hh-r)
px, py = np.maximum(qx, 0), np.maximum(qy, 0)
length = np.hypot(px, py)
d = r - (length + np.minimum(np.maximum(qx, qy), 0))
nx = np.where(length > .0001, px/np.maximum(length, .0001), qx >= qy) * np.sign(x)
ny = np.where(length > .0001, py/np.maximum(length, .0001), qy > qx) * np.sign(y)

def gauss(a, center, width):
    return np.exp(-.5*((a-center)/width)**2)

# Cross-section of a satin rail, with narrow polished bevels instead of painted outlines.
rail = (d >= -.75) & (d < 30.0)
j = np.flatnonzero(rail)
u = np.maximum(d[j], 0)
X, Y = x[j]/hw, y[j]/hh
NX, NY = nx[j], ny[j]
base = np.interp(u,
    [0,.9,2.0,3.5,5.0,7.5,11,16,20,22,24,25.5,27.4,29.9],
    [79,110,150,188,179,167,159,157,164,173,123,65,43,23])
# Large key softbox at upper-left, weaker right-side strip fill, soft reflected floor.
key = np.clip(-.78*NX-.63*NY, 0, 1) * (.54+.46*gauss(Y,-.44,.83))
fill = np.clip(.97*NX-.12*NY, 0, 1) * (.31+.69*gauss(Y,.25,.49))
bounce = np.clip(NY,0,1) * (.40+.60*gauss(X,.47,.53))
negative_fill = np.clip(.69*NX+.30*NY,0,1)
# Direction-dependent specular lobe moves across the rounded/chamfered cross-section.
outer_glint = gauss(u, 3.5+.8*NX-.5*NY, 1.10)
inner_glint = gauss(u, 22.0-.45*NX, 1.05)
broad = gauss(u, 12.3, 8.7)
# Subtle elongated light panel variation prevents a uniform chrome outline.
panel = np.clip(-NX,0,1)*gauss(Y,-.55,.36) + np.clip(-NY,0,1)*gauss(X,-.37,.47)
rim_panel = np.clip(NX,0,1)*gauss(Y,.46,.32) + np.clip(NY,0,1)*gauss(X,.51,.44)
reflection = 22*key - 13*negative_fill + 11*fill + 4*bounce + 14*panel - 5*np.clip(Y,0,1)
polished = outer_glint*(43*key+25*fill+16*bounce+36*panel+24*rim_panel) + inner_glint*(56*key+25*fill+16*bounce+17*panel+11*rim_panel)
# Controlled, directionally brushed microtexture on satin rail, at native 4K scale.
arc = np.where(np.abs(NX) >= np.abs(NY), yy[j], xx[j]).astype(np.float32)
grain = (np.sin(u*8.10+arc*.016) + .48*np.sin(u*17.3+arc*.039)) * 1.32 * broad
brightness = np.clip(base+reflection*broad+polished+grain, 0, 248)
# Neutral silver, subtly cool fill and neutral-white highlights.
cool = np.clip(1.4+2.2*fill-1.0*key, 0, 4)
rgb = np.column_stack((brightness-cool, brightness, brightness+cool*1.25))
frame[yy[j],xx[j],:3] = np.rint(np.clip(rgb,0,255)).astype(np.uint8)

# Shaded physical side buttons, preserving their exact silhouette.
keys = (d < -.75) & (((xx>=309)&(xx<=328)&(yy>=903)&(yy<=1226)) |
                      ((xx>=1831)&(xx<=1851)&(yy>=1108)&(yy<=1362)))
k = np.flatnonzero(keys)
outside = -d[k]
button = np.interp(outside,[0,1.2,3,5.6,8,10,12],[87,120,168,183,144,80,57])
button += 10*np.clip(-nx[k],0,1)
# Button caps roll into shadow; the softly lit center remains satin silver.
center_y = np.where(xx[k] < cx, np.where(yy[k]<1060,975,1154),1235)
half_len = np.where(xx[k] < cx,70,125)
tip = np.clip((np.abs(yy[k]-center_y) - (half_len-7))/7, 0, 1)
button -= 22*tip
frame[yy[k],xx[k],:3] = np.rint(np.clip(np.column_stack((button-2,button,button+3)),0,255)).astype(np.uint8)

assert np.array_equal(alpha, frame[:,:,3]), "geometry/alpha changed"
Image.fromarray(frame).save(path, optimize=True)
print(f"Material pass complete: {path.name}; {len(j)} rail pixels; alpha unchanged.")
