"""Lock-screen regression: local pixels, projection and publication integration."""
import importlib.util
from pathlib import Path
import tempfile
import numpy as np
from PIL import Image
import lockscreen

ROOT=Path(__file__).resolve().parent.parent
def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'source'/f'{name}.py')
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def main():
    scene=load('compose-scenes')
    pub=load('compose-publication')
    w,h=scene.DISPLAY
    layout=lockscreen.CONFIG['layout']
    assert .03 <= layout['statusY'] <= .036 and layout['accountCenter'][1] == layout['statusY']
    screen=lockscreen.DEVICE['screen']
    with Image.open(ROOT/lockscreen.DEVICE['assets']['mask']) as im:
        mask=np.asarray(im.convert('L').crop((screen['x'],screen['y'],screen['x']+w,screen['y']+h)))
    for shade in ('#080808','#eeeeee'):
        base=Image.new('RGB',(w,h),shade)
        assert lockscreen.apply(base) is base
        actual=lockscreen.apply(base,screen_mode='lockscreen')
        a,b=np.asarray(actual),np.asarray(base)
        delta=np.any(a!=b,axis=2)
        for x,y in [layout["accountCenter"],(layout["statusRight"]-.09,layout["statusY"]),layout["dateCenter"],layout["timeCenter"],*layout["shortcutCenters"]]:
            assert delta[round((y-.025)*h):round((y+.025)*h),round((x-.10)*w):round((x+.10)*w)].any(), (shade,x,y)
        assert not np.any(delta & (mask < 255)), "Overlay crosses screen or camera safe area"
        right=round(w*layout["statusRight"])
        cy=round(h*layout["statusY"])
        sizes=layout["statusIconSizes"]
        gap=layout["statusGap"]
        left=right-sum(v[0] for v in sizes.values())-2*gap
        for name in ("signal","wifi","battery"):
            iw,ih=sizes[name]
            yy,xx=np.nonzero(delta[:round(.07*h),left:left+iw])
            assert len(xx) and xx.min()==0 and xx.max()==iw-1, name
            assert abs((yy.min()+yy.max())/2-cy)<=1, name
            assert yy.max()-yy.min()+1==ih, name
            assert not delta[:round(.07*h),left+iw:left+iw+gap].any(), name
            left+=iw+gap
        aperture=lockscreen.DEVICE["cameraAssembly"]["aperture"]
        status_left=right-sum(v[0] for v in sizes.values())-2*gap
        aperture_left=aperture["x"]-screen["x"]
        aperture_right=aperture_left+aperture["width"]
        aperture_top=aperture["y"]-screen["y"]
        aperture_bottom=aperture_top+aperture["height"]
        assert abs(cy-(aperture_top+aperture["height"]/2))<=2
        assert aperture_right+30 <= status_left
        ay,ax=np.nonzero(delta[:round(.07*h),:aperture_left])
        assert len(ax) and ax.max()+30<=aperture_left
        dy,dx=np.nonzero(delta[round(.07*h):round(.16*h),int(.25*w):int(.75*w)])
        assert len(dy) and dy.min()+round(.07*h)>=aperture_bottom+30

        assert not delta[round(.4*h):round(.8*h)].any()
        assert not np.array_equal(a,np.asarray(lockscreen.apply(base,screen_mode='lockscreen',account='Other',date='Tue Apr 23',time='11:30')))
    with tempfile.TemporaryDirectory() as temp:
        src=Path(temp)/'test.png'
        Image.new('RGB',(2160,3840),'#506080').save(src)
        for view in ('front','three-quarter','three-quarter-mirror','fan-left','fan-right','flat','flat-right','handheld'):
            normal=np.asarray(scene.layer(src,view,'cover'))
            locked=np.asarray(scene.layer(src,view,'cover',screen_mode='lockscreen'))
            assert np.array_equal(normal[:,:,3],locked[:,:,3]),view
            assert np.any(normal[:,:,:3]!=locked[:,:,:3]),view
            print('PASS: overlay and unchanged silhouette:',view)
        for view in ('front','three-quarter','multi-device','flat-left','flat-right','handheld'):
            out=Path(temp)/f'{view}.png'
            pub.compose([src]*(3 if view=='multi-device' else 1),out,view=view,screen_mode='lockscreen')
            with Image.open(out) as im:
                assert im.size==(1080,1440) and im.mode=='RGB'
        print('PASS: contrast, account/date/time overrides, wallpaper identity, all publication views')

if __name__=='__main__':
    main()
