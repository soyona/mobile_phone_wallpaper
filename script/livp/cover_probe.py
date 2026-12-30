"""Private diagnostic: replace only the still resource and refresh the pair ID."""
import datetime
import io
import re
import uuid
import zipfile
from pathlib import Path

from livp import inspect, package, read, require
from render import cover
import pillow_heif
from PIL import Image, ImageCms, ImageChops, ImageStat


def probe(raw):
    pillow_heif.register_heif_opener()
    (_, photo), (_, movie) = read(raw)
    ids = {s for s in re.findall(rb'[0-9A-F]{8}(?:-[0-9A-F]{4}){3}-[0-9A-F]{12}', movie)
           if s in photo}
    require(len(ids) == 1, "Expected one common UUID")
    old = ids.pop()
    uid = str(uuid.uuid4()).upper().encode()
    # Use the displayed portrait orientation and normalize the native profile
    # before passing bare pixels to the production HEIC writer.
    src = Image.open(io.BytesIO(photo))
    require(src.size == (3024, 4032), "Unexpected control dimensions")
    profile = ImageCms.ImageCmsProfile(io.BytesIO(src.info['icc_profile']))
    pixels = ImageCms.profileToProfile(src, profile, ImageCms.createProfile('sRGB'))
    pixels.info.clear()
    png = io.BytesIO()
    pixels.save(png, format='PNG')
    new_photo = cover(png.getvalue(), uid)
    decoded = Image.open(io.BytesIO(new_photo))
    require(decoded.size == src.size, "Display size changed")
    require(decoded.getexif().get_ifd(34665)[37500][32:-1] == uid, "Bad HEIC UUID")
    diff = ImageStat.Stat(ImageChops.difference(pixels, decoded)).mean
    print("Mean absolute RGB error:", diff)
    require(max(diff) < 5, "Still changed unexpectedly")
    name = 'LIVE_' + uid[:8].decode() + '.HEIC'
    stamp = datetime.datetime.now().timetuple()[:6]
    output = package([(zipfile.ZipInfo(name + ext, stamp), data) for ext, data in
                      [('.heic', new_photo), ('.mov', movie.replace(old, uid))]])
    (_, _), (_, check) = inspect(output)
    require(check.replace(uid, old) == movie, "Unexpected MOV changes")
    return output


if __name__ == '__main__':
    from livp import lab_folder
    folder = lab_folder()
    result = probe(Path('inbox/success.livp').read_bytes())
    with (folder/'D-cover.livp').open('xb') as f:
        f.write(result)
