"""Compare finished video.py candidates without modifying the source."""
import argparse
import hashlib
import json
import subprocess as sp
from pathlib import Path
from video import ffmpeg, TMP


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task")
    parser.add_argument("--crop", nargs=4, type=int, required=True, metavar=("X","Y","W","H"))
    args = parser.parse_args()
    task = (TMP/args.task).resolve()
    if task.parent != TMP.resolve() or TMP.resolve() != TMP.absolute():
        parser.error("Expected a local task name")
    meta = json.loads((task/"run.json").read_text(encoding="utf8"))
    files = [task/"lanczos.mp4", task/"candidate.mp4"]
    for path in files:
        if path.resolve().parent != task:
            parser.error("Unexpected file location")
        with path.open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest() != meta[path.name]:
                parser.error("Candidate changed, recheck before comparison")
    w,h = meta["output"]
    x,y,cw,ch = args.crop
    if min(x,y)<0 or min(cw,ch)<2 or x+cw>w or y+ch>h or any(n%2 for n in args.crop):
        parser.error("Crop must be even and inside the output")
    folder=task/f"review-{x}-{y}-{cw}-{ch}"
    folder.mkdir()
    ff=ffmpeg()+["-loglevel","error","-i",str(files[0]),"-i",str(files[1])]
    crop = f"crop={cw}:{ch}:{x}:{y}"
    filters = (f"[0:v]{crop}[l];[1:v]{crop}[r];"
               "[l][r]hstack=inputs=2:shortest=1[out]")
    sp.run(ff+["-filter_complex",filters,"-map","[out]","-an","-c:v","libx264",
               "-crf","12","-preset","veryfast","-movflags","+faststart","-n",
               str(folder/"compare.mp4")],check=True)
    indices=sorted({0,meta["frames"]//2,meta["frames"]-1})
    select="select='"+"+".join(f"eq(n,{i})" for i in indices)+"'"
    sp.run(ff+["-filter_complex",filters.replace("[out]",","+select+"[out]"),
               "-map","[out]","-fps_mode","passthrough","-n",str(folder/"%02d.png")],check=True)
    print(folder,"Left: Lanczos. Right:",meta["model"],"Frames:",indices)


if __name__=="__main__":
    main()
