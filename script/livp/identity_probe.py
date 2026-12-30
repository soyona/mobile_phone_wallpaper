"""Private E/F controls. Preserve the camera's encoded image, audio and movie."""
from pathlib import Path
import io
import uuid

from livp import inspect, package, read, require, words
from render import extract_template
import pillow_heif
from PIL import Image


def note(photo):
    with Image.open(io.BytesIO(photo)) as img:
        return img.getexif().get_ifd(34665)[37500]


def create(source, minimal, dest):
    pillow_heif.register_heif_opener()
    extract_template(source)  # Restrict byte-level edits to the known control.
    (pi, photo), (vi, movie) = read(source.read_bytes())
    full = note(photo)
    old = full[1300:1336]
    require(len(full) == 1637 and photo.count(old) == 1 and movie.count(old) == 2,
            "Unexpected camera identifier layout")
    short = note(read(minimal.read_bytes())[0][1])
    require(len(short) == 69 and short[:14] == full[:14], "Unexpected D MakerNote")
    tag = b'\x92\x7c\x00\x07' + words(len(full), 750)
    require(photo.count(tag) == photo.count(full) == 1, "Unexpected EXIF layout")
    with Image.open(io.BytesIO(photo)) as im:
        pixels = im.tobytes()
    for name in ('E-id', 'F-note'):
        uid = str(uuid.uuid4()).upper().encode()
        if name == 'E-id':
            still = photo.replace(old, uid)
            require(still.replace(uid, old) == photo, "Changed camera data")
        else:
            # Shorten the TIFF entry in place. Padding keeps all HEIF offsets intact.
            reduced = short[:32] + uid + b'\0'
            still = photo.replace(tag, tag[:4]+words(len(reduced),750))
            still = still.replace(full, reduced.ljust(len(full), b'\0'))
            require(note(still) == reduced, "Minimal Apple note mismatch")
        raw = package([(pi, still), (vi, movie.replace(old, uid))])
        (_, a), (_, m) = inspect(raw)
        require(m.replace(uid, old) == movie and uid in note(a), "Pair mismatch")
        with Image.open(io.BytesIO(a)) as im:
            require(im.size == (3024,4032) and im.tobytes() == pixels, "Changed pixels")
        with (dest / (name+'.livp')).open('xb') as f:
            f.write(raw)
        print(name, len(raw), 'pixel and movie checks passed')


if __name__ == '__main__':
    from livp import lab_folder
    folder = lab_folder()
    create(Path('inbox/success.livp'), folder/'D-cover.livp', folder)
