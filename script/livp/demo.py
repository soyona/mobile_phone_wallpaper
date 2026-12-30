"""Render a silent eclipse motion test source. No camera pixels or audio."""
import subprocess
import sys
from pathlib import Path
from render import W,H,N
import imageio_ffmpeg
import numpy as np

def demo(dest):
    y,x=np.ogrid[:H,:W]
    x=(x.astype('f')-W*.48)/W
    y=(y.astype('f')-H*.57)/W
    r=np.hypot(x,y)-.378
    theta=np.arctan2(y,x)
    outside=np.maximum(r,0)
    halo=np.exp(-outside*15)*(r>=0)
    edge=np.exp(-abs(r)*440)
    core=6*np.exp(-abs(r)*9)
    colors=np.array([1,.54,.24],dtype='f')
    cmd=[imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-n','-f','rawvideo',
         '-pix_fmt','rgb24','-s',f'{W}x{H}','-r','60','-i','pipe:0','-an','-c:v','libx264',
         '-crf','11','-preset','veryfast','-pix_fmt','yuv420p',str(dest)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for i in range(N):
            t=i/(N-1)
            phase=2*np.pi*(t*t*(3-2*t))
            g=np.cos(theta+2.25-phase)
            shine=np.exp((g-1)*30)
            light=halo*(2+48*shine+10*np.exp((g-1)*2))+edge*(42+190*shine+65*g*g)
            rgb=(core+2+edge*120*shine)[:,:,None]+light[:,:,None]*colors
            proc.stdin.write(np.clip(rgb,0,255).astype('uint8').tobytes())
    if proc.returncode:
        raise SystemExit(proc.returncode)

if __name__=='__main__':
    from livp import workspace
    dest = workspace.output(Path(sys.argv[1]), kind='live')
    dest.parent.mkdir(parents=True, exist_ok=True)
    demo(dest)
