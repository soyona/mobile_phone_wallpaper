"""Validate one release before removing its disposable media. Never enumerate sets."""
import argparse
import io
import errno
import json
import re
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image
import workspace as ws
import work_number

verify_number = runpy.run_path(str(Path(__file__).with_name('verify-work-number.py')))['verify']
MEDIA = {'.png', '.jpg', '.jpeg', '.webp', '.heic', '.mov', '.mp4', '.livp'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def section(record, title, level=2):
    marks = '#' * level
    parts = re.split(rf'(?m)^{marks} +', record)
    blocks = [s.partition('\n')[2] for s in parts[1:] if s.partition('\n')[0].strip() == title]
    require(blocks, f'缺少记录章节 {title}')
    return blocks


def rows(block):
    for line in block.splitlines():
        if line.startswith('|') and line.endswith('|'):
            yield [cell.strip().strip('`') for cell in line[1:-1].split('|')]


def archive(group, name, area):
    rel = Path(name)
    require(not rel.anchor and '..' not in rel.parts and ':' not in name
            and rel.is_relative_to(area), f'归档路径错误 {name}')
    path = ws.no_links(group, group/rel)
    require(path.is_file() and path.stat().st_size, f'归档缺失或为空 {name}')
    return path


def check_replay(config, target):
    """Rebuild from archived inputs. UUIDs differ, compare decoded frames and still."""
    group = ws.group_for(config)
    cfg = json.loads(config.read_text('utf-8-sig'))
    for key in ('master', 'still', 'prearranged'):
        if key == 'prearranged' and key not in cfg:
            continue
        source = ws.absolute(config.parent/cfg[key])
        archive(group, source.relative_to(group).as_posix(), 'motion')
    sys.path.insert(0, str(work_number.SCRIPT/'livp'))
    from livp import read
    from timeline import FF, pillow_heif
    pillow_heif.register_heif_opener()
    scratch = group/'.tmp/live'
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as stage:
        folder = Path(stage)
        rebuilt = folder/'lock.livp'
        subprocess.run([sys.executable, '-B', '-X', 'utf8', str(work_number.SCRIPT/'motion/live.py'),
                        'lock', str(config), str(rebuilt)], check=True, stdout=subprocess.DEVNULL)

        def decoded(path):
            (_, photo), (_, video) = read(path.read_bytes())
            with Image.open(io.BytesIO(photo)) as im:
                still = im.size, im.convert('RGB').tobytes()
            movie = folder/'decoded.mov'
            movie.write_bytes(video)
            frames = subprocess.check_output(FF+['-i', str(movie), '-map', '0:v:0',
                                              '-fps_mode', 'passthrough', '-f', 'framemd5', '-'])
            return still, frames
        require(decoded(target) == decoded(rebuilt), f'实况复现不一致 {target.name}')


def check_archive(group, live, platform):
    number = work_number.read_set(group)
    record = (group/'记录.md').read_text('utf-8-sig')
    kind = 'live' if live else 'static'
    title = {'xhs':'小红书', 'douyin':'抖音'}.get(platform, platform)
    require(re.fullmatch('[a-z][a-z0-9_-]*', platform) and (not live or platform == 'xhs'), '平台参数错误')
    publishing = section(record, '平台发布')[0]
    blocks = section(publishing, title, 3) if platform in ('xhs','douyin') else [
        block for block in re.split(r'(?m)^### +', publishing)[1:] if f'publish/{platform}/' in block]
    releases = [b for b in blocks
                if re.search(rf'(?m)^交付类型： *{kind} *$', b)]
    require(len(releases) == 1, f'需唯一的 {title} {kind} 发布记录')
    release = releases[0]
    for field in ('成品验收', '宣传图验收'):
        require(re.search(rf'(?m)^{field}： *已?通过 *$', release), f'{field}未通过')
    require(re.search(r'(?m)^发布准备： *(待核验|已完成) *$', release), '发布准备尚未就绪')
    progress = section(section(record, '当前进度')[0], kind, 3)
    require(len(progress) == 1 and re.search(r'阶段 *06|发布准备已完成|已发布', progress[0])
            and not re.search('待验收|待确认|暂停|返工中|待补充', progress[0]), '当前交付尚未进入收尾')
    for row in rows(section(record, '素材来源')[0]):
        require(not row[0].startswith('.tmp/'), '专用素材尚未归档')
        if row[0].startswith('sources/'):
            archive(group, row[0], 'sources')
    products = {}
    if live:
        motion = section(record, '实况制作与验收')[0]
        for name in re.findall(r'motion/[^\n|`，；]+?\.(?:py|ps1|js|json|mp4|mov|png|blend|bin)\b', motion, re.I):
            archive(group, name, 'motion')
        tested = {r[0] for r in rows(motion)
                  if len(r) == 7 and r[-1] in ('通过', '已通过') and all(r)}
    for row in rows(section(record, '壁纸成品')[0]):
        if len(row) < 5 or not row[2].lower().endswith('.livp' if live else '.png'):
            continue
        original = archive(group, row[1], 'wallpapers')
        target = archive(group, row[2], 'wallpapers')
        require(original != target and target not in products, f'重复成品或缺少独立原图 {row[2]}')
        with Image.open(original) as image:
            image.verify()
        if live:
            require(row[2] in tested, f'缺少实况真机验收 {target.name}')
            configs = re.findall(r'motion/[^|`\n，；]+?\.json', row[4])
            require(len(configs) == 1, f'缺少实况配置路径 {target.name}')
            products[target] = archive(group, configs[0], 'motion')
        else:
            with Image.open(target, formats=['PNG']) as image:
                w, h = image.size
                require(re.fullmatch(rf'{w} *[×xX] *{h}', row[3]), f'成品尺寸不符 {target.name}')
                image.verify()
            products[target] = None
    fmt = 'LIVP' if live else 'PNG'
    counts = re.findall(rf'(?m)^- 壁纸成品： *(\d+) 张 {fmt}\b', record)
    require(products and len(counts) == 1 and len(products) == int(counts[0]), f'{fmt} 成品数量与简报不符')
    area = f'publish/{platform}/' + ('live/' if live else '')
    uploads = set()
    mapped = []
    for row in rows(release):
        if not row[0].startswith('publish/'):
            continue
        path = archive(group, row[0], area)
        require(path.parent == group/area and path not in uploads, '宣传图路径或清单重复')
        uploads.add(path)
        refs = re.findall(r'wallpapers/[^|`\n，；]+?\.(?:png|livp)', row[1], re.I)
        require(refs and all(group/ref in products for ref in refs), f'宣传图缺少成品映射 {path.name}')
        if live:
            require(len(refs) == 1, '每张实况宣传图需对应一份锁屏原件')
            mapped.append(group/refs[0])
    require(uploads and (not live or all(mapped.count(p) == 3 for p in products)), '宣传图清单不完整')
    if platform == 'xhs':
        archive(group, area+'发布文案.md', area)
        for path in (group/area).glob('*.livp' if live else '*.png'):
            ws.no_links(group, path)
        verify_number(group, live, quiet=True)
    if live:
        for target, config in products.items():
            check_replay(config, target)
    return number


def inventory(root):
    files, directories = [], []
    def visit(folder):
        for entry in folder.iterdir():
            ws.no_links(ws.ROOT, entry)
            if entry.is_dir():
                visit(entry)
            else:
                require(entry.is_file() and entry.suffix.lower() in MEDIA, f'未知文件，保留临时目录 {entry}')
                files.append((entry, entry.stat()))
        directories.append(folder)
    ws.no_links(ws.ROOT, root)
    if root.exists():
        visit(root)
    return sorted(files), sorted(directories, key=lambda p: (-len(p.parts), str(p)))


def finalize(group, live=False, platform='xhs'):
    require('..' not in Path(group).parts, '作品组路径不能含上级跳转')
    group = ws.absolute(group)
    require(ws.group_for(group) == group, '仅接受项目 sets 下的单个作品组')
    kind = 'live' if live else 'static'
    root = group/'.tmp'/kind
    before = inventory(root)
    number = check_archive(group, live, platform)
    files, directories = inventory(root)
    require(files == before[0] and (directories == before[1] or not before[1] and directories == [root]),
            '核验期间临时目录有变化，请重试')
    for path, info in files:
        require(ws.no_links(ws.ROOT, path).stat() == info, f'临时文件发生变化 {path}')
        path.unlink()
    for folder in directories:
        ws.no_links(ws.ROOT, folder).rmdir()
    if root.parent.exists():
        # Do not list the sibling delivery. Remove only an empty parent.
        try:
            ws.no_links(ws.ROOT, root.parent).rmdir()
        except OSError as exc:
            if exc.errno != errno.ENOTEMPTY:
                raise
    print(f'{number} {kind} 归档通过，清理 {len(files)} 个文件，{sum(i.st_size for _,i in files)/1048576:.1f} MiB')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', type=Path)
    parser.add_argument('--live', action='store_true')
    parser.add_argument('--platform', default='xhs')
    args = parser.parse_args()
    try:
        finalize(args.group, args.live, args.platform)
    except (OSError, ValueError, KeyError, IndexError, TypeError, ImportError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f'收尾未完成，保留尚未清理的文件。{exc}\n')
