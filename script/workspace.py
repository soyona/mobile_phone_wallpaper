"""Paths shared by the production CLIs. Never discover groups by listing sets."""
import os
import re
import stat
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEGACY_NUMBER = r'[A-Z][0-9]{4}'
WORK_NUMBER = rf'(?:{LEGACY_NUMBER}|[SL][0-9]{{4}}[a-z])'
PREFIX = {'static': 'S', 'live': 'L'}


def absolute(path):
    return Path(os.path.abspath(path))


def no_links(base, path):
    """Check each component before following it, including dangling junctions."""
    current = base
    for part in absolute(path).relative_to(base).parts:
        current /= part
        try:
            info = current.lstat()
        except FileNotFoundError:
            break
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f'拒绝链接或重解析点 {current}')
    return absolute(path)


def group_for(path):
    path = absolute(path)
    sets = ROOT/'sets'
    if path.is_relative_to(sets) and path != sets:
        parts = path.relative_to(sets).parts
        kind = parts[0]
        depth = 2 if kind in PREFIX else 1
        if len(parts) < depth:
            raise ValueError(f'请指定具体作品组 {path}')
        group = sets.joinpath(*parts[:depth])
        number = rf'{PREFIX[kind]}[0-9]{{4}}[a-z]' if depth == 2 else LEGACY_NUMBER
        if not re.fullmatch(rf'\d{{4}}-\d\d-\d\d_.+_{number}', group.name):
            raise ValueError(f'无效作品组 {group}')
        if not no_links(ROOT, group/'记录.md').is_file() and not (
                depth == 2 and no_links(ROOT, group/'生成提示词.md').is_file()):
            raise ValueError(f'缺少作品记录 {group}')
        return group


def require_kind(group, kind):
    sets = ROOT/'sets'
    location = group.relative_to(sets).parts
    if len(location) == 2:
        types = {location[0]}
    else:
        record = (group/'记录.md').read_text('utf-8-sig')
        types = set(re.findall(r'(?m)^(?:### |交付类型：[ \t]*)(static|live)[ \t]*$', record))
    if types and kind not in types:
        raise ValueError(f'作品组与当前 {kind} 流程不匹配：{group}')


def protect(path):
    path = absolute(path)
    if path.is_relative_to(ROOT/'inbox'):
        raise ValueError('根目录 inbox 仅供素材输入')
    if path.is_relative_to(ROOT):
        no_links(ROOT, path)
    resolved = path.resolve()
    if resolved.is_relative_to(ROOT/'inbox'):
        raise ValueError('根目录 inbox 仅供素材输入')
    if resolved.is_relative_to(ROOT/'sets') and resolved != path:
        raise ValueError('请使用作品组真实路径')
    return path


def output(path, sources=(), kind='static', *, folder=False, required=False):
    """Infer the group from explicit paths. Keep standalone tools usable outside sets."""
    if path is not None and '..' in Path(path).parts:
        raise ValueError('输出路径不能含上级跳转')
    groups = {g for p in sources if (g := group_for(p))}
    if path is not None and (g := group_for(path)):
        groups.add(g)
    if len(groups) > 1:
        raise ValueError('输入输出跨作品组')
    if not groups:
        if required or path is None:
            raise ValueError('请指定作品组内的输入或临时输出路径')
        return protect(path)
    group = groups.pop()
    require_kind(group, kind)
    root = group/'.tmp'/kind
    if path is None:
        path = root
    elif Path(path).parent == Path('.') and Path(path).name not in ('', '..'):
        path = root/path
    path = protect(path)
    if not path.is_relative_to(root) or (not folder and path == root):
        raise ValueError(f'临时输出须位于 {root}')
    return path


if __name__ == '__main__':
    import sys
    print(output(Path(sys.argv[2]), [Path(sys.argv[1])]))
