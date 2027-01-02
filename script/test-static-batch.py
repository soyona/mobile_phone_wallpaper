"""Integration test with synthetic images outside the project sets directory."""
from pathlib import Path
import filecmp
import json
import runpy
import tempfile
import sys

from PIL import Image, ImageDraw
import workspace as ws

SCRIPT = Path(__file__).resolve().parent
batch = runpy.run_path(str(SCRIPT/'static-batch.py'))
invoke = batch['invoke']
run = batch['run']


def reject(fn, message):
    try:
        fn()
    except ValueError as error:
        assert message in str(error), str(error)
    else:
        raise AssertionError(message)


def test(root):
    with Image.new('RGB',(1024,1024)) as im:
        im.save(root/'base.png')
        im.paste('white',(512,0,513,1024))
        im.save(root/'ai.png')
    summary = batch['seam_checks'](root/'base.png',root/'ai.png',(512,512))
    assert 'x=512 Δ255.00' in summary
    assert (root/'seam-x.png').exists() and (root/'seam-y.png').exists()
    group = root/'sets/2026-01-01_测试_A0101'
    walls = group/'wallpapers'
    walls.mkdir(parents=True)
    record = group/'记录.md'
    plan = {}
    sizes = [(4320,9360), (2796,4068), (4096,3072), (8192,6144), (3840,2400)]
    specs = '；'.join(f'{w} × {h}' for w,h in sizes)
    brief = f"""## 创作简报
- 编号：A0101
- 作品数量：1
- 交付规格：{specs}
- 壁纸成品：5 张 PNG
- 默认宣传图：6 张
- 发布平台：小红书
## 壁纸成品
"""
    record.write_text(brief, encoding='utf-8')
    for w,h in sizes:
        target,tier = batch['SPECS'][w,h]
        name = target+' 原图.png'
        image = Image.new('RGB', (w//4,h//4))
        ImageDraw.Draw(image).ellipse((w//16,h//8,w//5,h//5), fill='white')
        image.save(walls/name)
        plan[target+'/'+tier] = [name, [[w//2,h//2],[w//4,round(h*.65)]], [[0,0,10,10]]]
    reject(lambda: run('export-set',group,[{}]), '逐项指定')
    for bad, message in [('ipad-landscape 原图.png','比例不符'), ('../记录.md','路径错误')]:
        reject(lambda: run('export-set',group,[dict(plan, **{'standard/8k':[bad, [], []]})]),message)
    assert not (group/'.tmp').exists()
    real_hd = '--real-hd' in sys.argv
    folder = run('export-set', group, [plan], hd='required' if real_hd else 'off')
    refs = root/'reference'
    products = []
    choices = []
    for w,h in sizes:
        target,tier = batch['SPECS'][w,h]
        src = walls/plan[target+'/'+tier][0]
        invoke(SCRIPT/'export-wallpaper.py', src, '--target',target,'--delivery',tier,'--output-dir',refs,'--hd','off')
        name = f'{src.stem}-{w}x{h}.png'
        candidate = folder/f'01-{target}-{tier}'/name
        assert filecmp.cmp(candidate, refs/name, shallow=False)
        assert (candidate.parent/'review/detail-1.png').exists()
        with Image.open(candidate.parent/'review/sheet.png') as sheet:
            assert sheet.size == (1152,576)
        if real_hd:
            reports = list(candidate.parent.glob('*/run.json'))
            assert len(reports) == 1
            info = json.loads(reports[0].read_text('utf-8'))
            assert info['native'] == (2 if (w,h)==(4096,3072) else 4)
            assert info['status'] == 'review-required'
            assert (reports[0].parent/'review/detail-1.png').exists()
            assert (reports[0].parent/'compare-1.png').exists()
            with Image.open(reports[0].parent/'compare-2.png') as edge:
                assert edge.getextrema()[0] == (0,255)
        product = walls/f'{target}_{tier}.png'
        product.write_bytes(candidate.read_bytes())
        products.append(product)
        choices.append([candidate.relative_to(group/'.tmp/static').as_posix(),product.name,'Lanczos 测试'])
        brief += f'| {target} | wallpapers/{src.name} | wallpapers/{product.name} | {w} × {h} | 测试 |\n'
    record.write_text(brief,encoding='utf-8')
    phone,duo,pad,_,mac = products
    inputs = [[p.name for p in [phone,duo,pad,mac]]]
    reject(lambda: run('compose-set',group,[[phone.name]]),'需选')
    reject(lambda: run('compose-set',group,[[src.name]]),'未登记')
    out = run('compose-set',group,inputs)
    cases = [
        ([phone],'front','--fit contain --device-clock solid,0.55,font=classic'),
        ([phone],'front-borderless','--fit contain'),
        ([duo],'outer-closed-portrait','--device iphone-duo --fit contain'),
        ([pad],'ipad-borderless',''), ([mac],'macbook-borderless',''),
        ([mac,phone,pad],'macbook-iphone-ipad-borderless','')]
    for i,(paths, view, args) in enumerate(cases,1):
        path = next(out.glob(f'{i:02}-*.png'))
        invoke(batch['COMPOSE'],*paths,'--view',view,'--profile','xhs','--background','gallery-neutral-gray',
               '--screen-mode','lockscreen' if i==1 else 'wallpaper',*args.split(),'--output',refs/path.name)
        assert filecmp.cmp(path,refs/path.name,shallow=False), view
        with Image.open(out/'review'/path.name) as thumb:
            assert thumb.size == (360,480)
    assert record.read_text(encoding='utf-8') == brief
    assert (out/'review/overview.png').is_file()
    with Image.open(out/'review/strip-01.png') as compact:
        assert compact.size == (1080,480)
    with Image.open(out/'review/compare-01.png') as strip:
        assert strip.size == (3*1080,1440)
    # Repeat registration against the same files without touching unrelated Markdown.
    headers="""## 壁纸成品
| 目标设备与比例 | 原图 | 成品 | 像素 | 说明 |
| --- | --- | --- | --- | --- |

## 平台发布
| 上传图片（相对本组，按上传顺序） | 成品 | 像素 | 参数 |
| --- | --- | --- | --- |
"""
    record.write_text(brief.split('## 壁纸成品')[0]+headers, encoding='utf8')
    wrong = dict(plan)
    wrong['standard/8k']=[plan['standard/8k'][0],[[30,30]],[[0,0,10,10]]]
    reject(lambda:run('export-set',group,[wrong],register=json.dumps(choices)),'批次不符')
    run('export-set',group,[plan],register=json.dumps(choices))
    run('export-set',group,[plan],register=json.dumps(choices))
    area=group/'publish/xhs'
    area.mkdir(parents=True)
    for i,job in enumerate(batch['layouts'](batch['selections'](group,inputs,sizes,record.read_text('utf8')))):
        name=batch['publication_name'](i,job[0])
        (area/name).write_bytes((out/name).read_bytes())
        assert (out/f'review/risk-{i+1:02}.png').is_file()
    run('compose-set',group,inputs,register=out.name)
    fields=dict(name='测试',title='测试｜银丝·8K高清壁纸',style='极简',poem='第一行。\n第二行。')
    reject(lambda:run('compose-set',group,inputs,copy_fields=dict(fields,title='长'*22)),'标题')
    run('compose-set',group,inputs,copy_fields=fields)
    copy=(area/'发布文案.md').read_text('utf8')
    assert copy.count('4320 × 9360')==2 and '◾ 须知\n\n·' in copy and copy.count('A0101')==2
    assert '06-三设备组合.png' in record.read_text('utf8')
    phones = [{'standard': p} for p in range(3)]
    assert [job[1] for job in batch['layouts'](phones)] == [
        'front','front-borderless','front-borderless','front','front-borderless','front']
    # Repeated direct-size exports must neither replace a candidate nor touch the source.
    record.write_text(brief.replace(specs,'4096 × 3072').replace('5 张 PNG','1 张 PNG'),encoding='utf-8')
    single = [{'ipad-landscape/4k':[pad.name,[[2000,1500]],[[0,0,10,10]]]}]
    first = run('export-set', group, single)
    second = run('export-set', group, single)
    assert first != second
    for parent in (first,second):
        assert filecmp.cmp(next(parent.glob('01-*/*.png')), pad, shallow=False)
    single[0]['ipad-landscape/4k'][2] = [[2000,2000,2010,2010]]
    reject(lambda: run('export-set',group,single),'nonblack_in_regions=100')
    print('PASS: 5 exports and 6 mockups byte-identical, invalid plans rejected')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        ws.ROOT = Path(tmp)
        test(ws.ROOT)
