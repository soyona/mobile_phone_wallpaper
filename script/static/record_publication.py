"""Register a confirmed static post without loading production dependencies."""
import argparse
import datetime
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import workspace as ws


def one(items, name):
    items = list(items)
    if len(items) != 1:
        raise ValueError(f'需要唯一的{name}')
    return items[0]


def sections(lines, scope, level, title):
    heading = '#' * level + ' ' + title
    for i in scope:
        if lines[i].rstrip() == heading:
            end = i + 1
            while end < scope.stop and not re.match(rf'^#{{1,{level}}}\s', lines[end]):
                end += 1
            yield range(i + 1, end)


def register(path, platform, date=None, url=None):
    if '..' in Path(path).parts:
        raise ValueError('作品组路径不能含上级跳转')
    group = ws.absolute(path)
    if group.parent != ws.ROOT/'sets/static' or ws.group_for(group) != group:
        raise ValueError('请指定标准静态作品组')
    record = group/'记录.md'
    raw = record.read_bytes()
    lines = raw.decode('utf8').splitlines(True)
    number = group.name.rsplit('_', 1)[1]
    day = datetime.date.fromisoformat(group.name[:10])
    if day.strftime('%m%d') != number[1:5] or [
        s.split('：', 1)[1].strip() for s in lines if s.startswith('- 编号：')
    ] != [number]:
        raise ValueError('编号或日期不一致')

    def chapter(name):
        return one(sections(lines, range(len(lines)), 2, name), name)

    progress = one(sections(lines, chapter('当前进度'), 3, 'static'), '静态进度')
    title = {'xhs': '小红书', 'douyin': '抖音'}[platform]
    release = one((block for block in sections(lines, chapter('平台发布'), 3, title)
                   if any(re.fullmatch('交付类型： *static', lines[i].rstrip()) for i in block)),
                  title + '静态发布记录')

    def field(name, allowed=None, value=None):
        i = one((i for i in release if lines[i].startswith(name + '：')), name)
        old = lines[i].split('：', 1)[1].strip()
        if allowed and old not in allowed:
            raise ValueError(name + '未就绪或存在冲突')
        if value is not None and value != old:
            lines[i] = name + '：' + value + lines[i][len(lines[i].rstrip('\r\n')):]
        return old

    field('交付类型', {'static'})
    for name in ('成品验收', '宣传图验收'):
        field(name, {'通过', '已通过'})
    field('发布准备', {'已完成'})
    field('发布状态', {'未发布', '已发布'}, '已发布')
    missing = []
    for name, supplied in [('发布日期', date), ('作品链接', url)]:
        old = field(name)
        if old in ('', '待补充'):
            old = None
        if supplied is not None and old and old != supplied:
            raise ValueError(name + '与已有记录冲突')
        value = supplied if supplied is not None else old
        if value is None:
            missing.append(name)
        elif name == '发布日期':
            if datetime.date.fromisoformat(value).isoformat() != value:
                raise ValueError('日期须为 YYYY-MM-DD')
        else:
            parsed = urlsplit(value)
            # Accessing port validates its syntax and range.
            _ = parsed.port
            if (parsed.scheme not in ('http', 'https') or not parsed.hostname
                    or parsed.username is not None or re.search(r'[\s\x00-\x1f\\]', value)):
                raise ValueError('作品链接无效')
        field(name, value=value or '待补充')

    prefix = f'- 阶段 06｜{title}：'
    status = prefix + '已发布。' + ('待补充' + '、'.join(missing) + '。' if missing else '登记完成。')
    entries = [i for i in progress if lines[i].startswith(prefix)]
    pending = [i for i in progress if lines[i].strip() in
               (f'- 待执行：发布至{title}。', f'- 待执行：{title}发布。')]
    if len(pending) > 1 or (entries and pending):
        raise ValueError('发布进度重复')
    summary = ''.join(lines[i] for i in progress if i not in entries + pending)
    for line in summary.splitlines():
        if (title in line or not any(p in line for p in ('小红书', '抖音'))) and re.search(
                '未发布|待发布|等待发布|待.*发布至|待执行.*发布', line):
            raise ValueError('请核对自定义发布待办')
    if not re.search('阶段 *06|发布准备已完成', summary) or re.search('待验收|待确认|暂停|返工中', summary):
        raise ValueError('请核对阶段 06 进度')
    newline = '\r\n' if b'\r\n' in raw else '\n'
    if entries:
        i = one(entries, '发布进度')
        if not re.fullmatch(re.escape(prefix) + '已发布。(登记完成|待补充(发布日期、作品链接|发布日期|作品链接))。', lines[i].rstrip()):
            raise ValueError('已有自定义发布进度，请人工核对')
        lines[i] = status + newline
    elif pending:
        lines[pending[0]] = status + newline
    else:
        i = max(i for i in progress if lines[i].strip())
        lines.insert(i + 1, status + newline)

    data = ''.join(lines).encode('utf8')
    if data != raw:
        with tempfile.NamedTemporaryFile(dir=group, delete=False) as temp:
            tmp = Path(temp.name)
        try:
            tmp.write_bytes(data)
            if ws.no_links(ws.ROOT, record).read_bytes() != raw:
                raise ValueError('记录已变动，请重新核对')
            os.replace(tmp, record)
        finally:
            tmp.unlink(missing_ok=True)
    return dict(setId=number, platform=platform, changed=data != raw, missing=missing)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path')
    parser.add_argument('--platform', required=True, choices=['xhs', 'douyin'])
    parser.add_argument('--date')
    parser.add_argument('--url')
    args = parser.parse_args()
    try:
        print(json.dumps(register(**vars(args)), ensure_ascii=False))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
