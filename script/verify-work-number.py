"""Check one XHS release against its group record, copy and rendered pixels."""
import argparse
import io
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

import work_number as wn


def check_copy(text, number):
    blocks = re.findall(r'(?ms)^```(?:text)?[ \t]*\n(.*?)^```[ \t]*$', text)
    if not blocks or len(blocks) % 4:
        raise ValueError('发布文案.md 缺少完整的四个复制区')
    for i, block in enumerate(blocks):
        ids = re.findall(r'[A-Za-z][0-9]{4}(?![0-9])', block)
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


def check_live(path, number, full):
    sys.path.insert(0, str(wn.SCRIPT/'livp'))
    from livp import read
    from timeline import FF, pillow_heif
    pillow_heif.register_heif_opener()
    (_, photo), (_, movie) = read(path.read_bytes())
    with Image.open(io.BytesIO(photo)) as im:
        if im.size != ((1284, 2778) if full else wn.SIZE):
            raise ValueError('实况画幅或排列顺序错误')
        if full:
            return
        box, mask = wn.layout(number)
        check_pixels(im.crop(box), mask, True)
    # Use the same promo timeline as the encoder.
    sys.path.insert(0, str(wn.SCRIPT/'motion'))
    from live import DISPLAY_FRAMES
    crop = f'format=gray,crop={mask.width}:{mask.height}:{box[0]}:{box[1]}'
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp)/'video.mov'
        source.write_bytes(movie)
        data = subprocess.check_output(FF+['-i', str(source), '-vf', crop, '-fps_mode',
                                           'passthrough', '-f', 'rawvideo', '-'])
    size = mask.width * mask.height
    if len(data) != DISPLAY_FRAMES*size:
        raise ValueError('实况帧数错误')
    for offset in range(0, len(data), size):
        check_pixels(Image.frombytes('L', mask.size, data[offset:offset+size]), mask, True)


def verify(group, live, *, quiet=False):
    number = wn.read_set(group)
    folder = group/'publish/xhs'
    if live:
        folder /= 'live'
    check_copy((folder/'发布文案.md').read_text('utf-8-sig'), number)
    paths = sorted(folder.glob('*.livp' if live else '*.png'))
    if not paths or (live and len(paths) % 3):
        raise ValueError('宣传图数量错误')
    record = (group/'记录.md').read_text('utf-8-sig')
    prefix = folder.relative_to(group).as_posix()+'/'
    listed = re.findall(re.escape(prefix)+r'([^/|`\n]+?\.(?:png|livp))', record)
    if set(listed) != {p.name for p in paths}:
        raise ValueError('宣传图与记录.md 文件清单不一致')
    box, mask = wn.layout(number)
    for i, path in enumerate(paths, 1):
        if not path.name.startswith(f'{i:02}-'):
            raise ValueError(f'{path.name} 上传顺序错误')
        try:
            if live:
                check_live(path, number, i % 3 == 0)
            else:
                with Image.open(path) as im:
                    if im.size != wn.SIZE:
                        raise ValueError('画布尺寸错误')
                    check_pixels(im.crop(box), mask)
        except (ValueError, OSError, subprocess.CalledProcessError) as error:
            raise ValueError(f'{path.name} 预期 {number}，{error}') from error
    count = len(paths) - (len(paths)//3 if live else 0)
    if not quiet:
        print(f'作品编号 {number}｜样机 {count}/{count} 与文案通过')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', type=Path)
    parser.add_argument('--live', action='store_true')
    args = parser.parse_args()
    try:
        verify(args.group, args.live)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))

