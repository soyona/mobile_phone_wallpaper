"""Verify the static XHS output, copy and number."""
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


def verify(group, *, quiet=False):
    number, paths = publication(group, 'static', group/'publish/xhs', '*.png')
    box, mask = wn.layout(number)
    for i, path in enumerate(paths, 1):
        try:
            with Image.open(path) as im:
                if im.size != wn.SIZE:
                    raise ValueError('画布尺寸错误')
                check_pixels(im.crop(box), mask)
        except (ValueError, OSError, subprocess.CalledProcessError) as error:
            raise ValueError(f'{path.name} 预期 {number}，{error}') from error
    count = len(paths)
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

