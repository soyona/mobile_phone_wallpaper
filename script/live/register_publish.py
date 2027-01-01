"""Record a user-confirmed XHS publication without reopening the delivery."""
import argparse
import datetime
import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import workspace as ws


def register(group, date=None, link=None):
    group = ws.absolute(group)
    if ws.group_for(group) != group:
        raise ValueError('请指定单个实况作品组')
    ws.require_kind(group, 'live')
    if date is not None and datetime.date.fromisoformat(date).isoformat() != date:
        raise ValueError('请用 YYYY-MM-DD 填写实际发布日期')
    if link is not None:
        url = urlsplit(link)
        if url.scheme not in ('http', 'https') or not url.hostname or re.search(r'[\s\x00-\x1f]', link):
            raise ValueError('请提供单行 HTTP(S) 作品链接')
    path = ws.no_links(ws.ROOT, group/'记录.md')
    original = path.read_bytes()
    text = original.decode('utf-8')
    sections = re.split(r'(?m)(?=^## )', text)
    hits = [i for i, s in enumerate(sections) if s.splitlines()[:1] == ['## 平台发布']]
    if len(hits) != 1:
        raise ValueError('需唯一的平台发布章节')
    pos = hits[0]
    blocks = re.split(r'(?m)(?=^### )', sections[pos])
    hits = [i for i,b in enumerate(blocks) if b.startswith(('### 小红书\n','### 小红书\r\n'))
            and re.search(r'(?m)^交付类型：[ \t]*live[ \t]*\r?$', b)]
    if len(hits) != 1:
        raise ValueError('需唯一的小红书实况发布记录')
    idx = hits[0]
    block = blocks[idx]
    def field(name):
        found = list(re.finditer(rf'(?m)^{name}：([^\r\n]*)\r?$', block))
        if len(found) != 1:
            raise ValueError(f'需唯一字段 {name}')
        return found[0]
    if field('发布准备')[1].strip() != '已完成':
        raise ValueError('请先核实发布准备状态')
    missing = []
    for name, value in [('发布状态','已发布'), ('发布日期',date), ('作品链接',link)]:
        match = field(name)
        old = match[1].strip()
        empty = ('', '待补充', '未发布') if name == '发布状态' else ('', '待补充')
        if old not in empty and value and old != value:
            raise ValueError(f'{name}与已有记录冲突，原记录未更改')
        if old in empty:
            block = block[:match.start(1)] + (value or '待补充') + block[match.end(1):]
            if not value:
                missing.append(name)
    blocks[idx] = block
    sections[pos] = ''.join(blocks)
    updated = ''.join(sections).encode('utf-8')
    if updated != original:
        with tempfile.TemporaryDirectory(dir=group) as temp:
            staged = Path(temp)/path.name
            staged.write_bytes(updated)
            if path.read_bytes() != original:
                raise ValueError('记录已变化，请重新核实')
            staged.replace(path)
    return missing


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', type=Path)
    parser.add_argument('--date')
    parser.add_argument('--link')
    args = parser.parse_args()
    try:
        missing = register(args.group, args.date, args.link)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print('小红书实况已登记' + ('，待补充 ' + '、'.join(missing) if missing else ''))
