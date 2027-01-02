"""XHS identifiers belong to the final mockup canvas only."""
import base64
import datetime
import io
import json
import re
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageColor, ImageStat
import workspace

SCRIPT = Path(__file__).resolve().parent
CONFIG = json.loads((SCRIPT.parent / 'library/brand/work-number.json').read_text('utf-8'))
SIZE = (1080, 1440)


def validate(number):
    if not re.fullmatch(workspace.WORK_NUMBER, number):
        raise ValueError(f'Invalid setId: {number}')
    datetime.date(2000, int(number[1:3]), int(number[3:5]))
    return number


def read_set(folder):
    date = folder.name.split('_', 1)[0]
    number = folder.name.rsplit('_', 1)[-1]
    day = datetime.date.fromisoformat(date)
    if not (folder/'记录.md').exists() and (folder/'生成提示词.md').is_file():
        prefix = workspace.PREFIX.get(folder.parent.name)
        if not prefix or not number.startswith(prefix) or validate(number)[1:5] != day.strftime('%m%d'):
            raise ValueError(f'Inconsistent date or setId in {folder}')
        return number
    record = (folder / '记录.md').read_text('utf-8-sig')
    ids = re.findall(r'(?m)^- 编号：[ \t]*(\S+)[ \t]*$', record)
    if validate(number)[1:5] != day.strftime('%m%d') or ids != [number]:
        raise ValueError(f'Inconsistent date or setId in {folder}')
    return number


def resolve(paths, explicit=None):
    groups = set()
    for path in paths:
        group = workspace.group_for(path)
        if group is None:
            for parent in Path(path).resolve().parents:
                container = parent.parent
                if container.name in workspace.PREFIX and container.parent.name.lower() == 'sets':
                    groups.add(parent)
                    break
                if container.name.lower() == 'sets':
                    groups.add(parent)
                    break
        else:
            groups.add(group)
    if len(groups) > 1:
        raise ValueError('Mixed publication sets')
    if groups:
        number = read_set(groups.pop())
        if explicit is not None and number != explicit:
            raise ValueError('setId conflicts with publication set')
        return number
    return validate(explicit) if explicit is not None else None


@lru_cache(maxsize=32)
def layout(number):
    # GDI+ matches the approved type rendering. Reuse one mask across all live frames.
    shell = shutil.which('pwsh.exe')
    if not shell:
        raise ValueError('Work number rendering requires PowerShell 7 (pwsh.exe)')
    try:
        raw = subprocess.check_output([shell, '-NoProfile', '-NonInteractive',
            '-File', str(SCRIPT / 'work-number-mask.ps1'), validate(number)])
    except subprocess.CalledProcessError as exc:
        raise ValueError('Cannot render work number, check Segoe UI and PowerShell') from exc
    mask = Image.open(io.BytesIO(base64.b64decode(raw))).getchannel('A')
    if not mask.getbbox():
        raise ValueError('Empty number mask')
    mask = mask.crop(mask.getbbox())
    right, bottom = SIZE[0]-CONFIG['right'], SIZE[1]-CONFIG['bottom']
    return (right-mask.width, bottom-mask.height, right, bottom), mask


def draw(image, number):
    if image.size != SIZE:
        raise ValueError('Expected XHS mockup')
    box, mask = layout(number)
    region = image.crop(box)
    if max(hi-lo for lo, hi in region.getextrema()) > 32:
        raise ValueError('Number area occupied or uneven, check framing')
    level = ImageStat.Stat(region.convert('L')).mean[0]
    if 95 < level < 165:
        raise ValueError('Insufficient contrast for work number')
    ink = CONFIG['ink' if level >= 165 else 'lightInk']
    image.paste(ImageColor.getrgb(ink), box, mask)

