"""Run the existing static CLIs on explicitly selected, archived inputs."""
import argparse
import production
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from static_records import register_products, register_publications, draft_copy, digest, stamp, inputs_for

from PIL import Image
import workspace as ws
from release_archive import archive, require, rows, section
import numpy as np
from review import review, sheet
from static_views import adapt_all, adapt_jobs, compare_points, prepare, device_for, publication_risks
from work_number import read_set, SIZE

SCRIPT = Path(__file__).resolve().parent
COMPOSE = SCRIPT.parent/'library/devices/Generic/Studio-01/source/compose-publication.py'
CATALOG = json.loads((SCRIPT/'wallpaper-sizes.json').read_text('utf-8'))
SPECS = {tuple(size): (target, tier) for target, tiers in CATALOG.items()
         for tier, size in tiers.items()}
BACKGROUND = 'gallery-neutral-gray'
CLOCK = 'solid,0.55,font=classic'


def invoke(script, *args):
    result = subprocess.run([sys.executable, '-E', '-s', '-B', '-X', 'utf8', script, *map(str, args)],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8')
    if result.returncode:
        lines = list(dict.fromkeys(line.strip() for line in result.stdout.splitlines() if line.strip()))
        message = '\n'.join(lines[-3:])[-800:]
        raise ValueError(f'{script.name} {Path(args[0]).name}: {message}')
    return result.stdout


def field(brief, title):
    values = re.findall(rf'(?m)^- {title}：(.+)$', brief)
    require(len(values) == 1, f'简报字段缺失或重复 {title}')
    return values[0].strip()


def source(group, name):
    require(isinstance(name, str) and name and ':' not in name and '|' not in name
            and not Path(name).anchor, f'输入须相对 wallpapers/ {name}')
    return archive(group, 'wallpapers/'+name, 'wallpapers')


def coordinates(items, n, w, h):
    require(isinstance(items, list) and items, '缺少原像素检查点或纯黑区域')
    for item in items:
        require(isinstance(item, list) and len(item) == n and all(type(i) is int for i in item),
                f'需 {n} 个整数 {item}')
        x, y = item[:2]
        require(0 <= x < w and 0 <= y < h and
                (n == 2 or (x < item[2] <= w and y < item[3] <= h)), f'坐标越界 {item}')
    return items


def exports(group, plan, sizes):
    keys = {'/'.join(SPECS[size]): size for size in sizes}
    for index, work in enumerate(plan, 1):
        require(isinstance(work, dict) and work.keys() == keys.keys(),
                f'作品 {index} 需逐项指定 {list(keys)}')
        for key, (w, h) in keys.items():
            item = work[key]
            require(isinstance(item, list) and len(item) in (3,4), f'{key} 需原图、检查点和黑区')
            options = item[3] if len(item)==4 else {}
            require(isinstance(options,dict), '预处理选项须为对象')
            path = source(group, item[0])
            with Image.open(path) as image:
                require(image.mode == 'RGB' and 'transparency' not in image.info
                        and image.getexif().get(274, 1) == 1 and image.n_frames == 1,
                        f'{path} 非正向单帧不透明 RGB，请走单件流程')
                require(image.width*h == image.height*w, f'{path} 与 {key} 比例不符，请核对裁切')
                direct = image.size == (w,h) and image.format == 'PNG'
            yield index, path, w, h, coordinates(item[1], 2, w, h), coordinates(item[2], 4, w, h), direct, options


def seam_checks(base, ai, source_size):
    """Rank excess gradients near projected 256px tile boundaries on both axes."""
    risks = []
    with Image.open(base) as left, Image.open(ai) as right:
        for axis, length in enumerate(source_size):
            extent, span = right.size[axis], right.size[1-axis]
            for pos in range(256, length, 256):
                center = round(pos*extent/length)
                start, end = max(0,center-8), min(extent,center+9)
                box = (start,0,end,span) if not axis else (0,start,span,end)
                def gradient(im):
                    a = np.asarray(im.crop(box).convert('L'), dtype=np.int16)
                    return np.abs(np.diff(a.T if axis else a, axis=1))
                excess = np.maximum(gradient(right)-gradient(left),0)
                for offset in range(0,span,256):
                    scores = excess[offset:offset+256].mean(axis=0)
                    edge = start+1+int(scores.argmax()) if scores.max() else center
                    risks.append((float(scores.max()),axis,edge,offset))
        summary = []
        for axis in (0,1):
            best = max((r for r in risks if r[1] == axis), default=None)
            if best is None:
                continue
            score, _, edge, offset = best
            x,y = (edge,offset+128) if not axis else (offset+128,edge)
            x,y = [max(0,min(p-128,d-256)) for p,d in zip((x,y),right.size)]
            pair = Image.new('RGB',(512,256))
            for j,im in enumerate((left,right)):
                pair.paste(im.crop((x,y,x+256,y+256)),(256*j,0))
            label = 'xy'[axis]
            pair.save(ai.parent/f'seam-{label}.png')
            summary.append(f'{label}={edge} Δ{score:.2f}')
    return ' '.join(summary)


def export_one(group, folder, job, hd='auto', reviewed=False, master=None):
    index, path, w, h, points, regions, direct, options = job
    original_path = path
    facts = dict(input=[path.relative_to(group).as_posix(),digest(path),options,points,regions],outputs={})
    target, tier = SPECS[w, h]
    device = device_for(target)
    dest = folder/f'{index:02}-{target}-{tier}'
    candidate = dest/f'{path.stem}-{w}x{h}.png'
    ai_choice = None
    if options:
        path = prepare(path, folder/'prepared'/dest.name/'source'/(path.stem+'.png'),options)
        with Image.open(path) as normalized:
            direct = normalized.size == (w,h)
            original_points = [(int(x*normalized.width/w),int(y*normalized.height/h)) for x,y in points]
        compare_points([original_path,path],original_points,path.parent.parent/'before-after.png')
    note = ''
    checks = [v for box in regions for v in ('--black', *box)]
    if direct:
        dest.mkdir()
        with path.open('rb') as src, candidate.open('xb') as dst:
            shutil.copyfileobj(src, dst)
    else:
        with Image.open(path) as original:
            ratio = w/original.width
        if ratio > 4:
            require(hd != 'required' or reviewed, '超过 4 倍，源图复核后加 --source-reviewed')
            if reviewed and hd != 'off':
                hd = 'required'
        log = invoke(SCRIPT/'export-wallpaper.py', path, '--target', target, '--delivery', tier,
                     '--output-dir', dest, '--hd', 'off' if master else hd, *(v for p in points for v in ('--point', *p)))
        note = '，' + next(line for line in log.splitlines() if line.startswith('HD ')).replace(' | ', ' ')
        for report in dest.glob('*/run.json'):
            info = json.loads(report.read_text('utf-8'))
            note += '，' + report.parent.name
            if info['status'] != 'review-required':
                note += '，AI 未完成，需复核 ' + info.get('error','')[:160]
            if info['status'] == 'review-required':
                ai = report.parent/'ai.png'
                try:
                    invoke(SCRIPT/'check-color.py', ai, *checks)
                except ValueError as exc:
                    print(exc)
                    note += '，AI 色检失败，禁用该候选'
                    info['status'] = 'failed-color'
                    report.write_text(json.dumps(info, ensure_ascii=False, indent=2), 'utf-8')
                else:
                    with redirect_stdout(io.StringIO()):
                        review(ai, ws.output(report.parent/'review', [ai], required=True), device, points)
                    ai_choice = ai
                    compare_points([candidate,ai],points,dest/'points.png')
                    sheet(report.parent/'review', points, (w,h))
                    note += f"，{info['model']} {info['native']}× 待对比 " + seam_checks(candidate,ai,info['source_size'])
    invoke(SCRIPT/'check-color.py', candidate, *checks)
    with redirect_stdout(io.StringIO()):
        review(candidate, ws.output(dest/'review', [candidate], required=True), device, points)
    sheet(dest/'review', points, (w,h))
    eligible = [candidate]
    if ai_choice:
        eligible.append(ai_choice)
    if master and not direct:
        shared = dest/'shared.png'
        with Image.open(master) as hi:
            hi.resize((w,h),Image.Resampling.LANCZOS).save(shared,icc_profile=hi.info.get('icc_profile'))
        try:
            invoke(SCRIPT/'check-color.py',shared,*checks)
        except ValueError as exc:
            shared.unlink()
            note += f'，母版降采样未通过色检 {exc}'
        else:
            with redirect_stdout(io.StringIO()):
                review(shared,dest/'shared-review',device,points)
            sheet(dest/'shared-review', points, (w,h))
            compare_points([candidate,shared],points,dest/'points.png')
            eligible.append(shared)
            note += '，shared.png 为同源8K AI候选降采样，须两档分别验收'
    facts['methods'] = {candidate.name: '原尺寸' if direct else 'Lanczos'}
    if ai_choice:
        facts['methods'][ai_choice.relative_to(dest).as_posix()] = f"{info['model']} 原生 {info['native']}×"
    if master and not direct and shared in eligible:
        facts['methods'][shared.name] = '同源 iPad 8K 母版降采样'
        facts['master'] = digest(master)
    facts['outputs'] = {file.relative_to(dest).as_posix():digest(file) for file in eligible}
    sheet_path = dest/'review/sheet.png'
    with Image.open(sheet_path) as preview:
        marked=preview.copy()
    stamp(marked,sheet_path,facts)
    method = ('灰阶校正后' if options else '') + ('原尺寸复制' if direct else 'Lanczos')
    print(f'| {target} {tier} | {original_path.relative_to(group).as_posix()} | '
          f'{candidate.relative_to(group).as_posix()} | {w} × {h} | {method}，基准色检通过{note}，待视觉验收 |', flush=True)
    return ai_choice


def role(target):
    return target.split('-')[0]


def selections(group, plan, sizes, record):
    if isinstance(record,dict):
        registered = {p:f'{w} × {h}' for p,(w,h) in production.product_sizes(group,record).items()}
    else:
        registered = {archive(group, row[2], 'wallpapers'): row[3]
                      for row in rows(section(record, '壁纸成品')[0])
                      if len(row) >= 5 and row[2].lower().endswith('.png')}
    roles = {role(SPECS[size][0]) for size in sizes}
    used = set()
    works = []
    for index, names in enumerate(plan, 1):
        require(isinstance(names, list), '每件作品须给出已验收成品路径数组')
        work = {}
        for name in names:
            path = source(group, name)
            require(path in registered and path not in used, f'成品未登记或重复 {name}')
            used.add(path)
            with Image.open(path, formats=['PNG']) as image:
                size = image.size
                image.verify()
            w, h = size
            require(size in sizes and re.fullmatch(rf'{w}\s*[×xX]\s*{h}', registered[path]),
                    f'成品与记录规格不符 {name}')
            target, _ = SPECS[size]
            key = role(target)
            require(key not in work, f'同设备只选一份成品 {name}')
            if target == 'iphone-duo-inner':
                require(not any(SPECS[s][0] == 'iphone-duo-outer' for s in sizes), '请用外屏成品')
            work[key] = (path, size)
        expected = roles if index == 1 else roles & {'standard', 'iphone'}
        require(work.keys() == expected, f'第 {index} 件需选 {sorted(expected)}')
        works.append(work)
    return works


def layouts(works):
    for i, work in enumerate(works, 1):
        if 'standard' in work:
            phone = [work['standard']]
            lock = (f'{i:02}-锁屏', 'front', phone, ['--fit', 'contain', '--device-clock', CLOCK])
            if i == 1:
                yield lock
            yield f'{i:02}-无边框', 'front-borderless', phone, ['--fit', 'contain']
            if i > 1:
                yield lock
        if 'iphone' in work:
            yield f'{i:02}-Duo', 'outer-closed-portrait', [work['iphone']], [
                '--device', 'iphone-duo', '--fit', 'contain']
    main = works[0]
    for key in ('ipad', 'macbook'):
        if key in main:
            yield key, key+'-borderless', [main[key]], []
    if {'macbook', 'standard', 'ipad'} <= main.keys():
        yield '三设备组合', 'macbook-iphone-ipad-borderless', [
            main[k] for k in ('macbook', 'standard', 'ipad')], []


def publication_name(index, label):
    return '01-封面.png' if index == 0 else f'{index+1:02}-{label}.png'


def publication_row(group,name,job):
    _,view,inputs,options = job
    mode = 'lockscreen' if view == 'front' else 'wallpaper'
    refs = '，'.join(p.relative_to(group).as_posix() for p, _ in inputs)
    devices = '，'.join(f'{SPECS[w,h][0]} {w} × {h}' for _, (w,h) in inputs)
    return f'| publish/xhs/{name} | {refs} | {devices} | {view} {mode} {BACKGROUND} {" ".join(options)} |'


def compose_all(group, folder, jobs):
    previews = folder/'review'
    previews.mkdir()
    facts = {}
    overview = Image.new('RGB', (360*min(3, len(jobs)), 480*((len(jobs)+2)//3)))
    for i, (label, view, inputs, options) in enumerate(jobs):
        name = publication_name(i, label)
        path = folder/name
        mode = 'lockscreen' if view == 'front' else 'wallpaper'
        facts[name]=[inputs_for(group,jobs[i])]
        invoke(COMPOSE, *(p for p, _ in inputs), '--view', view, '--profile', 'xhs',
               '--background', BACKGROUND, '--screen-mode', mode, *options, '--output', path)
        with Image.open(path) as image:
            require(image.size == SIZE and image.format == 'PNG', f'画布不符 {name}')
            publication_risks(image,view,previews/f'risk-{i+1:02}.png')
            thumb = image.resize((360, 480), Image.Resampling.LANCZOS)
            thumb.save(previews/name)
            overview.paste(thumb, (360*(i%3), 480*(i//3)))
        facts[name].append(digest(path))
        print(publication_row(group,name,jobs[i]))
    stamp(overview,previews/'overview.png',facts)
    # Group the same wallpaper across its individual and combined views.
    by_source = {}
    for i, (_, _, inputs, _) in enumerate(jobs):
        for path, _ in inputs:
            by_source.setdefault(path, []).append(i)
    for n, indices in enumerate(by_source.values(), 1):
        if len(indices) < 2:
            continue
        strip = Image.new('RGB', (SIZE[0]*len(indices), SIZE[1]))
        for j, i in enumerate(indices):
            name = publication_name(i, jobs[i][0])
            with Image.open(folder/name) as image:
                strip.paste(image, (SIZE[0]*j, 0))
        strip.save(previews/f'compare-{n:02}.png')
        compact = Image.new('RGB',(360*len(indices),480))
        for j,i in enumerate(indices):
            with Image.open(previews/publication_name(i,jobs[i][0])) as thumb:
                compact.paste(thumb,(360*j,0))
        compact.save(previews/f'strip-{n:02}.png')


def run(action, group, plan, hd='auto', reviewed=False, share_ipad=False, register=None, copy_fields=None):
    require('..' not in Path(group).parts, '作品组路径不能含上级跳转')
    group = ws.absolute(group)
    require(ws.group_for(group) == group, '须指定当前作品组根目录')
    ws.require_kind(group, 'static')
    read_set(group)
    current = production.modern(group)
    if current:
        record = production.load(group)
        sizes = production.sizes(record)
        require(isinstance(plan,list) and len(plan)==record['count'], '作品数量不符')
        require(register is None, '新版使用 state --products，宣传图无需登记')
    else:
        record = (group/'记录.md').read_text('utf-8-sig')
        brief = section(record, '创作简报')[0]
        sizes = [tuple(map(int, pair)) for pair in re.findall(r'(\d+) × (\d+)', field(brief, '交付规格'))]
        require(isinstance(plan, list) and plan and len(plan) == int(field(brief, '作品数量')),
                '按作品数量给出数组，主作品排第一')
        require(sizes and len(set(sizes)) == len(sizes) and all(s in SPECS for s in sizes)
                and field(brief, '壁纸成品') == f'{len(plan)*len(sizes)} 张 PNG', '静态规格不完整')
    if action == 'adapt-set':
        jobs = list(adapt_jobs(group,plan,sizes,SPECS,source))
    elif action == 'export-set':
        jobs = list(exports(group, plan, sizes))
    else:
        require((record['platform']=='xhs' if current else field(brief, '发布平台') == '小红书'), '仅支持小红书固定方案')
        jobs = list(layouts(selections(group, plan, sizes, record)))
        require((production.expected(record)==len(jobs) if current else field(brief, '默认宣传图') == f'{len(jobs)} 张'), '宣传图数量不符')
    if register is not None:
        if action=='export-set':
            def check(path,boxes):
                invoke(SCRIPT/'check-color.py',path,*(v for box in boxes for v in ('--black',*box)))
            register_products(group,record,jobs,json.loads(register),SPECS,check)
        else:
            require(action=='compose-set','适配原图按用户确认结果手动登记')
            register_publications(group,record,jobs,register,publication_name,publication_row)
        print(f'已核对并登记 {len(jobs)} 件，未更改验收结论')
        return
    if copy_fields is not None:
        require(action=='compose-set','发布文案仅用于小红书')
        if not current:
            draft_copy(group,record,sizes,SPECS,copy_fields,len(plan))
            return
        require(not (group/'publish/xhs/发布文案.md').exists(),'已有文案，请仅修改指定内容')
    root = ws.output(group/'.tmp/static', folder=True, required=True)
    root.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=action+'-', dir=root))
    print(f'临时候选 {folder}，以下为记录草稿', flush=True)
    if action == 'adapt-set':
        adapt_all(folder,jobs)
    elif action == 'export-set':
        masters = {}
        if share_ipad:
            jobs.sort(key=lambda j: SPECS[j[2:4]] == ('ipad-landscape','4k'))
        for job in jobs:
            key = job[0],job[1],json.dumps(job[-1],sort_keys=True),digest(job[1]) if share_ipad else None
            kind = SPECS[job[2:4]]
            master = masters.get(key) if kind == ('ipad-landscape','4k') else None
            ai = export_one(group,folder,job,hd,reviewed,master)
            if share_ipad and kind == ('ipad-landscape','8k') and ai:
                masters[key] = ai
    else:
        compose_all(group, folder, jobs)
        if current:
            files = {publication_name(i,j[0]):folder/publication_name(i,j[0]) for i,j in enumerate(jobs)}
            if copy_fields is not None:
                draft_copy(group,record,sizes,SPECS,copy_fields,len(plan),folder/'发布文案.md')
                files['发布文案.md'] = folder/'发布文案.md'
            production.install(group,files)
            print('publish/xhs/ 已输出，检查图 review/overview.png')
    if current and action != 'compose-set':
        record.update(stage='02B' if action=='adapt-set' else '03',
                      pending=[folder.relative_to(group).as_posix()],status='review')
        production.save(group,record)
    print(f'{len(jobs)} 件待视觉验收')
    return folder


def compact_result(action,folder,lines,elapsed):
    details=[]
    for line in lines[:-1]:
        if line.startswith(('临时候选','| publish/')):
            continue
        if line.startswith('| ') and folder:
            cells=line.strip('|').split('|')
            line=cells[2].strip().removeprefix(f'.tmp/static/{folder.name}/')+' '+cells[4].strip()
        details.append(line)
    return dict(action=action,seconds=round(elapsed,2),folder=folder.name if folder else None,
                status=lines[-1],details=details)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['adapt-set','export-set', 'compose-set'])
    parser.add_argument('group', type=Path)
    parser.add_argument('plan', type=json.loads)
    parser.add_argument('--hd', choices=['auto','off','required'], default='auto')
    parser.add_argument('--source-reviewed', action='store_true', help='Require comparison above 4x after source review')
    parser.add_argument('--share-ipad',action='store_true')
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument('--register')
    modes.add_argument('--copy-fields',type=json.loads)
    parser.add_argument('--summary',action='store_true')
    args = parser.parse_args()
    if args.action != 'export-set' and (args.share_ipad or args.source_reviewed or args.hd != 'auto'):
        parser.error('HD options require export-set')
    if (args.share_ipad or args.source_reviewed) and args.hd == 'off':
        parser.error('--share-ipad/--source-reviewed conflicts with --hd off')
    try:
        started=time.monotonic()
        log=io.StringIO()
        with redirect_stdout(log if args.summary else sys.stdout):
            folder=run(args.action,args.group,args.plan,args.hd,args.source_reviewed,args.share_ipad,
                       args.register,args.copy_fields)
        if args.summary:
            lines=log.getvalue().splitlines()
            print(json.dumps(compact_result(args.action,folder,lines,time.monotonic()-started),
                             ensure_ascii=False))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        if args.summary and log.getvalue():
            print(log.getvalue().splitlines()[0],file=sys.stderr)
        parser.exit(1,f'{args.action}: {exc}\n')
