"""Validate and clean a static release."""
import re
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1]
if str(SCRIPT) not in sys.path:
    sys.path.insert(0, str(SCRIPT))
if str(SCRIPT.parent) not in sys.path:
    sys.path.insert(0, str(SCRIPT.parent))

from PIL import Image
from release_archive import (archive, finalize_release, require, run_cli,
                             validate_products, validate_release, validate_uploads)
from script.static.verify_number import verify as verify_number


def check_product(group, row, target):
    with Image.open(target, formats=['PNG']) as image:
        w, h = image.size
        require(re.fullmatch(rf'{w} *[×xX] *{h}', row[3]), f'成品尺寸不符 {target.name}')
        image.verify()

def check_archive(group, platform, verify=verify_number):
    number, record, release = validate_release(group, 'static', platform)
    products = validate_products(group, record, '.png', 'PNG', check_product)
    validate_uploads(group, release, f'publish/{platform}/', products, '.png',
                     verify if platform == 'xhs' else None)
    return number


def finalize(group, platform='xhs', *, verify=verify_number):
    finalize_release(group, 'static', lambda path: check_archive(path, platform, verify))


if __name__ == '__main__':
    run_cli(finalize)
