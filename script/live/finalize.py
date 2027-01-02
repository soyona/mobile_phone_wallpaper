"""Validate and clean a live release."""
import io
import json
import re
import subprocess
import tempfile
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
from script.live.verify_number import verify as verify_number
from release_archive import rows, section
import workspace as ws
import work_number


def check_replay(config, target):
    """Rebuild from archived inputs. UUIDs differ, compare decoded frames and still."""
    group = ws.group_for(config)
    cfg = json.loads(config.read_text('utf-8-sig'))
    for key in ('master', 'still', 'prearranged'):
        if key == 'prearranged' and key not in cfg:
            continue
        source = ws.absolute(config.parent/cfg[key])
        archive(group, source.relative_to(group).as_posix(), 'motion')
    sys.path.insert(0, str(work_number.SCRIPT/'livp'))
    from livp import read
    from timeline import FF, pillow_heif
    pillow_heif.register_heif_opener()
    scratch = group/'.tmp/live'
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as stage:
        folder = Path(stage)
        rebuilt = folder/'lock.livp'
        subprocess.run([sys.executable, '-B', '-X', 'utf8', str(work_number.SCRIPT/'motion/live.py'),
                        'lock', str(config), str(rebuilt)], check=True, stdout=subprocess.DEVNULL)

        def decoded(path):
            (_, photo), (_, video) = read(path.read_bytes())
            with Image.open(io.BytesIO(photo)) as im:
                still = im.size, im.convert('RGB').tobytes()
            movie = folder/'decoded.mov'
            movie.write_bytes(video)
            frames = subprocess.check_output(FF+['-i', str(movie), '-map', '0:v:0',
                                              '-fps_mode', 'passthrough', '-f', 'framemd5', '-'])
            return still, frames
        require(decoded(target) == decoded(rebuilt), f'实况复现不一致 {target.name}')


def check_archive(group, platform, verify=verify_number, replay=check_replay):
    require(platform == 'xhs', '平台参数错误')
    import production
    if production.modern(group):
        return production.check(group, platform, verify, replay)
    number, record, release = validate_release(group, 'live', platform)
    motion = section(record, '实况制作与验收')[0]
    for name in re.findall(r'motion/[^\n|`，；]+?\.(?:py|ps1|js|json|mp4|mov|png|blend|bin)\b', motion, re.I):
        archive(group, name, 'motion')
    tested = {r[0] for r in rows(motion)
              if len(r) == 7 and r[-1] in ('通过', '已通过') and all(r)}

    def check_product(group, row, target):
        require(row[2] in tested, f'缺少实况真机验收 {target.name}')
        configs = re.findall(r'motion/[^|`\n，；]+?\.json', row[4])
        require(len(configs) == 1, f'缺少实况配置路径 {target.name}')
        return archive(group, configs[0], 'motion')

    products = validate_products(group, record, '.livp', 'LIVP', check_product)
    validate_uploads(group, release, 'publish/xhs/live/', products, '.livp', verify, 3)
    for target, config in products.items():
        replay(config, target)
    return number


def finalize(group, platform='xhs', *, verify=verify_number, replay=check_replay):
    finalize_release(group, 'live', lambda path: check_archive(path, platform, verify, replay))


if __name__ == '__main__':
    run_cli(finalize)
