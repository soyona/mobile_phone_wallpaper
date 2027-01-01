"""Run the existing static CLIs on explicitly selected, archived inputs."""
import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from PIL import Image
import workspace as ws
from finalize import archive, require, rows, section
from review import review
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
    require(result.returncode == 0, f'{script.name} {args[0]}\n{result.stdout.strip()}')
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
            require(isinstance(item, list) and len(item) == 3, f'{key} 需原图、检查点和黑区')
            path = source(group, item[0])
            with Image.open(path) as image:
                require(image.mode == 'RGB' and 'transparency' not in image.info
                        and image.getexif().get(274, 1) == 1 and image.n_frames == 1,
                        f'{path} 非正向单帧不透明 RGB，请走单件流程')
                require(image.width*h == image.height*w, f'{path} 与 {key} 比例不符，请核对裁切')
                direct = image.size == (w,h) and image.format == 'PNG'
            yield index, path, w, h, coordinates(item[1], 2, w, h), coordinates(item[2], 4, w, h), direct


def export_one(group, folder, job, hd='auto'):
    index, path, w, h, points, regions, direct = job
    target, tier = SPECS[w, h]
    device = 'mac' if target.startswith('macbook') else 'ipad' if target.startswith('ipad') else 'phone'
    dest = folder/f'{index:02}-{target}-{tier}'
    candidate = dest/f'{path.stem}-{w}x{h}.png'
    note = ''
    checks = [v for box in regions for v in ('--black', *box)]
    if direct:
        dest.mkdir()
        with path.open('rb') as src, candidate.open('xb') as dst:
            shutil.copyfileobj(src, dst)
    else:
        log = invoke(SCRIPT/'export-wallpaper.py', path, '--target', target, '--delivery', tier,
                     '--output-dir', dest, '--hd', hd, *(v for p in points for v in ('--point', *p)))
        print(log.strip(), flush=True)
        for report in dest.glob('*/run.json'):
            info = json.loads(report.read_text('utf-8'))
            note = '，AI 未完成，需复核'
            if info['status'] == 'review-required':
                ai = report.parent/'ai.png'
                try:
                    invoke(SCRIPT/'check-color.py', ai, *checks)
                except ValueError as exc:
                    print(exc)
                    note = '，AI 色检失败，禁用该候选'
                    info['status'] = 'failed-color'
                    report.write_text(json.dumps(info, ensure_ascii=False, indent=2), 'utf-8')
                else:
                    with redirect_stdout(io.StringIO()):
                        review(ai, ws.output(report.parent/'review', [ai], required=True), device, points)
                    note = f"，另有 {info['model']} {info['native']}× 待对比"
    invoke(SCRIPT/'check-color.py', candidate, *checks)
    with redirect_stdout(io.StringIO()):
        review(candidate, ws.output(dest/'review', [candidate], required=True), device, points)
    method = '原尺寸复制' if direct else 'Lanczos'
    print(f'| {target} {tier} | {path.relative_to(group).as_posix()} | '
          f'{candidate.relative_to(group).as_posix()} | {w} × {h} | {method}，色检通过{note}，待视觉验收 |')


def role(target):
    return target.split('-')[0]


def selections(group, plan, sizes, record):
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


def compose_all(group, folder, jobs):
    previews = folder/'review'
    previews.mkdir()
    overview = Image.new('RGB', (360*min(3, len(jobs)), 480*((len(jobs)+2)//3)))
    for i, (label, view, inputs, options) in enumerate(jobs):
        name = publication_name(i, label)
        path = folder/name
        mode = 'lockscreen' if view == 'front' else 'wallpaper'
        invoke(COMPOSE, *(p for p, _ in inputs), '--view', view, '--profile', 'xhs',
               '--background', BACKGROUND, '--screen-mode', mode, *options, '--output', path)
        with Image.open(path) as image:
            require(image.size == SIZE and image.format == 'PNG', f'画布不符 {name}')
            thumb = image.resize((360, 480), Image.Resampling.LANCZOS)
            thumb.save(previews/name)
            overview.paste(thumb, (360*(i%3), 480*(i//3)))
        refs = '，'.join(p.relative_to(group).as_posix() for p, _ in inputs)
        devices = '，'.join(f'{SPECS[w,h][0]} {w} × {h}' for _, (w,h) in inputs)
        print(f'| publish/xhs/{name} | {refs} | {devices} | {view} {mode} {BACKGROUND} {" ".join(options)} |')
    overview.save(previews/'overview.png')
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


def run(action, group, plan, hd='auto'):
    require('..' not in Path(group).parts, '作品组路径不能含上级跳转')
    group = ws.absolute(group)
    require(ws.group_for(group) == group, '须指定当前作品组根目录')
    ws.require_kind(group, 'static')
    read_set(group)
    record = (group/'记录.md').read_text('utf-8-sig')
    brief = section(record, '创作简报')[0]
    sizes = [tuple(map(int, pair)) for pair in re.findall(r'(\d+) × (\d+)', field(brief, '交付规格'))]
    require(isinstance(plan, list) and plan and len(plan) == int(field(brief, '作品数量')),
            '按作品数量给出数组，主作品排第一')
    require(sizes and len(set(sizes)) == len(sizes) and all(s in SPECS for s in sizes)
            and field(brief, '壁纸成品') == f'{len(plan)*len(sizes)} 张 PNG', '静态规格不完整')
    if action == 'export-set':
        jobs = list(exports(group, plan, sizes))
    else:
        require(field(brief, '发布平台') == '小红书', '仅支持小红书固定方案')
        jobs = list(layouts(selections(group, plan, sizes, record)))
        require(field(brief, '默认宣传图') == f'{len(jobs)} 张', '宣传图数量不符')
    root = ws.output(group/'.tmp/static', folder=True, required=True)
    root.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=action+'-', dir=root))
    print(f'临时候选 {folder}，以下为记录草稿', flush=True)
    if action == 'export-set':
        for job in jobs:
            export_one(group, folder, job, hd)
    else:
        compose_all(group, folder, jobs)
    print(f'{len(jobs)} 件待视觉验收')
    return folder


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['export-set', 'compose-set'])
    parser.add_argument('group', type=Path)
    parser.add_argument('plan', type=json.loads)
    parser.add_argument('--hd', choices=['auto','off','required'], default='auto')
    args = parser.parse_args()
    try:
        run(args.action, args.group, args.plan, args.hd)
    except (ValueError, OSError, KeyError) as exc:
        parser.error(str(exc))
