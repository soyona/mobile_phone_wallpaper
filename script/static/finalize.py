"""Validate and clean a static release."""
import json
import re
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1]
if str(SCRIPT) not in sys.path:
    sys.path.insert(0, str(SCRIPT))
if str(SCRIPT.parent) not in sys.path:
    sys.path.insert(0, str(SCRIPT.parent))

from PIL import Image
import workspace as ws
from release_archive import (archive, finalize_release, require, run_cli,
                             validate_products, validate_release, validate_uploads)
from script.static.verify_number import verify as verify_number


def check_product(group, row, target):
    with Image.open(target, formats=['PNG']) as image:
        w, h = image.size
        require(re.fullmatch(rf'{w} *[×xX] *{h}', row[3]), f'成品尺寸不符 {target.name}')
        image.verify()

def check_archive(group, platform, verify=verify_number):
    import production
    if production.modern(group):
        return production.check(group, platform, verify)
    number, record, release = validate_release(group, 'static', platform)
    products = validate_products(group, record, '.png', 'PNG', check_product)
    validate_uploads(group, release, f'publish/{platform}/', products, '.png',
                     verify if platform == 'xhs' else None)
    return number


def disposable(group, path):
    if path.name == 'prompt.md':
        saved = ws.no_links(group, group/'生成提示词.md')
        prompt = path.read_text('utf-8-sig').strip('\n')
        return bool(prompt.strip() and saved.is_file() and
                    '\n'+prompt+'\n' in '\n'+saved.read_text('utf-8-sig')+'\n')
    if path.name != 'run.json' or path.stat().st_size > 65536:
        return False
    try:
        raw = path.read_text('utf-8')
        data = json.loads(raw)
        # Match the writer in static_hd.build, including the random job directory.
        base = data['baseline']
        if (not re.fullmatch(r'[^/\\:]+\.png', base) or
                not re.fullmatch(re.escape(base[:-4])+r'-hd-[a-z0-9_]{8}', path.parent.name)):
            return False
        required = {'source_size','target','baseline','status','ratio','points'}
        model = {'model','version','native'}
        if data['status'] == 'unavailable':
            required.add('error')
            if not isinstance(data['error'], str):
                return False
        elif data['status'] in ('review-required','failed-color'):
            required |= model
        else:
            return False
        if 'native' in data:
            required |= model
            if (type(data['native']) is not int or data['native'] not in (2,4)
                    or not isinstance(data['version'],str)
                    or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*-'+str(data['native'])+'x',data['model'])):
                return False
        if set(data) != required or raw != json.dumps(data,ensure_ascii=False,indent=2):
            return False
        if (not all(isinstance(data[k], list) for k in ('source_size','target','points'))
                or type(data['ratio']) is not float):
            return False
        sw,sh = data['source_size']
        w,h = data['target']
        if not all(type(n) is int and n > 0 for n in (sw,sh,w,h)):
            return False
        if not (data['ratio'] == max(w/sw,h/sh) > 1 and data['points'] and
                all(type(x) is type(y) is int and 0 <= x < w and 0 <= y < h
                    for x,y in data['points'])):
            return False
        with Image.open(ws.no_links(group,path.parent.parent/base), formats=['PNG']) as image:
            return image.size == (w,h)
    except (KeyError, TypeError, ValueError, OSError):
        return False


def finalize(group, platform='xhs', *, verify=verify_number):
    finalize_release(group, 'static', lambda path: check_archive(path, platform, verify),
                     disposable=lambda path: disposable(ws.absolute(group),path))


if __name__ == '__main__':
    run_cli(finalize)
