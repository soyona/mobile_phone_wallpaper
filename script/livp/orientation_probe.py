"""Private G/H diagnostics for the two verified local camera controls."""
import io
import uuid
from pathlib import Path

from livp import inspect, package, read, require, words
from render import extract_template, minimal_exif
import pillow_heif
from PIL import Image, ImageCms, ImageChops, ImageStat


def create(folder):
    pillow_heif.register_heif_opener()
    extract_template(Path('inbox/success.livp'))
    (pi, photo), (vi, movie) = read((folder/'F-note.livp').read_bytes())
    src = Image.open(io.BytesIO(photo))
    old = src.getexif().get_ifd(34665)[37500][32:-1]
    require(len(old)==36 and movie.count(old)==2 and photo.count(old)==1, 'Unknown pair')
    start = photo.index(b'Exif\0\0MM\0*')
    size = len(src.info['exif'])
    require((start,size)==(4664,2482) and words(start-4,size+4) in photo,
            'Unexpected EXIF extent')
    profile = ImageCms.ImageCmsProfile(io.BytesIO(src.info['icc_profile']))
    pixels = ImageCms.profileToProfile(src, profile, ImageCms.createProfile('sRGB'))
    pixels.info.clear()
    for name in ('G-rotation','H-exif'):
        dest = folder/(name+'.livp')
        uid = str(uuid.uuid4()).upper().encode()
        exif = minimal_exif(uid)
        if name == 'G-rotation':
            buf = io.BytesIO()
            landscape = pixels.transpose(Image.Transpose.ROTATE_90)
            pillow_heif.from_pillow(landscape).save(buf, quality=94, exif=exif)
            still = buf.getvalue()
            expected = pixels
        else:
            still = photo[:start]+exif.ljust(size,b'\0')+photo[start+size:]
            expected = src
        decoded = Image.open(io.BytesIO(still))
        require(b'irot\x03' in still and b'ispe'+words(0,4032,3024) in still,
                'Unexpected HEIC storage geometry')
        require(decoded.size==src.size and decoded.info['original_orientation']==6,
                'Unexpected display orientation')
        require(decoded.getexif().get_ifd(34665)[37500][32:-1]==uid, 'Bad ID')
        error = ImageStat.Stat(ImageChops.difference(decoded,expected)).mean
        require(max(error)<5 if name=='G-rotation' else max(error)==0, 'Image mismatch')
        raw = package([(pi,still),(vi,movie.replace(old,uid))])
        (_,a),(_,m) = inspect(raw)
        require(a==still and m.replace(uid,old)==movie,'Resource mismatch')
        print(name, len(raw), error)
        with dest.open('xb') as f:
            f.write(raw)


if __name__ == '__main__':
    from livp import lab_folder
    create(lab_folder())
