"""Synthetic regression cases. Does not open any production group."""
from pathlib import Path
import os
import json
import runpy
import tempfile
import sys

from PIL import Image, ImageDraw, ImageChops
import workspace as ws
from release_archive import finalize_release
from static_views import prepare

batch=runpy.run_path(str(Path(__file__).with_name('static-batch.py')))
run=batch['run']


def reject(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError('expected rejection')


def test(group):
    walls=group/'wallpapers'
    walls.mkdir(parents=True)
    record=group/'记录.md'
    record.write_text("""## 创作简报
- 编号：S0101a
- 作品数量：1
- 交付规格：2796 × 4068；4096 × 3072；8192 × 6144；3840 × 2400
- 壁纸成品：4 张 PNG
""",encoding='utf8')
    src=walls/'source.png'
    im=Image.new('RGB',(320,640))
    draw=ImageDraw.Draw(im)
    draw.ellipse((90,250,225,380),outline=(212,218,224),width=3)
    draw.line((110,305,205,330),fill=(4,4,4))
    im.putpixel((20,20),(1,2,3))
    im.save(src)
    work=dict(source=src.name,anchor=[160,320],keep=[85,240,230,390],
              targets={'iphone-duo-outer':[233,339,108,200],
                       'ipad-landscape':[512,384,290,220],
                       'macbook-landscape':[640,400,416,210]})
    reject(lambda:run('adapt-set',group,[work]))
    work['tolerance']=3
    reject(lambda:run('adapt-set',group,[dict(work,targets={'ipad-landscape':[512,384,20,120]})]))
    reject(lambda:run('adapt-set',group,[dict(work,targets={'ipad-landscape':[511,384,290,220]})]))
    result=run('adapt-set',group,[work])
    assert (result/'overview.png').is_file()
    for target,(w,h,x,y) in work['targets'].items():
        with Image.open(result/f'01-{target}.png') as saved:
            assert saved.size==(w,h)
            assert not ImageChops.difference(im.crop((90,250,226,381)),
                                            saved.crop((x-70,y-70,x+66,y+61))).getbbox()
    norm=result/'gray.png'
    prepare(src,norm,dict(gray=True,limit=3,black=[[0,0,40,40]]))
    with Image.open(norm) as fixed:
        assert fixed.getpixel((20,20))==(0,0,0)
        assert fixed.getpixel((110,305))==(4,4,4)
    reject(lambda:prepare(src,norm,dict(gray=True,limit=3,black=[[0,0,320,640]])))
    # On Windows, a read can change atime without modifying file bytes.
    root=group/'.tmp/static'
    def touch_access(g):
        st=norm.stat()
        os.utime(norm,ns=(st.st_atime_ns+1000000000,st.st_mtime_ns))
        return 'test'
    def mutate(g):
        st=norm.stat()
        raw=norm.read_bytes()
        norm.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
        os.utime(norm,ns=(st.st_atime_ns,st.st_mtime_ns))
    reject(lambda:finalize_release(group,'static',mutate))
    assert norm.exists()
    marker=root/'retain.txt'
    marker.write_text('unknown')
    reject(lambda:finalize_release(group,'static',touch_access))
    assert marker.exists()
    marker.unlink()
    finalize_release(group,'static',touch_access)
    assert not root.exists() and src.exists()
    if '--real-hd' in sys.argv:
        record.write_text(record.read_text('utf8').replace('2796 × 4068；','')
                          .replace('；3840 × 2400','').replace('4 张 PNG','2 张 PNG'),encoding='utf8')
        pad=Image.new('RGB',(512,384))
        pad.paste(im,(110,-90))
        pad.save(walls/'pad.png')
        plan={'ipad-landscape/'+tier:['pad.png',[[w//2,h//2]],[[0,0,128,128]],{'gray':True}]
              for tier,w,h in [('4k',4096,3072),('8k',8192,6144)]}
        out=run('export-set',group,[plan],reviewed=True,share_ipad=True)
        assert (out/'01-ipad-landscape-4k/shared-review/sheet.png').exists()
        assert not list((out/'01-ipad-landscape-4k').glob('*/run.json'))
        assert len(list((out/'01-ipad-landscape-8k').glob('*/run.json')))==1
        record.write_text(record.read_text('utf8')+'\n## 壁纸成品\n| 目标设备与比例 | 原图 | 成品 | 实际像素 | 备注 |\n| --- | --- | --- | --- | --- |\n',encoding='utf8')
        def entry(file,name):
            (walls/name).write_bytes(file.read_bytes())
            return [file.relative_to(group/'.tmp/static').as_posix(),name,'核对']
        shared=entry(out/'01-ipad-landscape-4k/shared.png','pad4.png')
        parent=out/'01-ipad-landscape-8k'
        base=entry(next(parent.glob('pad-*.png')),'base8.png')
        ai=entry(next(parent.glob('*/ai.png')),'ai8.png')
        reject(lambda:run('export-set',group,[plan],register=json.dumps([shared,base])))
        run('export-set',group,[plan],register=json.dumps([shared,ai]))
        # Separate experiment: do tile origins affect the same translated subject?
        import static_hd
        import numpy as np
        model=static_hd.model_for(4)
        crops=[]
        for i,(width,left) in enumerate([(384,16),(512,95),(384,16)]):
            canvas=Image.new('RGB',(width,256))
            canvas.paste(im.convert('L').convert('RGB'),(left,-192))
            dest=out/f'tile-{i}.png'
            static_hd.infer(canvas,(width*4,1024),4,model,dest)
            with Image.open(dest) as saved:
                crops.append(np.array(saved.crop(((left+85)*4,192,(left+230)*4,792)).convert('L'),dtype=np.int16))
        for label,crop in zip(('translated','repeat'),crops[1:]):
            diff=np.abs(crop-crops[0])
            print(f'4x {label}: changed={np.count_nonzero(diff)}/{diff.size}, max={diff.max()}, mean={diff.mean():.3f}')
        from static.finalize import disposable
        finalize_release(group,'static',touch_nothing,disposable=lambda p:disposable(group,p))


def touch_nothing(group):
    return 'test'


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        ws.ROOT=Path(tmp)
        test(ws.ROOT/'sets/static/2027-01-01_测试_S0101a')
    print('PASS: adaptation, grayscale protection, archive stability')
