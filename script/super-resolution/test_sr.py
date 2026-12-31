"""Offline integration smoke test using a generated clip in a temporary folder."""
from argparse import Namespace
from pathlib import Path
import subprocess as sp
import tempfile
from unittest.mock import patch
import compare
from video import COLOR, convert, ffmpeg


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp).resolve()
        clip=root/"test.mp4"
        sp.run(ffmpeg()+["-loglevel","error","-f","lavfi","-i","testsrc2=size=128x72:rate=30:duration=1",
            "-f","lavfi","-i","anullsrc=r=48000:cl=stereo:d=1","-vf",COLOR,
            "-c:v","libx264","-c:a","aac",str(clip)],check=True)
        args=Namespace(start=.2,end=.4,scale=2,native=4,model="upscayl-lite-4x",compare=True,assume_709=False)
        convert(args,clip,root/"result")
        with patch.object(compare,"TMP",root), patch("sys.argv",["compare","result","--crop","2","4","32","48"]):
            compare.main()
        assert (root/"result/review-2-4-32-48/03.png").is_file()
        assert not any((root/"result").glob("tmp*"))


if __name__=="__main__":
    main()
