"""Pair the M reference movie with a resized frame or a rendered master."""
import io
import subprocess
import tempfile
import uuid
from pathlib import Path

from livp import get, inspect, number, package, read, tracks
from render import cover, require
from lock_settings import DEFAULT_LOCK_SIZE, MARKER_TICKS, STILL_SIZE, QUALITY
from timeline import FF, build
import pillow_heif
from PIL import Image, ImageChops, ImageStat


def with_master(source,path,*,key=False,compact_size=DEFAULT_LOCK_SIZE):
    with Image.open(path,formats=['PNG']) as im:
        require(im.size==STILL_SIZE and im.mode=='RGB' and not im.is_animated
                and 'transparency' not in im.info,f'Expected an opaque {STILL_SIZE} RGB PNG')
        if source.suffix.lower()=='.livp':
            raw=source.read_bytes()
        else:
            raw=build(source,compact=True,dense=key,retime=key,compact_size=compact_size)
        return larger_still(raw,im,compact_size=compact_size)


def larger_still(raw,master=None,*,compact_size=DEFAULT_LOCK_SIZE):
    pillow_heif.register_heif_opener()
    (pi, photo), (vi, movie) = read(raw)
    original = Image.open(io.BytesIO(photo))
    old = original.getexif().get_ifd(34665)[37500][32:-1]
    require(original.size == compact_size and len(old)==36 and movie.count(old)==1,
            'Expected the M pair')
    marker = number(get(tracks(movie)[-1],b'edts elst'),16)
    require(marker==MARKER_TICKS, 'Unexpected marker')
    uid = str(uuid.uuid4()).upper().encode()
    if master is None:
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)/'m.mov'
            p.write_bytes(movie)
            png = subprocess.check_output(FF+['-noautorotate','-i',str(p),
                '-vf',r'select=eq(n\,39),scale=2778:1284:flags=lanczos',
                '-frames:v','1','-f','image2pipe','-c:v','png','-'])
    else:
        require(master.size==STILL_SIZE,f'Expected {STILL_SIZE} master')
        buf=io.BytesIO()
        master.transpose(Image.Transpose.ROTATE_90).save(buf,format='PNG')
        png=buf.getvalue()
    still = cover(png,uid,rotate=True)
    check = Image.open(io.BytesIO(still))
    expected=(1284,2778) if master is None else master.size
    require(check.size==expected and check.info['original_orientation']==6,
            'Unexpected display geometry')
    require(check.getexif().get_ifd(34665)[37500][32:-1]==uid,'Invalid still ID')
    error = ImageStat.Stat(ImageChops.difference(original,check.resize(original.size))).mean
    print('Mean RGB error at M size:',error)
    require(max(error)<QUALITY['maxError'],'Cover alignment failed')
    name = 'LIVE_'+uid[:8].decode()+'.HEIC'
    pi.filename,vi.filename = name+'.heic',name+'.mov'
    out = package([(pi,still),(vi,movie.replace(old,uid))])
    (_,a),(_,m) = inspect(out)
    require(m.replace(uid,old)==movie and a==still,'Resource mismatch')
    return out


if __name__=='__main__':
    from livp import lab_folder
    folder = lab_folder()
    result = larger_still((folder/'M-compact.livp').read_bytes())
    with (folder/'O-cover.livp').open('xb') as f:
        f.write(result)
