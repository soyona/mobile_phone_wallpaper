"""Shared publication index. Never traverse other groups."""
import datetime
import hashlib
import os
import re
import tempfile
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

import workspace as ws

HEADER = """# 壁纸发布记录

| 作品编号 | 作品名称 | 发布时间 | 发布平台 |
| --- | --- | --- | --- |
"""
ROW = re.compile(r'\| (\w+) \| \[(.+)\]\(([^()|]+)\) \| ([^|]+) \| ([^|]+) \|')


def validate(value):
    if not re.fullmatch(r'\d{4}-\d\d-\d\d(?: \d\d:\d\d)?', value):
        raise ValueError('发布时间须为 YYYY-MM-DD 或 YYYY-MM-DD HH:mm')
    datetime.datetime.fromisoformat(value)
    return value


@contextmanager
def locked():
    # Keep the lock outside the repository and independent of replaced files.
    key = hashlib.sha256(os.fsencode(os.path.normcase(ws.ROOT))).hexdigest()
    with (Path(tempfile.gettempdir()) / ('wallpaper-' + key + '.lock')).open('a+b') as lock:
        if os.name == 'nt':
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        yield  # Closing the handle releases the lock, including after a crash.


def replace(path, before, after):
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        temp = Path(folder)/path.name
        temp.write_bytes(after)
        if ws.no_links(ws.ROOT, path).read_bytes() != before:
            raise ValueError(f'{path.name} 记录已变动，请重新核对')
        temp.replace(path)


class Publication:
    def __init__(self, group, platform, supplied, correct, now):
        self.record = group/'记录.md'
        self.index = ws.no_links(ws.ROOT, ws.ROOT/'发布记录.md')
        self.original = self.index.read_bytes()
        body = self.original.decode('utf-8-sig').replace('\r\n', '\n')
        if not body.startswith(HEADER):
            raise ValueError('发布总表表头异常')
        self.rows = {}
        for line in body[len(HEADER):].splitlines():
            match = ROW.fullmatch(line)
            if not match:
                raise ValueError('发布总表格式异常，请核对')
            number, label, target, stamp, site = match.groups()
            key = (unquote(target).removeprefix('./'), site)
            if key in self.rows:
                raise ValueError('发布总表存在重复记录')
            self.rows[key] = (validate(stamp), line, number, label)
        name, self.number = group.name[11:].rsplit('_', 1)
        self.name = name
        self.label = re.sub(r'([\\\[\]*_<>])', r'\\\1', name).replace('&','&amp;').replace('|','&#124;')
        self.platform = platform
        self.key = (self.record.relative_to(ws.ROOT).as_posix(), platform)
        self.target = ''.join(quote(c, safe='/') if c.isascii() else c for c in self.key[0])
        self.supplied, self.correct, self.now = supplied, correct, now

    def timestamp(self, old, published):
        row = self.rows.get(self.key)
        if row and row[2:] != (self.number, self.label):
            raise ValueError('总表作品编号或名称冲突')
        old = None if old in ('', '待补充') else validate(old)
        if row and old and row[0] != old:
            raise ValueError('总表与组内发布时间冲突，请核实')
        known = old or (row and row[0])
        if self.correct and (not self.supplied or not known):
            raise ValueError('修正时间需要原记录及明确的新时间')
        if self.supplied:
            validate(self.supplied)
            if known and not self.correct and known != self.supplied:
                if known.startswith(self.supplied + ' '):
                    return known
                if not self.supplied.startswith(known + ' '):
                    raise ValueError('发布时间冲突，请确认是否修正')
            return self.supplied
        if published and not known:
            raise ValueError('历史记录缺少发布时间，请提供实际日期')
        return known or self.now

    def commit(self, raw, data, stamp):
        line = f'| {self.number} | [{self.label}]({self.target}) | {stamp} | {self.platform} |'
        self.rows[self.key] = (stamp, line, self.number, self.label)
        rows = sorted(self.rows.values(), key=lambda item: item[0], reverse=True)
        body = HEADER + ''.join(row[1] + '\n' for row in rows)
        if b'\r\n' in self.original:
            body = body.replace('\n', '\r\n')
        updated = body.encode('utf-8-sig' if self.original.startswith(b'\xef\xbb\xbf') else 'utf8')
        if self.record.read_bytes() != raw or self.index.read_bytes() != self.original:
            raise ValueError('记录已变动，请重新核对')
        if raw != data:
            replace(self.record, raw, data)
        if updated != self.original:
            replace(self.index, self.original, updated)
        if self.record.read_bytes() != data or self.index.read_bytes() != updated:
            raise ValueError('发布登记核验失败，请核对后重试')
        return raw != data or updated != self.original


def local_minute():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M')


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


def register(path, platform, date=None, url=None, correct_time=False, *, kind='static'):
    now = local_minute()
    with locked():
        return _register(path, platform, date, url, correct_time, kind, now)


def _register(path, platform, date, url, correct_time, kind, now):
    if '..' in Path(path).parts:
        raise ValueError('作品组路径不能含上级跳转')
    group = ws.absolute(path)
    if ws.group_for(group) != group:
        raise ValueError('请指定单个作品组')
    ws.require_kind(group, kind)
    if kind == 'static' and group.parent != ws.ROOT/'sets/static':
        raise ValueError('请指定标准静态作品组')
    raw = (group/'记录.md').read_bytes()
    lines = raw.decode('utf8').splitlines(True)
    number = group.name.rsplit('_', 1)[1]
    day = datetime.date.fromisoformat(group.name[:10])
    ids = [s.split('：', 1)[1].strip() for s in lines if s.startswith('- 编号：')]
    if (len(number) == 6 and day.strftime('%m%d') != number[1:5]) or (
            (ids or kind == 'static') and ids != [number]):
        raise ValueError('编号或日期不一致')

    def chapter(name):
        return one(sections(lines, range(len(lines)), 2, name), name)

    title = {'xhs': '小红书', 'douyin': '抖音'}[platform]
    release = one((block for block in sections(lines, chapter('平台发布'), 3, title)
                   if any(re.fullmatch(rf'交付类型：[ \t]*{kind}', lines[i].rstrip()) for i in block)),
                  title + kind + '发布记录')

    def field(name, allowed=None, value=None):
        i = one((i for i in release if lines[i].startswith(name + '：')), name)
        old = lines[i].split('：', 1)[1].strip()
        if allowed and old not in allowed:
            raise ValueError(name + '未就绪或存在冲突')
        if value is not None and value != old:
            lines[i] = name + '：' + value + lines[i][len(lines[i].rstrip('\r\n')):]
        return old

    field('交付类型', {kind})
    if kind == 'static':
        for name in ('成品验收', '宣传图验收'):
            field(name, {'通过', '已通过'})
    field('发布准备', {'已完成'})
    allowed = {'未发布', '已发布'} if kind == 'static' else {'', '待补充', '未发布', '已发布'}
    published = field('发布状态', allowed, '已发布') == '已发布'
    i = one((i for i in release if lines[i].startswith(('发布日期：', '发布时间：'))), '发布时间')
    lines[i] = lines[i].replace('发布日期：', '发布时间：', 1)
    post = Publication(group, title, date, correct_time, now)
    stamp = post.timestamp(field('发布时间'), published)
    field('发布时间', value=stamp)
    old = field('作品链接')
    if old not in ('', '待补充'):
        if url is not None and url != old:
            raise ValueError('作品链接与已有记录冲突')
        url = old
    missing = [] if url is not None else ['作品链接']
    if url is not None:
        parsed = urlsplit(url)
        _ = parsed.port
        if (parsed.scheme not in ('http', 'https') or not parsed.hostname
                or parsed.username is not None or re.search(r'[\s\x00-\x1f\\]', url)):
            raise ValueError('作品链接无效')
    field('作品链接', value=url or '待补充')
    if kind == 'static':
        progress = one(sections(lines, chapter('当前进度'), 3, 'static'), '静态进度')
        update_progress(lines, progress, title, missing, raw)
    else:
        # Older live records may lack a structured progress section.
        chapters = list(sections(lines, range(len(lines)), 2, '当前进度'))
        if chapters:
            blocks = list(sections(lines, one(chapters, '当前进度'), 3, 'live'))
            if blocks:
                progress = one(blocks, '实况进度')
                if any(lines[i].startswith((f'- 阶段 06｜{title}：', f'- 待执行：发布至{title}。',
                                            f'- 待执行：{title}发布。')) for i in progress):
                    update_progress(lines, progress, title, missing, raw)
    changed = post.commit(raw, ''.join(lines).encode('utf8'), stamp)
    return dict(setId=number, name=post.name, platform=platform, time=stamp,
                changed=changed, missing=missing)


def update_progress(lines, progress, title, missing, raw):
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
