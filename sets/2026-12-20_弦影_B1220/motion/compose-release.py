import datetime
import subprocess
import sys
import tempfile
import uuid
import zipfile
from pathlib import Path
sys.path.insert(0,'script/livp')
from render import assemble, cover, package
import imageio_ffmpeg
sys.path.insert(0,'script/motion')
from live import verify
# Reproduce only the two published B1220 composites, with the actual release geometry.
master=Path(__file__).resolve().parent/'master.mp4'
d=Path(sys.argv[1])
d.mkdir(parents=True,exist_ok=False)
out=master.parent.parent/'publish/xhs/live'
ff=[imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-nostdin','-xerror']
for i,w,h,x,y in [(1,548,1186,266,112),(2,564,1220,258,96)]:
    base=next(out.glob(f'0{i}-*.png'))
    uid=str(uuid.uuid4()).upper().encode()
    path=d/f'promo{i}.mov'
    filt=f'[1:v]tpad=start_mode=clone:start=15,scale={w}:{h}:flags=lanczos,crop={w-24}:560:12:{600-y}[a];[0:v][a]overlay={x+12}:600:format=yuv444,format=yuv420p'
    subprocess.run(ff+['-y','-loop','1','-framerate','60','-i',str(base),'-i',str(master),'-filter_complex',filt,'-frames:v','120','-an','-map_metadata','-1','-c:v','libx265','-preset','fast','-crf','15','-x265-params','log-level=error:bframes=0:pools=4','-tag:v','hvc1','-video_track_timescale','600','-movie_timescale','600',str(path)],check=True)
    mov=assemble(path.read_bytes(),None,uid)
    heic=cover(base.read_bytes(),uid)
    name='LIVE_'+uid[:8].decode()+'.HEIC'
    data=package([(zipfile.ZipInfo(name+ext,datetime.datetime.now().timetuple()[:6]),b) for ext,b in [('.heic',heic),('.mov',mov)]])
    with tempfile.TemporaryDirectory() as folder:
        verify(data,Path(folder),False)
    with (d/base.with_suffix('.livp').name).open('xb') as f:
        f.write(data)
