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
    assert .025 <= layout['statusY'] <= .028 and layout['accountLeft'][1] == layout['statusY']
    screen=lockscreen.DEVICE['screen']
    with Image.open(ROOT/lockscreen.DEVICE['assets']['mask']) as im:
        mask=np.asarray(im.convert('L').crop((screen['x'],screen['y'],screen['x']+w,screen['y']+h)))
    for shade in ('#080808','#eeeeee'):
        base=Image.new('RGB',(w,h),shade)
        assert lockscreen.apply(base) is base
        actual=lockscreen.apply(base,screen_mode='lockscreen',time='19:14')
        glass=np.asarray(lockscreen.apply(base,screen_mode='lockscreen',time='19:14',clock_style='glass'))
        a,b=np.asarray(actual),np.asarray(base)
        delta=np.any(a!=b,axis=2)
        for x,y in [(layout["statusRight"]-.09,layout["statusY"]),layout["dateCenter"],
                    *layout["shortcutCenters"],(.5,layout["homeIndicator"]["centerY"])]:
            assert delta[round((y-.025)*h):round((y+.025)*h),round((x-.10)*w):round((x+.10)*w)].any(), (shade,x,y)
        assert not np.any(delta & (mask < 255)), "Overlay crosses screen or camera safe area"
        assert not np.any(np.any(glass!=b,axis=2) & (mask < 255))
        clock_top, clock_bottom = round(.15*h), round(.26*h)
        assert np.array_equal(a[:clock_top],glass[:clock_top])
        assert np.array_equal(a[clock_bottom:],glass[clock_bottom:])
        yy,xx = np.nonzero(delta[clock_top:clock_bottom])
        assert abs((xx.max()-xx.min()+1)/w-layout["clockReferenceWidth"]) < .005
        assert abs((yy.max()-yy.min()+1)/h-layout["clockHeight"]) < .005
        assert abs((yy.max()+yy.min())/2+clock_top-layout["timeCenter"][1]*h) <= 1
        if shade == '#080808':
            glass_clock = glass[clock_top:clock_bottom,:,0]
            assert 60 <= np.median(glass_clock[yy,xx]) <= 72
            assert 90 <= glass_clock.max() <= 115
        side=np.asarray(lockscreen.apply(base,screen_mode='lockscreen',time='19:14',side_slot=True))
        _,side_x=np.nonzero(np.any(side[clock_top:clock_bottom]!=b[clock_top:clock_bottom],axis=2))
        assert abs((side_x.max()-side_x.min()+1)/w-layout["sideTextMaxWidth"]) < .005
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
        assert aperture_right+30 <= status_left
        assert not delta[:round(.07*h),:aperture_left].any()
        with_account=np.asarray(lockscreen.apply(base,screen_mode='lockscreen',account='Carrier'))
        account_delta=np.any(with_account!=b,axis=2)[:round(.07*h),:aperture_left]
        ay,ax=np.nonzero(account_delta)
        assert len(ax) and ax.max()+30<=aperture_left and not (account_delta & (mask[:round(.07*h),:aperture_left] < 255)).any()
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
            pub.compose([src]*(3 if view=='multi-device' else 1),out,view=view,
                        screen_mode='lockscreen',clock_style='glass')
            with Image.open(out) as im:
                assert im.size==(1080,1440) and im.mode=='RGB'
        print('PASS: contrast, account/date/time overrides, wallpaper identity, all publication views')

if __name__=='__main__':
    main()
