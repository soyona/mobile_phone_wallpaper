"""Independent 03C material proof. No changes to the motion master."""
from pathlib import Path
import numpy as np
from PIL import Image
M=Path(__file__).resolve().parent
D=M.parents[3]/'.tmp/B1218/云蚀'
def lunar_plate(k=2.5):
    n=int(180*k)
    y,x=(np.mgrid[:n,:n]+.5-n/2)/(81*k)
    r=np.hypot(x,y)
    z=np.sqrt(np.maximum(0,1-r*r))
    rng=np.random.default_rng(12182026)
    def noise(size):
        a=rng.normal(size=(size,size)).astype('f')
        return np.asarray(Image.fromarray(a).resize((n,n),Image.Resampling.BICUBIC))
    def ease(x):
        u=np.clip(x,0,1)
        return u*u*(3-2*u)
    def project(lat,lon):
        a,b=np.radians([lat,lon])
        return np.cos(a)*np.sin(b),-np.sin(a),np.cos(a)*np.cos(b)
    # Stylized near-side basins. Spherical distance foreshortens limb features.
    rough=noise(16)*.027+noise(34)*.015+noise(77)*.018+noise(147)*.009
    nx=x+noise(13)*.015
    ny=y+noise(16)*.015
    def basin(lat,lon,radius):
        a,b,c=project(lat,lon)
        d=np.sqrt((nx-a)**2+(ny-b)**2+(z-c)**2)
        return ease(.5+(np.radians(radius)-d+rough)/.099)
    sea=np.zeros_like(x)
    for lat,lon,radius,weight in [
        (33,-16,18.5,1),(34,-31,10,.85),(43,-32,6,.9),
        (16,-44,16,.78),(5,-49,14,.87),(-4,-40,10,.86),
        (14,-29,9,.81),(5,-23,9,.75),(-4,-16,9,.9),
        (-21,-17,12,.94),(-24,-39,6.6,.83),
        (28,17,11.4,.96),(9,31,13.7,1.08),(13,20,6,.98),
        (17,59,8.9,1.12),(-7,51,10.8,1),(-15,35,6.1,.94),
        (56,-22,5.4,.78),(56,-8,4.3,.77),(56,6,4.5,.78),(55,18,5,.77),
        (50,31,4.5,.76),(38,39,5.3,.73),(2,64,4,.8),(-3,1,3.7,.68)]:
        sea=np.maximum(sea,weight*basin(lat,lon,radius))
    rock=13*noise(11)+10*noise(29)+7*noise(65)+7*noise(148)
    value=196-74*sea+rock*(1-.08*sea)
    # Highlands between Imbrium and the western plains.
    value+=49*basin(12,-21,6)+19*basin(21,-35,4)
    def crater(lat,lon,radius,reach,strength):
        nonlocal value
        a,b,c=project(lat,lon)
        d=np.sqrt((x-a)**2+(y-b)**2+(z-c)**2)
        angle=np.arctan2(y-b,x-a)
        rays=np.zeros_like(x)
        for theta in rng.uniform(-np.pi,np.pi,17):
            rays+=np.maximum(0,np.cos(angle-theta))**rng.integers(420,2700)*rng.uniform(.2,1)
        value+=strength*(np.exp(-(d/(radius*2.6))**2)*.45+
            .9*np.exp(-((d-radius)/.006)**2)-.52*np.exp(-(d/(radius*.62))**2)
            +rays*np.exp(-d/reach)*(.85+.3*noise(85)))
    for args in [(-43,-11,.024,.36,66),(10,-20,.027,.18,66),(8,-31,.011,.12,42),
                 (24,-47,.012,.09,78),(17,47,.013,.08,44),(-9,-60,.018,.08,46)]:
        crater(*args)
    # Fine silver grain, tied to the same surface in every exposure.
    grain=rng.standard_normal(x.shape)
    value=value*(.9+.1*z)+grain*(26+10*sea)
    return (np.clip(value,0,252)*ease((1-r)*81*k+.5)).astype('uint8')
if __name__=='__main__':
    old=Image.open(M/'still.png').convert('L')
    new=old.copy()
    x0,y0=1130,1723
    v=np.array(old.crop((x0,y0,x0+450,y0+450)))
    y,x=np.mgrid[:450,:450]+.5-225
    mask=np.hypot(x,y)<204
    v[mask]=lunar_plate()[mask]
    new.paste(Image.fromarray(v),(x0,y0))
    new.convert('RGB').save(D/'月面静帧.png')
    proof=Image.new('L',(1000,500))
    for i,src in enumerate([old,new]):
        proof.paste(src.crop((1105,1698,1605,2198)),(500*i,0))
    proof.save(D/'月面对比.png')
    new.resize((512,1108),Image.Resampling.LANCZOS).save(D/'月面预览.png')
