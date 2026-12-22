from pathlib import Path
import sys
M=Path(__file__).resolve().parent
root=M.parents[3]
sys.path[:0]=[str(root/'script/motion'),str(root/'script/livp')]
from live import verify
import tempfile
import probe
tl=probe.tl
def extended(native,compact,dense):
    ts,info,mark,ticks,idx=probe.original(native,compact,dense)
    pts=[round(i*462/72) for i in range(73)]
    ticks=[b-a for a,b in zip(pts,pts[1:])]+[30]*13+ticks[85:]
    assert sum(ticks)==1586 and sum(ticks[:85])==mark
    for k in (0,3): ts[k]=probe.remap(ts[k],ticks)
    return ts,info,mark,ticks,idx
tl.prepare_timeline=extended
from size_probe import larger_still
from PIL import Image
data=larger_still(tl.build(M/'key.mp4',compact=True,dense=True),Image.open(M/'still.png'))
with tempfile.TemporaryDirectory() as temp: verify(data,Path(temp),True)
out=root/'.tmp/B1218/月渡/A4/月渡_延时测试.livp'
with out.open('xb') as f: f.write(data)
