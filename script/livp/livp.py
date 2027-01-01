"""Windows Live Photo lab. All output paths are exclusive."""
import argparse
import sys
import io
import re
import struct
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import workspace


def lab_folder():
    if len(sys.argv) != 2:
        raise SystemExit('Specify a diagnostic output directory')
    folder = workspace.output(Path(sys.argv[1]), kind='live', folder=True)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def require(ok, message):
    if not ok:
        raise ValueError(message)

def number(b, i):
    return struct.unpack_from(">I", b, i)[0]

def words(*values):
    return struct.pack(">" + "I"*len(values), *values)

def box(kind, payload):
    return words(len(payload)+8) + kind + payload

def children(data):
    i = 0
    while i < len(data):
        n = number(data, i)
        require(8 <= n <= len(data)-i, "Unsupported or truncated MOV box")
        yield data[i:i+n]
        i += n

def kind(b):
    return b[4:8]

def get(data, path):
    for k in path.split():
        data = next((b for b in children(data[8:]) if kind(b)==k), None)
        require(data is not None, f"Missing box {k}")
    return data

def tracks(mov):
    moov = next((b for b in children(mov) if kind(b)==b'moov'), None)
    require(moov, "Missing moov")
    return [b for b in children(moov[8:]) if kind(b)==b'trak']

def table(track):
    return get(track,b'mdia minf stbl')

def codec(track):
    return get(table(track),b'stsd')[20:24]

def comment(z):
    fields = bytearray()
    codes = {'.heic':2,'.jpeg':5,'.mov':3}
    for f in z.infolist():
        name = f.filename.encode()
        fields.extend(struct.pack(">HII",codes[Path(f.filename).suffix.lower()],
                                  f.header_offset+30+len(name),f.file_size))
    return (fields+b'1000LIVP').hex().upper().encode()

def package(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        for info, data in entries:
            f = zipfile.ZipInfo(info.filename,info.date_time)
            f.create_system = 0
            f.create_version = 0
            z.writestr(f,data)
            f.external_attr = 0
        z.comment = comment(z)
    return buf.getvalue()

def read(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        files = z.infolist()
        require(len(files)==2 and all(f.compress_type==0 and not f.extra and
                f.flag_bits in (0,2048) for f in files), "Expected two stored LIVP resources")
        require(files[1].filename.lower().endswith('.mov') and
                Path(files[0].filename).stem==Path(files[1].filename).stem,"Pair names differ")
        require(z.comment==comment(z),"Unsupported LIVP trailer or offsets")
        return [(f,z.read(f)) for f in files]

def inspect(raw):
    entries = read(raw)
    (fi,a),(fv,m) = entries
    print("CRC + LIVP index OK",fi.filename,len(a),a[8:12],fv.filename,len(m))
    ids = lambda b:set(re.findall(rb'(?i)[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}',b))
    print("Shared UUIDs:",len(ids(a)&ids(m)))
    payloads=[]
    pos=0
    for part in children(m):
        if kind(part)==b'mdat':
            payloads.append((pos+8,pos+len(part)))
        pos+=len(part)
    for t in tracks(m):
        st = table(t)
        md = get(t,b'mdia mdhd')
        scale, ticks = struct.unpack_from('>II',md,20)
        n = number(get(st,b'stsz'),16)
        timing = get(st,b'stts')
        runs = list(struct.iter_unpack(">II",timing[16:]))
        require(sum(c for c,d in runs)==n and sum(c*d for c,d in runs)==ticks,"Timing mismatch")
        off = get(st,b'stco')
        sz=get(st,b'stsz')
        fixed=number(sz,12)
        runs={first:count for first,count,_ in struct.iter_unpack(">III",get(st,b'stsc')[16:])}
        used=count=0
        for index,(pos,) in enumerate(struct.iter_unpack(">I",off[16:]),1):
            count=runs.get(index,count)
            length=count*fixed if fixed else sum(number(sz,20+4*i) for i in range(used,used+count))
            require(count and any(start<=pos and pos+length<=end for start,end in payloads),
                    "Chunk outside media payload")
            used+=count
        require(used==n,"Invalid chunk sample count")
        print(codec(t).decode(),n,"samples",round(ticks/scale,4),"s",scale,"Hz",
              " ".join(x.decode() for x in re.findall(rb'com\.apple\.quicktime\.(?!com)([a-z-]+)',st)))
    return entries

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=["inspect","repack","make","unpack"])
    cli.add_argument("source",type=Path)
    cli.add_argument("output",type=Path,nargs="?")
    cli.add_argument("--template",type=Path,help="Legacy diagnostic mode with local camera template")
    cli.add_argument("--rotate",action="store_true",help="Store both resources landscape and display portrait")
    cli.add_argument("--legacy",action="store_true",help="Reproduce the unverified 60 fps experiment")
    cli.add_argument("--key",action="store_true",help="Map a complete action to the configured default lock window")
    size=cli.add_mutually_exclusive_group()
    size.add_argument("--fullscreen",action="store_true",help="Test 1284 x 2778 on the J timeline")
    size.add_argument("--compact",action="store_true",help="Test the default lock size on the J timeline")
    size.add_argument("--hybrid",action="store_true",help="Enlarged still with default lock video")
    size.add_argument("--master",type=Path,help="Matching HD PNG with default lock video")
    size.add_argument("--wide1080",action="store_true",help="Test 1080 x 2336 on the J timeline")
    args=cli.parse_args()
    if args.key and (args.action!='make' or args.legacy or args.rotate or args.template or
                     args.fullscreen or args.compact or args.hybrid or args.wide1080):
        cli.error("--key only combines with make and optionally --master")
    if (args.fullscreen or args.compact or args.wide1080 or args.hybrid or args.master) and (args.action!='make' or args.legacy or args.rotate or args.template):
        cli.error("Display size options require make with the default timeline")
    if args.action=="inspect":
        inspect(args.source.read_bytes())
        return
    if args.action=="unpack":
        require(args.output,"Specify a new output directory")
        args.output = workspace.output(args.output, [args.source], 'live')
        entries=inspect(args.source.read_bytes())
        args.output.mkdir(parents=True)
        for name,(_,data) in zip(("photo.heic","motion.mov"),entries):
            with (args.output/name).open("xb") as f:
                f.write(data)
        return
    paired=args.action=='make' and args.source.suffix.lower()=='.livp'
    if paired and not args.master:
        cli.error("Pair an existing LIVP with --master PNG")
    suffix='-hd' if paired else '-key' if args.key else ''
    name = args.source.stem+suffix+'.livp'
    dest = args.output
    if dest is None:
        if workspace.group_for(args.source):
            dest = Path(name)
        elif args.source.resolve().is_relative_to(workspace.ROOT/'inbox'):
            cli.error('Reference input requires an explicit output outside root inbox')
        else:
            dest = args.source.with_name(name)
    dest = workspace.output(dest, [args.source], 'live')
    dest.parent.mkdir(parents=True, exist_ok=True)
    require(dest.suffix.lower()==".livp" and not dest.exists(),"Use a new .livp output path")
    if args.action=="repack":
        raw=args.source.read_bytes()
        result=package(read(raw))
        require([d for _,d in read(raw)]==[d for _,d in read(result)],"Resource mismatch")
        print("Byte-identical archive:",result==raw)
    elif args.legacy or args.rotate or args.template:
        from render import render
        result=render(args.source,args.template,rotate=args.rotate)
    else:
        from timeline import build
        if args.master:
            from size_probe import with_master
            result=with_master(args.source,args.master,key=args.key)
        elif args.key:
            result=build(args.source,compact=True,dense=True,retime=True)
        else:
            result=build(args.source,fullscreen=args.fullscreen,compact=args.compact or args.hybrid,wide1080=args.wide1080)
            if args.hybrid:
                from size_probe import larger_still
                result=larger_still(result)
    inspect(result)
    with dest.open('xb') as f:
        f.write(result)
    print(dest)

if __name__=="__main__":
    main()
