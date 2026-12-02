"""Build the independent hand overlay from a calibrated chroma-key grip asset.
The green placeholder is discarded; the existing Studio-01 bezel is never altered.
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT=Path(__file__).resolve().parent.parent
D=json.loads((ROOT/'device.json').read_text(encoding='utf-8-sig'))
SC=json.loads((ROOT/'scenes.json').read_text(encoding='utf-8-sig'))
v=SC['views']['handheld']; W,H=SC['canvas']
with Image.open(ROOT/v['source']) as im:
    a=np.array(im.convert('RGBA'))
r,g,b=a[:,:,:3].astype(np.float32).transpose(2,0,1)
# Key matte and a one-source-pixel choke remove the colored fringe.
keep=np.clip((r-g-6)/20,0,1)*np.clip((r-b-7)/20,0,1)
alpha=np.rint(a[:,:,3]*keep).astype(np.uint8)
alpha[alpha<16]=0
matte=Image.fromarray(alpha).filter(ImageFilter.MinFilter(3))
alpha=np.asarray(matte).copy()
# Reconstruct edge RGB only from uncontaminated interior skin. A normalized
# weighted blur avoids both chroma spill and black from transparent pixels.
core=np.asarray(matte.filter(ImageFilter.MinFilter(13)))
weights=((core>=220)&(r-g>25)&(r-b>20)).astype(np.float32)

def weighted_color(rgb,weight,radius):
    # Three floating-point box passes approximate a Gaussian. Keeping the
    # normalized convolution in float avoids chroma banding at low coverage.
    q=np.concatenate((weight[:,:,None],rgb.astype(np.float32)*weight[:,:,None]),axis=2)
    radius=max(1,round(radius)); width=2*radius+1
    for _ in range(3):
        for axis in (0,1):
            pad=[(0,0)]*3; pad[axis]=(radius,radius)
            z=np.pad(q,pad,mode='constant')
            prefix=np.cumsum(z,axis=axis,dtype=np.float64)
            pad[axis]=(1,0); prefix=np.pad(prefix,pad,mode='constant')
            hi=[slice(None)]*3; lo=hi.copy(); hi[axis]=slice(width,None); lo[axis]=slice(None,-width)
            q=((prefix[tuple(hi)]-prefix[tuple(lo)])/width).astype(np.float32)
    den=q[:,:,0]*255
    col=np.clip(q[:,:,1:]/np.maximum(q[:,:,:1],1e-6),0,255)
    return col,den

def antialias_matte(rgba, radius=1.15):
    """Reconstruct smooth subpixel hand coverage without blurring skin texture."""
    old=rgba[:,:,3].copy()
    matte=Image.fromarray(old)
    blurred=np.asarray(matte.filter(ImageFilter.GaussianBlur(radius)),dtype=np.float32)/255
    t=np.clip((blurred-.025)/.95,0,1)
    coverage=np.rint(255*t).astype(np.uint8)
    outer=np.asarray(matte.filter(ImageFilter.MaxFilter(5)))
    inner=np.asarray(matte.filter(ImageFilter.MinFilter(5)))
    edge=(outer>0)&(inner<245)
    # Only the silhouette is modified. Translucent edge RGB is extended from
    # the local opaque hand, not from the green key or from transparent black.
    donor=(np.asarray(matte.filter(ImageFilter.MinFilter(5)))>=220).astype(np.float32)
    color,weight=weighted_color(rgba[:,:,:3],donor,4)
    recolor=edge&(coverage>0)&(weight>1)&((old<225)|(coverage>old))
    rgba[recolor,:3]=np.rint(color[recolor]).astype(np.uint8)
    rgba[:,:,3][edge]=coverage[edge]
    rgba[(rgba[:,:,3]==0)]=0
    return rgba


color,weight=weighted_color(a[:,:,:3],weights,6)
edge=(alpha>0)&(core<220)&(weight>2)
a[edge,:3]=np.rint(color[edge]).astype(np.uint8)
a[:,:,3]=alpha
a[alpha==0]=0
s=v['deviceScale']; ox,oy=v['deviceOffset']; x0,y0,x1,y1=v['keyPhoneBounds']
# Match the true straight body rails, not the wider button/antialias bounds.
body=D['body']; sx=body['width']*s/(x1-x0); sy=body['height']*s/(y1-y0)
assert abs(sx/sy-1)<.02, 'Grip aspect does not match device'
tx=ox+body['x']*s-x0*sx; ty=oy+body['y']*s-y0*sy
transform=(1/sx,0,-tx/sx,0,1/sy,-ty/sy)
# Complete the palm behind the two lower corners. The calibrated contour follows
# the hand silhouette; the phone itself covers the interior of this underlay.
# Soft local skin color is propagated under the phone without cloning green pixels.
shape=Image.new('L',(a.shape[1],a.shape[0])); draw=ImageDraw.Draw(shape)
draw.polygon([(114,1000),(648,1000),(665,1100),(665,1170),(171,1170),(151,1150),(137,1130),(123,1110),(108,1090),(93,1070),(114,1050)],fill=255)
shape=np.asarray(shape.filter(ImageFilter.GaussianBlur(.85)),dtype=np.float32)
under=np.zeros_like(a)
valid_skin=(weights>0).astype(np.float32)
valid_skin[:970]=0
# Small radius for local continuity; larger radius only supplies hidden interior.
colors=np.zeros_like(a[:,:,:3],dtype=np.float32); known=np.zeros(a.shape[:2],dtype=bool)
for radius in (18,38,72):
    col,den=weighted_color(a[:,:,:3],valid_skin,radius)
    valid=(den>3)&~known
    colors[valid]=col[valid]; known|=valid
# Match colors to the palm below the old slab's bottom edge, rather than
# letting left/right finger colors leak into the horizontal contact strip.
ys,xs=np.indices(alpha.shape)
palm_weights=valid_skin.copy(); palm_weights[:1145]=0
palm_color,palm_den=weighted_color(a[:,:,:3],palm_weights,32)
palm_zone=np.clip((ys-1080)/35,0,1)*np.clip((xs-132)/36,0,1)*np.clip((630-xs)/36,0,1)
palm_zone*=np.clip(palm_den/12,0,1)
colors=colors*(1-palm_zone[:,:,None])+palm_color*palm_zone[:,:,None]
# Feather the original skin into the reconstructed area over a broad band.
# The output is one continuous rear skin matte, without a former slab line.
fill=np.clip(shape/255,0,1)*known
source_alpha=alpha.astype(np.float32)/255
deep=np.asarray(matte.filter(ImageFilter.MinFilter(35)).filter(ImageFilter.GaussianBlur(7)),dtype=np.float32)/255
blend=fill*(1-deep)
rear_arr=a.copy()
rear_arr[:,:,:3]=np.rint(a[:,:,:3].astype(np.float32)*(1-blend[:,:,None])+colors*blend[:,:,None]).astype(np.uint8)
rear_arr[:,:,3]=np.rint(255*np.maximum(source_alpha,fill)).astype(np.uint8)
# Clear the former straight key cutoff at the left palm silhouette. Match the
# diagonal skin edge and anti-alias the transition rather than leaving a spur.
contour=np.interp(ys,[1048,1070,1090,1110,1130,1150],[70,89,105,120,135,150])
trim=(ys>=1048)&(ys<=1150)&(xs<175)
contour_alpha=np.rint(255*np.clip((xs-contour+.5)/1.5,0,1)).astype(np.uint8)
rear_arr[:,:,3][trim]=np.minimum(rear_arr[:,:,3][trim],contour_alpha[trim])
rear_arr[rear_arr[:,:,3]==0]=0
rear_arr=antialias_matte(rear_arr)
rear=Image.fromarray(rear_arr)
rear=rear.transform((W,H),Image.Transform.AFFINE,transform,Image.Resampling.BICUBIC)
rear.save(ROOT/v['handUnderlay'],optimize=True)
# Only the actual fingertips and thumb are in front of the phone. The lower
# palm remains behind the device, so no former placeholder edge can cover it.
grip=((xs<175)&(ys<1065))|((xs>590)&(ys<900))
front=a.copy(); front[:,:,3]=np.where(grip,alpha,0)
front[front[:,:,3]==0]=0
front=antialias_matte(front)
hand=Image.fromarray(front).transform((W,H),Image.Transform.AFFINE,transform,Image.Resampling.BICUBIC)
# Keep the foreground at the real phone silhouette; exterior skin is already
# present in the rear hand. The 2px dilation preserves antialiased contact.
with Image.open(ROOT/D['assets']['bezel']) as im:
    frame=np.asarray(im.convert('RGBA'))[:,:,3]
with Image.open(ROOT/D['assets']['mask']) as im:
    mask=np.asarray(im.convert('L'))
body_alpha=Image.fromarray(np.maximum(frame,mask)).resize((round(W*s),round(H*s)),Image.Resampling.LANCZOS)
placed=Image.new('L',(W,H)); placed.paste(body_alpha,(ox,oy))
clip=np.asarray(placed.filter(ImageFilter.MaxFilter(5)),dtype=np.float32)/255
front=np.asarray(hand).copy(); front[:,:,3]=np.rint(front[:,:,3]*clip).astype(np.uint8)
front[front[:,:,3]==0]=0
hand=Image.fromarray(front); hand.save(ROOT/v['handOverlay'],optimize=True)
print('Built handheld chroma-key overlay:',hand.size,hand.getchannel('A').getbbox())
