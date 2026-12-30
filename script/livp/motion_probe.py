"""Generate a non-private wide-motion control for the wallpaper experiment."""
import subprocess
import sys
from pathlib import Path

from render import N, render
import imageio_ffmpeg
import numpy as np


def scene():
    # A moving crop over a continuous field of folded, copper-coloured waves.
    y, x = np.ogrid[:1389, :1200]
    return waves(x/642,y/642)


def waves(x,y):
    wave = y + .38*np.sin(3*x + .8*y) + .17*np.sin(6*x - 2*y)
    fold = (wave*3 + .25*np.cos(4*x + 3*y)) % 1
    ridge = np.exp(-fold*5)
    grain = np.cos(180*wave + 15*x)
    light = .24 + .6*(1-fold)**2 + .15*ridge + .027*grain
    rgb = light[..., None]*np.array([255, 173, 109]) + [1, 3, 12]
    return np.clip(rgb, 0, 255).astype('uint8')


def build(dest):
    source = dest.with_suffix('.mp4')
    if source.exists() or dest.exists() or dest.suffix != '.livp':
        raise ValueError('Choose a new .livp name and leave the matching .mp4 free')
    image = scene()
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), '-loglevel', 'error', '-n',
           '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '642x1389', '-r', '60',
           '-i', 'pipe:0', '-an', '-c:v', 'libx264', '-pix_fmt', 'yuv444p',
           '-preset', 'veryfast', '-crf', '10', str(source)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for t in np.linspace(0, 1, N):
            pos = round(500*t*t*(3-2*t))
            proc.stdin.write(image[:, pos:pos+642].tobytes())
    if proc.returncode:
        raise SystemExit(proc.returncode)
    raw = render(source)
    with dest.open('xb') as f:
        f.write(raw)


if __name__ == '__main__':
    from livp import workspace
    dest = workspace.output(Path(sys.argv[1]), kind='live')
    dest.parent.mkdir(parents=True, exist_ok=True)
    build(dest)
