"""Verify the live XHS output, copy and number."""
import io
import tempfile
import argparse
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1]
if str(SCRIPT) not in sys.path:
    sys.path.insert(0, str(SCRIPT))
if str(SCRIPT.parent) not in sys.path:
    sys.path.insert(0, str(SCRIPT.parent))

from PIL import Image
import work_number as wn
from release_number import check_pixels, publication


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


def verify(group, *, quiet=False):
    number, paths = publication(group, 'live', group/'publish/xhs/live', '*.livp', 3)
    for i, path in enumerate(paths, 1):
        try:
            check_live(path, number, i % 3 == 0)
        except (ValueError, OSError, subprocess.CalledProcessError) as error:
            raise ValueError(f'{path.name} 预期 {number}，{error}') from error
    count = len(paths) - len(paths)//3
    if not quiet:
        print(f'作品编号 {number}｜样机 {count}/{count} 与文案通过')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', type=Path)
    args = parser.parse_args()
    try:
        verify(args.group)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))

