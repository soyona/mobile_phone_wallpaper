"""Check the live timeline, encoders and mockup assets."""
import io
import subprocess
import sys
import uuid
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'motion'))
from live import FF, cover, load_profile, pillow_heif, prepare_timeline, require, studio, wallpaper_template


def check():
    prepare_timeline(load_profile(), compact=True, dense=True)
    wallpaper_template()
    studio()
    subprocess.run(FF + ['-f','lavfi','-i','color=s=64x64','-frames:v','1','-c:v','libx265',
                         '-x265-params','log-level=error','-f','null','-'], check=True)
    png = io.BytesIO()
    Image.new('RGB',(64,64)).save(png,'PNG')
    require(pillow_heif.open_heif(cover(png.getvalue(),str(uuid.uuid4()).upper().encode())).size
            == (64,64), 'HEIC smoke test failed')
    print('Live OK: timeline, HEIC, HEVC, Studio-01')


if __name__ == '__main__':
    check()
