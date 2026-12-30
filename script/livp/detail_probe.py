"""Render the matching wave frame at 2.5x M resolution, with no bitmap enlargement."""
import io
from pathlib import Path
from size_probe import larger_still
from motion_probe import waves, N
from livp import read
from PIL import Image
import numpy as np


def master(raw):
    ref=Image.open(io.BytesIO(read(raw)[0][1]))
    small=np.array(ref.resize((321,695)),dtype=float)
    y,x=np.ogrid[:695,:321]
    def position(i):
        t=i/(N-1)
        return round(500*t*t*(3-2*t))
    def error(i):
        frame=waves((2*x+.5+position(i))/642,((y+.5)*1389/695-.5)/642)
        return np.abs(frame-small).mean()
    index=min(range(64,72),key=error)
    print('Matched source frame (zero-based):',index)
    out=Image.new('RGB',(2140,4630))
    for top in range(0,out.height,256):
        y,x=np.ogrid[top:min(top+256,out.height),:out.width]
        rgb=waves(((x+.5)*.3-.5+position(index))/642,((y+.5)*.3-.5)/642)
        out.paste(Image.fromarray(rgb),(0,top))
    return out


if __name__=='__main__':
    from livp import lab_folder
    folder = lab_folder()
    import pillow_heif
    pillow_heif.register_heif_opener()
    raw=(folder/'M-compact.livp').read_bytes()
    image=master(raw)
    result=larger_still(raw,image)
    with (folder/'P-detail.livp').open('xb') as f:
        f.write(result)
    with (folder/'P-detail.png').open('xb') as f:
        image.save(f,format='PNG')
