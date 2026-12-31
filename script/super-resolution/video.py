"""Local SDR clip test. Writes candidates only, never an accepted asset."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
import re
import shutil
import subprocess as sp
import time
from pathlib import Path

import tempfile

ROOT = Path(__file__).resolve().parents[2]
PRE = ROOT / "preprocessing"
AV = PRE / "input/av"
TMP = PRE / ".tmp"
COLOR = "setsar=1,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709"


def ffmpeg():
    # Reuse the project's pinned binary, without importing its Python packages.
    binaries = ROOT / ".runtime/livp/ffmpeg/imageio_ffmpeg/binaries"
    exe = binaries / "ffmpeg-win-x86_64-v7.1.exe"
    if not exe.is_file():
        raise FileNotFoundError("Missing project FFmpeg. See script/super-resolution/README.md")
    return [str(exe), "-nostdin", "-hide_banner", "-xerror", "-protocol_whitelist", "file,pipe"]


def probe(args, clip):
    res = sp.run(ffmpeg() + clip + ["-map", "0:v:0", "-vf", "showinfo",
                 "-an", "-f", "null", "-"], stderr=sp.PIPE, check=True)
    log = res.stderr.decode(errors="replace")
    info = re.findall(r"config in time_base: (\d+/\d+), frame_rate: (\d+/\d+)", log)
    frames = re.findall(r" n:\s*\d+ pts:\s*(-?\d+).*? fmt:(\S+).*? sar:(\S+) s:(\d+)x(\d+) i:(\w)", log)
    if len(info) != 1 or not frames:
        raise ValueError("No usable video or format changed within selection")
    tb, fps = map(Fraction, info[0])
    fmt, sar, w, h, scan = frames[0][1:]
    if any(f[1:] != frames[0][1:] for f in frames) or fmt != "yuv420p" or scan != "P" or sar != "1/1":
        raise ValueError("Requires constant progressive 8-bit YUV420 and square pixels")
    tags = set(re.findall(r"color_range:(\S+) color_space:(\S+) color_primaries:(\S+) color_trc:(\S+)", log))
    if len(tags) != 1:
        raise ValueError("Missing or inconsistent color tags")
    tag = next(iter(tags))
    if tag[0] not in ("tv","unknown") or any(t not in ("bt709","unknown") for t in tag[1:]):
        raise ValueError("Requires SDR BT.709 limited range")
    if "unknown" in tag and not args.assume_709:
        raise ValueError("Confirm limited-range BT.709 before using --assume-709")
    if fps <= 0 or any(abs(fps*t-round(fps*t)) > .01 for t in (args.start,args.end)) or abs(len(frames) - fps*(args.end-args.start)) > .1 or any(
            abs(int(row[0])*tb*fps-i) > .1 for i,row in enumerate(frames)):
        raise ValueError("Require CFR, complete clip and frame-aligned start/end")
    if log.count("Audio:") > 1:
        raise ValueError("Multiple audio streams: select a single track before processing")
    return int(w), int(h), fps, len(frames), "Audio:" in log


def convert(args, source, out):
    clip = ["-ss", str(args.start), "-t", str(args.end-args.start), "-i", str(source)]
    w,h,fps,n,audio = probe(args, clip)
    W,H = w*args.scale,h*args.scale
    if W*H > 16777216 or w%2 or h%2:
        raise ValueError("Unsupported size")
    config = json.loads((ROOT/".runtime/upscayl.local.json").read_text(encoding="utf-8-sig"))
    engine, models = Path(config["engine"]), Path(config["models"])
    model = args.model or config["model"]
    if model == "real-esrgan-2x":
        models = ROOT / ".runtime/sr2x/models"
    suffix_scale = re.search(r"-([234])x$", model)
    if suffix_scale:
        native = int(suffix_scale[1])
        if args.native is not None and args.native != native:
            raise ValueError("Model name and --native disagree")
        args.native = native
    elif args.native is None:
        raise ValueError("Specify --native for this model")
    if not re.fullmatch(r"[\w-]+",model) or not engine.is_file():
        raise ValueError("Check Upscayl configuration")
    for suffix in (".bin", ".param"):
        if not (models/(model+suffix)).is_file():
            raise FileNotFoundError(model+suffix)
    if shutil.disk_usage(out.parent).free < (w*h+W*H*2)*n*4 + 512*1024**2:
        raise OSError("Insufficient estimated free space")
    ff = ffmpeg()+["-loglevel","error"]
    attrs = ["-c:v","libx264","-threads","4","-preset","veryfast","-crf","0",
             "-pix_fmt","yuv420p","-color_range","tv","-colorspace","bt709",
             "-color_primaries","bt709","-color_trc","bt709","-movflags","+faststart"]
    out.mkdir()
    report = dict(source=str(source.relative_to(ROOT)) if source.is_relative_to(ROOT) else source.name,
                  start=args.start,end=args.end,input=[w,h],output=[W,H],fps=str(fps),
                  frames=n,audio=audio,model=model,native=args.native,engine=config.get("version"),
                  assume_709=args.assume_709,status="running")
    for path,key in [(source,"input_sha256"),(models/(model+".bin"),"model_sha256")]:
        with path.open("rb") as f:
            report[key] = hashlib.file_digest(f,"sha256").hexdigest()
    def save():
        (out/"run.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    save()
    t = time.monotonic()
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        src, dst = Path(tmp)/"input", Path(tmp)/"output"
        src.mkdir()
        dst.mkdir()
        sp.run(ff+clip+["-map","0:v:0","-an","-vf","scale=in_color_matrix=bt709:in_range=tv:out_range=pc,format=rgb24",
               "-fps_mode","passthrough","-n",str(src/"%06d.png")],check=True)
        with (out/"engine.log").open("xb") as log:
            sp.run([str(engine),"-i",str(src),"-o",str(dst),"-m",str(models),
                    "-n",model,"-s",str(args.scale),"-z",str(args.native),"-t","256","-f","png"],
                   stdout=log,stderr=log,check=True)
        for i in range(1,n+1):
            with (dst/f"{i:06}.png").open("rb") as f:
                header=f.read(24)
            if header[16:24]!=W.to_bytes(4,"big")+H.to_bytes(4,"big"):
                raise ValueError("Upscayl returned incorrect dimensions")
        cmd=ff+["-framerate",str(fps),"-i",str(dst/"%06d.png")]
        if audio:
            cmd+=clip+["-map","0:v:0","-map","1:a:0","-c:a","aac","-b:a","192k"]
        cmd+=["-vf","scale=out_color_matrix=bt709:in_range=pc:out_range=tv,format=yuv420p,"+COLOR]
        sp.run(cmd+attrs+["-n",str(out/"candidate.mp4")],check=True)
    report.update(seconds=round(time.monotonic()-t,2))
    if args.compare:
        sp.run(ff+["-loglevel","error"]+clip+["-map","0:v:0","-map","0:a:0?",
               "-c:a","aac","-b:a","192k","-vf",f"scale={W}:{H}:flags=lanczos,{COLOR}",
               "-fps_mode","passthrough"]+attrs+["-n",str(out/"lanczos.mp4")],check=True)
    for name in ["candidate.mp4"] + (["lanczos.mp4"] if args.compare else []):
        path = out/name
        if probe(args,["-i",str(path)]) != (W,H,fps,n,audio):
            raise ValueError("Output mismatch")
        with path.open("rb") as f:
            report[name] = hashlib.file_digest(f,"sha256").hexdigest()
    report.update(status="decoded; pending visual review")
    save()
    print(report)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("task")
    p.add_argument("--start",type=float,default=0)
    p.add_argument("--end",type=float,required=True)
    p.add_argument("--scale",type=int,choices=[2,3,4],default=2)
    p.add_argument("--compare",action="store_true")
    p.add_argument("--model",help="Installed Upscayl model name")
    p.add_argument("--native",type=int,choices=[2,3,4],help="Model scale, inferred from -2x/-3x/-4x")
    p.add_argument("--assume-709",action="store_true")
    args=p.parse_args()
    if not (0<=args.start<args.end and math.isfinite(args.end)):
        p.error("Invalid time range")
    src=args.source if len(args.source.parts)>1 else AV/args.source
    src=src.resolve()
    if AV.resolve()!=AV or not src.is_relative_to(AV) or not src.is_file() or src.suffix.lower() not in (".mp4",".mov",".mkv"):
        p.error("Specify an existing video in preprocessing/input/av/")
    if not re.fullmatch(r"[\w-]+",args.task) or Path(args.task).is_reserved():
        p.error("Use a simple task name")
    if TMP.resolve()!=TMP:
        p.error("Unexpected temporary directory")
    TMP.mkdir(exist_ok=True)
    out=TMP/args.task
    if out.exists() or (PRE/"output"/args.task).exists():
        p.error("Task already exists")

    try:
        convert(args,src,out)
    except BaseException:
        log=out/"run.json"
        if log.is_file() and not log.is_symlink() and out.resolve()==out:
            report=json.loads(log.read_text(encoding="utf8"))
            report["status"]="incomplete; do not deliver"
            log.write_text(json.dumps(report,indent=2),encoding="utf8")
        raise


if __name__=="__main__":
    main()
