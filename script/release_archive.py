"""Validate one release before removing its disposable media. Never enumerate sets."""
import argparse
import errno
import hashlib
import stat
import re
import subprocess
from pathlib import Path

from PIL import Image
import workspace as ws
import work_number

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


def validate_release(group, kind, platform):
    number = work_number.read_set(group)
    record = (group/'记录.md').read_text('utf-8-sig')
    title = {'xhs':'小红书', 'douyin':'抖音'}.get(platform, platform)
    require(re.fullmatch('[a-z][a-z0-9_-]*', platform), '平台参数错误')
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
    return number, record, release


def validate_products(group, record, suffix, fmt, check_product):
    products = {}
    for row in rows(section(record, '壁纸成品')[0]):
        if len(row) < 5 or not row[2].lower().endswith(suffix):
            continue
        original = archive(group, row[1], 'wallpapers')
        target = archive(group, row[2], 'wallpapers')
        require(original != target and target not in products, f'重复成品或缺少独立原图 {row[2]}')
        with Image.open(original) as image:
            image.verify()
        products[target] = check_product(group, row, target)
    counts = re.findall(rf'(?m)^- 壁纸成品： *(\d+) 张 {fmt}\b', record)
    require(products and len(counts) == 1 and len(products) == int(counts[0]), f'{fmt} 成品数量与简报不符')
    return products


def validate_uploads(group, release, area, products, suffix, verify_number, expected_per_product=0):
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
        if expected_per_product:
            require(len(refs) == 1, '每张实况宣传图需对应一份锁屏原件')
            mapped.append(group/refs[0])
    require(uploads and (not expected_per_product or all(mapped.count(p) == expected_per_product for p in products)), '宣传图清单不完整')
    if verify_number:
        archive(group, area+'发布文案.md', area)
        for path in (group/area).glob('*'+suffix):
            ws.no_links(group, path)
        verify_number(group, quiet=True)


def identity(path):
    # Reading a report or its PNG may update atime on Windows. Never use it
    # as a change signal. Keep nanosecond timestamps and file identity.
    s = path.stat()
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns,
            s.st_ctime_ns, getattr(s, 'st_file_attributes', None))


def fingerprint(path):
    before = identity(path)
    require(stat.S_ISREG(before[2]), f'不是普通文件 {path}')
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').digest()
    require(identity(path) == before, f'读取期间文件变化 {path}')
    return before, digest


def inventory(root, disposable=None):
    files, directories = [], []
    def visit(folder):
        for entry in folder.iterdir():
            ws.no_links(ws.ROOT, entry)
            if entry.is_dir():
                visit(entry)
            else:
                info = fingerprint(entry)
                require(entry.is_file() and (entry.suffix.lower() in MEDIA or
                        (disposable and disposable(entry))), f'未知文件，保留临时目录 {entry}')
                require(identity(entry) == info[0], f'核验期间文件变化 {entry}')
                files.append((entry, info))
        directories.append(folder)
    ws.no_links(ws.ROOT, root)
    if root.exists():
        visit(root)
    return sorted(files), sorted(directories, key=lambda p: (-len(p.parts), str(p)))


def finalize_release(group, kind, validate, *, disposable=None):
    require('..' not in Path(group).parts, '作品组路径不能含上级跳转')
    group = ws.absolute(group)
    require(ws.group_for(group) == group, '仅接受项目 sets 下的单个作品组')
    ws.require_kind(group, kind)
    root = group/'.tmp'/kind
    import production
    if production.modern(group):
        legacy_disposable = disposable
        state = production.state_path(group)
        def disposable(path):
            return path == state or bool(legacy_disposable and legacy_disposable(path))
    before = inventory(root, disposable)
    number = validate(group)
    files, directories = inventory(root, disposable)
    require(files == before[0] and (directories == before[1] or not before[1] and directories == [root]),
            '核验期间临时目录有变化，请重试')
    # Keep recovery information until every disposable asset has been removed.
    for path, info in sorted(files, key=lambda row: row[0].name=='state.json'):
        require(fingerprint(ws.no_links(ws.ROOT, path)) == info, f'临时文件发生变化 {path}')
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
    print(f'{number} {kind} 归档通过，清理 {len(files)} 个文件，{sum(i[0][4] for _,i in files)/1048576:.1f} MiB')


def run_cli(finalize, *, legacy=False):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', type=Path)
    if legacy:
        parser.add_argument('--live', action='store_true')
    parser.add_argument('--platform', default='xhs')
    args = parser.parse_args()
    try:
        if legacy:
            finalize(args.group, args.live, args.platform)
        else:
            finalize(args.group, args.platform)
    except (OSError, ValueError, KeyError, IndexError, TypeError, ImportError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f'收尾未完成，保留尚未清理的文件。{exc}\n')
