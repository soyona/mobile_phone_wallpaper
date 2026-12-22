from pathlib import Path
import json,sys,zipfile,subprocess as sp
import numpy as np
from PIL import Image
import imageio_ffmpeg
M=Path(__file__).resolve().parent
S=M.parents[2]/'wallpapers/02'
D=M.parents[4]/'.tmp/B1218/云蚀/星空'
D.mkdir(exist_ok=True,parents=True)
ff=imageio_ffmpeg.get_ffmpeg_exe()
base=Image.open(S/'iPhone_8K.png').convert('L')
def smooth(t):
    t=np.clip(t,0,1)
    return t*t*(3-2*t)
# Projected contours ordered from the horizon to the foreground
curves=[
[1088,1083,1110,1135,1101,1076,1084,1093,1110,1100,1090,1080,1070],
[1100,1118,1155,1173,1152,1120,1106,1086,1040,1002,973,970,995],
[1210,1200,1180,1160,1140,1137,1110,1081,1034,997,976,973,1001],
[1143,1152,1186,1220,1246,1264,1280,1300,1310,1322,1320,1308,1280],
[1305,1290,1282,1298,1320,1350,1388,1400,1380,1360,1340,1320,1315],
[1420,1440,1450,1470,1490,1510,1530,1550,1570,1580,1590,1610,1640]]
X=np.arange(0,856,4)+2
Y=np.arange(900,1852,4)[:,None]+2
ridges=[np.interp(X,np.linspace(0,856,len(c)),c) for c in curves]
# Trace the valley against the original 856 px reference.
rx=[0,42,68,92,113,139,162,183,213,231,250,281,306,340,365,393,430,465,500]
ry=[1092,1082,1087,1084,1092,1106,1114,1121,1130,1132,1127,1116,1104,1085,1086,1077,1084,1092,1094]
ridges[0]=np.interp(X,rx,ry)
ridges[1]=np.interp(X,[0,80,155,220,290,355,400,445,500,550,610,655,690,720,755,780,820,856],
[1110,1140,1179,1162,1141,1136,1136,1125,1100,1067,1022,999,989,975,965,968,979,995])
def lighting(mx,my,phase):
    az=(mx-428)*.00165
    alt=max(.01,(1130-my)*.00093)
    field=np.zeros((len(Y),len(X)))
    flux=(.5+.5*np.cos(phase))**.55*smooth((1220-my)/215)
    for i,r in enumerate(ridges):
        slope=np.gradient(r,4)+.17*np.sin(X/23+i)*np.exp(-((Y-r)/65)**2)
        # Project intervening ridges along the moon direction.
        vis=np.ones_like(field)
        for j,b in enumerate(ridges[:i]):
            depth=86*(i-j)
            horizon=np.interp(X+depth*np.tan(az),X,b)
            # Penumbra descends over the receiving slope as altitude increases.
            clearance=horizon+depth*np.tan(alt)/np.cos(az)-Y
            vis*=smooth(.5+clearance/(19+.065*depth))
        off=Y-r
        tilt=.75*np.tanh(off/62)
        dot=(slope*np.sin(az)*np.cos(alt)+np.sin(alt)-tilt*np.cos(az)*np.cos(alt))/np.sqrt(1+slope**2+tilt**2)
        lit=vis*np.maximum(dot,0)
        edge=np.exp(-(off/30)**2)
        valley_weight=np.exp(-((X-212)/140)**2-((Y-1130)/65)**2)
        ambient=.285+.21*np.exp(-i*.46)+.14*edge*np.exp(-i*.34)
        relief=[.79,1.03,1.05,.97,.88,.8][i]
        level=ambient+relief*flux*(.09+4.6*lit/(1+2.8*valley_weight)+edge*vis*.82)
        weight=smooth((off+24)/40) if i else 1
        field=field*(1-weight)+weight*level
    valley=np.exp(-((X-212)/160)**2-((Y-1130)/80)**2)
    field+=valley*(.025+.13*flux)*np.exp(-((X-mx)/245)**2)
    field-=valley*.88*np.maximum(field-.78,0)
    return field*(1-.15*smooth((Y-1270)/410))
def terrain(k):
    return np.asarray(base.resize((int(856*k),int(1852*k)),Image.Resampling.LANCZOS),dtype='f')[int(900*k):]

# Stable subpixel positions, independent scintillation and lunar extinction.
rng=np.random.default_rng(1218)
sx,sy=rng.uniform([8,10],[848,1080],(490,2)).T
keep=sy<np.minimum.reduce([np.interp(sx,X,r) for r in ridges])-28
# Broad clear areas and small fields, away from the clock.
density=.78+.14*np.sin(sx/92+sy/133)+.12*np.cos(sy/79-sx/214)
keep &= rng.random(len(sx)) < density
sx,sy=sx[keep],sy[keep]
rank=rng.random(len(sx))
mag=np.interp(rank,[0,.68,.97,1],[.01,.125,.6,1])
amp=np.select([rank<.68,rank<.97],[.035,.22],default=.32)
offset,rate=rng.uniform(0,6.28,(2,len(sx)))
def star_kernel(k):
    d=int(3*k)
    dy,dx=np.mgrid[-d:d+1,-d:d+1].reshape(2,-1,1)
    x=(sx*k).astype(int)+dx
    y=(sy*k).astype(int)+dy
    rr=((x+.5)/k-sx)**2+((y+.5)/k-sy)**2
    return y,x,np.exp(-rr/(2*(.52+.49*mag)**2))
kernels={k:star_kernel(k) for k in (1,2.5)}
def sky(a,k,n,mx,my,phase,lock):
    y,x,kernel=kernels[k]
    sec=min(n,349)/60
    wave=offset+sec*(2.0+rate*1.75)
    flicker=1+amp*smooth((349-n)/(12 if lock else 58))*(.74*np.sin(wave)+.26*np.sin(2.21*wave))
    quiet=1-.7*np.exp(-((sy-284)/165)**2-((sx-428)/340)**4)
    distance=np.hypot(sx-mx,sy-my)
    light=(1+np.cos(phase))*.5
    fade=smooth((distance-81)/42)*(1-.65*light*np.exp(-(distance/242)**2))
    power=(49+135*mag)*quiet*flicker*fade*(1-.19*light)
    np.maximum.at(a,(y,x),np.minimum(255,kernel*power+.5).astype('uint8'))

# Static camera and full moon. Texture the sphere on a supersampled grid.
MX,MY=542,779
sys.path.insert(0,str(M.parent))
from lunar import lunar_plate
# Advect one optical-depth field. The upper wisps are thinner than the central bank.
def atmosphere():
    rng=np.random.default_rng(121871)
    w,h=2750,1000
    y,x=np.ogrid[:h,:w]
    x=(x.astype('f')+.5)/2.5-MX
    y=(y.astype('f')+.5)/2.5-200
    def noise(a,b):
        grid=rng.standard_normal((round(400/b),round(1100/a))).astype('f')
        return np.asarray(Image.fromarray(grid).resize((w,h),Image.Resampling.BICUBIC))
    f=sum(a*noise(dx,dy) for a,dx,dy in [(1,83,34),(.6,40,14),(.35,18,7),(.21,8,3),(.13,3,1.6),(.055,1,.8)])
    z=y+.245*x+4*np.sin(.034*x)+6*f
    edge=29+.88*z+13*f+8*np.sin(z*.075)
    bank=3.8*smooth((edge-x+27)/52)*np.exp(-((z-4)/66)**4)
    wisps=1.07*np.exp(-((z-50)/7)**2)*smooth((105-x+8*f)/61)+.85*np.exp(-((z+57)/9)**2)*smooth((72-x+10*f)/62)
    depth=(bank+wisps)*np.exp(.54*f)*smooth((156-np.abs(y))/48)
    trans=np.exp(-depth)
    return Image.fromarray(trans.astype('f')),Image.fromarray((np.sqrt(trans)*(1-trans)*np.clip(.7+.2*f+.34*noise(.9,.9),0,2)).astype('f'))
tr,edge=atmosphere()
def sample(field,dx,k):
    scale=2.5/k
    return np.asarray(field.transform((int(856*k),int(400*k)),Image.Transform.AFFINE,
        (scale,0,dx*2.5,0,scale,0),Image.Resampling.BILINEAR))
direct=lighting(MX,MY,0)
ambient=lighting(MX,MY,np.pi)
# Penumbra: filter the same optical field and project at different depths.
from PIL import ImageFilter
soft=np.array(tr.point(lambda p:p*255).convert('L').filter(ImageFilter.GaussianBlur(64)).resize((1100,400)),float)/255
shadow_y=np.clip((209+.17*(Y-1080)+10*np.sin(X/71)).astype(int),0,399)
shadow_x=MX-31+.185*(X-440)+.04*(Y-1150)
def assets(k):
    y,x=np.ogrid[:int(400*k),:int(856*k)]
    scatter=152*np.exp(-np.hypot((x+.5)/k-MX,(y+.5)/k-200)/92)
    return terrain(k),lunar_plate(k),scatter.astype('f')
# Derive both display resolutions from one plate, including the half-pixel vertical offset.
high=assets(2.5)
canvas=Image.new('L',(2140,4630))
canvas.paste(Image.fromarray(high[1].astype('uint8')),(1130,round(579*2.5)+275))
down=np.array(canvas.resize((856,1852),Image.Resampling.LANCZOS).crop((452,689,632,869)))
yy,xx=np.ogrid[:400,:856]
low=(terrain(1),down,(152*np.exp(-np.hypot(xx+.5-MX,yy+.5-200)/92)).astype('f'))
# Regenerate the approved still from the parent plate. Bake only the outer sky;
# all animated sparks are rendered before the moving cloud transmittance.
src=np.array(Image.open(M.parent/'still.png').convert('L'))
yy,xx=np.mgrid[:450,:450]+.5-225
disc=np.hypot(xx,yy)<204
src[1723:2173,1130:1580][disc]=high[1][disc]
out=src.copy()
catalog=[]
rng=np.random.default_rng(541218)
W,H=src.shape[1],src.shape[0]
scale=2.5
def add(x,y,energy,width):
    # Cloud silhouette, lunar disc, ridge and time have priority.
    if x<5 or x>851 or y<6 or y>930: return
    if y>620 and x<580 and y<895: return
    r=np.hypot(x-542,y-779)
    fade=np.clip((r-115)/165,0,1)*np.clip((940-y)/130,0,1)
    quiet=1-.82*np.exp(-((y-281)/143)**2-((x-428)/350)**4)
    b=energy*fade*quiet
    if b<8: return
    u=x*scale;v=y*scale
    iy,ix=int(v),int(u)
    lo=9
    view=out[iy-lo:iy+lo+1,ix-lo:ix+lo+1]
    if np.max(src[iy-5:iy+6,ix-5:ix+6])>0:return
    yy,xx=np.mgrid[iy-lo:iy+lo+1,ix-lo:ix+lo+1]+.5
    rr=(xx-u)**2+(yy-v)**2
    val=np.rint(b*np.exp(-rr/(2*(scale*width)**2)))
    catalog.append((x,y,b,width))
    np.maximum(view,val.astype('uint8'),out=view)
# An interrupted oblique stream with dark gaps, plus a sparse wider field.
for _ in range(540):
    x=rng.uniform(0,856); y=rng.uniform(0,945)
    f=rng.random()**4
    add(x,y,35+113*f,.38+.42*f)
for cx,cy,spread,depth,num in [(64,674,86,38,125),(185,576,96,37,192),(324,536,66,23,98),(553,446,82,29,140),(707,348,62,35,66),(800,251,65,28,82)]:
    for _ in range(num):
        a,b=rng.normal(size=2)
        x=cx+spread*a
        y=cy-.52*spread*a+depth*b
        f=rng.random()**5
        add(x,y,23+82*f,.31+.35*f)
for x,y,p,w in [(92,622,219,1.13),(212,516,189,1.04),(231,540,149,.85),(297,572,183,.94),(375,506,208,1.07),(531,411,182,.96),(662,395,222,1.18),(728,319,156,.94),(777,192,223,1.05),(117,143,204,1.03),(71,350,181,.94),(620,112,174,.83),(738,606,204,.99),(322,91,140,.8),(42,789,179,.95)]:
    add(x,y,p,w)

still=Image.fromarray(out)
cx,cy,energy,width=np.array(catalog).T
rand=np.random.default_rng(141218)
phi=rand.uniform(0,2*np.pi,len(cx))
freq=rand.uniform(.32,1.22,len(cx))
amp2=np.interp(energy,[0,40,105,170,240],[.018,.035,.22,.32,.28])
rows,cols=np.mgrid[-4:5,-4:5].reshape(2,-1,1)
rows=rows+cy.astype(int)
cols=cols+cx.astype(int)
rr=(cols+.5-cx)**2+(rows+.5-cy)**2
blur=width**2+.075
profiles=np.exp(-rr/(2*blur))*width**2/blur
def starlight(a,u,lock):
    # Intrinsic brightness changes continuously and settles at the still value.
    elapsed=u*(1.02 if lock else 5.65)
    wave=phi+2*np.pi*freq*elapsed
    gain=1+amp2*smooth((1-u)/.22)*(.75*np.sin(wave)+.25*np.sin(wave*1.69+phi))
    power=np.clip(profiles*(energy*gain)+.5,0,255).astype('uint8')
    np.maximum.at(a,(rows,cols),power)

def frame(n,lock=False):
    k=1
    u=min(1,n/339)
    # Moderate ease out, no repeated fade or camera motion.
    dx=26+170*(u+.12*u*u*(1-u)+.88*u**7*(1-u))
    src,moon,scatter=low
    a=np.zeros((int(1852*k),int(856*k)),np.uint8)
    sky(a,k,323+26*u if lock else u*349,MX,MY,0,lock)
    sx0=shadow_x+dx
    ix=sx0.astype(int)
    visibility=soft[shadow_y,ix]*(ix+1-sx0)+soft[shadow_y,ix+1]*(sx0-ix)
    field=ambient+(direct-ambient)*(.07+.93*visibility)
    gain=np.asarray(Image.fromarray(field.astype('f')).resize(src.shape[::-1],Image.Resampling.BILINEAR))
    a[int(900*k):]=np.minimum(255,src*gain+.5)
    top=round((MY-200)*k)
    patch=a[top:top+int(400*k)]
    starlight(a,u,lock)
    l=int((MX-90)*k); b=int(110*k)
    patch[b:b+len(moon),l:l+len(moon)]=moon
    opacity=sample(tr,dx,k)
    halo=sample(edge,dx,k)*scatter
    sky_part=patch[:int(337*k)]
    sky_part[:]=np.clip(sky_part*opacity[:len(sky_part)]+halo[:len(sky_part)]+.5,0,255)
    return Image.fromarray(a)
keys=np.linspace(0,339,14)
def preview():
    sheet=Image.new('L',(7*158,2*340),20)
    crop=Image.new('L',(4*302,2*232),20)
    for i,n in enumerate(keys):
        im=frame(n,lock=True)
        sheet.paste(im.resize((156,338)),(158*(i%7),340*(i//7)))
        if i in [0,2,4,6,8,10,12,13]:
            j=i//2 if i<13 else 7
            crop.paste(im.crop((392,664,692,894)),(302*(j%4),232*(j//4)))
    sheet.save(D/'keys.png')
    crop.save(D/'detail.png')
def encode(file,frames):
    with sp.Popen([ff,'-loglevel','error','-y','-f','rawvideo','-pix_fmt','gray','-s','856x1852','-r','60','-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:v','libx264','-preset','veryfast','-crf','8','-movflags','+faststart',str(M/file)],stdin=sp.PIPE) as p:
        for im in frames: p.stdin.write(im.tobytes())
        p.stdin.close()
        if p.wait(): raise RuntimeError('encode')
if __name__=='__main__':
    print(len(catalog),'additional stars')
    preview()
    still.convert('RGB').save(D/'proof.png')
    if 'test' in sys.argv: sys.exit()
    still.convert('RGB').save(M/'still.png')
    pics=[frame(n,lock=True) for n in keys]
    encode('key.mp4',(pics[min(13,max(0,i-72))] for i in range(159)))
    encode('master.mp4',(frame(n) for n in range(360)))
    (M/'motion.json').write_text(json.dumps(dict(master='master.mp4',still='still.png',prearranged='key.mp4'),indent=2)+'\n')

