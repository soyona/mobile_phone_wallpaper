"""Check one XHS release against its group record, copy and rendered pixels."""
import re
from pathlib import Path

import numpy as np
from PIL import Image

import work_number as wn


def check_copy(text, number):
    blocks = re.findall(r'(?ms)^```(?:text)?[ \t]*\n(.*?)^```[ \t]*$', text)
    if not blocks or len(blocks) % 4:
        raise ValueError('发布文案.md 缺少完整的四个复制区')
    for i, block in enumerate(blocks):
        ids = re.findall(r'(?:[SL][0-9]{4}[a-z]|[A-Za-z][0-9]{4})(?![0-9])', block)
        if ids != ([number] if i % 4 in (1, 2) else []):
            raise ValueError(f'发布文案.md 第 {i+1} 区编号错误，预期 {number}')
        if i % 4 == 2 and not block.startswith(number+'｜'):
            raise ValueError(f'商品标题开头缺少{number}｜')


def check_pixels(region, mask, live=False):
    # Check the actual glyph shapes, including counters, against local background.
    pixels = np.asarray(region.convert('L'), dtype=float)
    alpha = np.asarray(mask, dtype=float)/255
    bg = np.median(pixels[alpha == 0])
    ink = wn.CONFIG['ink' if bg >= 165 else 'lightInk']
    value = Image.new('RGB', (1, 1), ink).convert('L').getpixel((0, 0))
    error = abs(pixels - (bg*(1-alpha) + value*alpha))
    if error.mean() > (8 if live else 4) or np.percentile(error, 99) > (35 if live else 16):
        raise ValueError('编号缺失、错位或字形不符')


def publication(group, kind, folder, pattern, multiple=1):
    if (root := wn.workspace.group_for(group)) is not None:
        wn.workspace.require_kind(root, kind)
    number = wn.read_set(group)
    check_copy((folder/'发布文案.md').read_text('utf-8-sig'), number)
    paths = sorted(folder.glob(pattern))
    if not paths or len(paths) % multiple:
        raise ValueError('宣传图数量错误')
    if (group/'记录.md').exists():
        record = (group/'记录.md').read_text('utf-8-sig')
        prefix = folder.relative_to(group).as_posix()+'/'
        listed = re.findall(re.escape(prefix)+r'([^/|`\n]+?\.(?:png|livp))', record)
        if set(listed) != {p.name for p in paths}:
            raise ValueError('宣传图与记录.md 文件清单不一致')
    for index, path in enumerate(paths, 1):
        if not path.name.startswith(f'{index:02}-'):
            raise ValueError(f'{path.name} 上传顺序错误')
    return number, paths
