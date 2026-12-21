"""Instrument the B1220 silver animation, with frame IDs at the actual MOV timestamps."""
import csv
import io
import struct
import subprocess
import tempfile
from itertools import accumulate
from pathlib import Path

from livp import read, inspect, tracks, table, get, number, require
from timeline import FF, build, payload

ROOT = Path(__file__).resolve().parents[2] / '.tmp' / 'B1220'
HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 856
PlayResY: 1852
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Consolas,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def timing(movie):
    ts = tracks(movie)
    stts = get(table(ts[0]), b'stts')
    require(stts == get(table(ts[3]), b'stts'), 'Metadata time mismatch')
    require(number(get(ts[0], b'mdia mdhd'),20)==600, 'Unexpected time base')
    ticks = list(accumulate((v for n,v in struct.iter_unpack('>II',stts[16:])
                             for _ in range(n)),initial=0))
    key = number(get(ts[4], b'edts elst'),16)
    require(len(ticks)==160 and ticks[85]==key==852,'Expected silver profile')
    return ticks,key


def stamp(i):
    # ASS uses centiseconds. Place each boundary between neighboring source frames.
    cs=max(0,round((i-.5)*100/60))
    return f'0:00:{cs//100:02}.{cs%100:02}'


def labels(ticks,key):
    text=[HEADER]
    csvbuf=io.StringIO()
    writer=csv.writer(csvbuf,lineterminator='\n')
    writer.writerow(['frame','movie_tick_600','movie_ms','relative_to_key_ms','group'])
    for i,t in enumerate(ticks[:-1]):
        zone='A' if t<key-120 else 'B' if t<key else 'K' if t==key else 'C'
        color={'A':'FFFFFF','B':'F3EA43','K':'52D5FF','C':'648AFF'}[zone]
        writer.writerow([i,t,round(t*1000/600,3),round((t-key)*1000/600,3),zone])
        def draw(item):
            text.append(f'Dialogue: 0,{stamp(i)},{stamp(i+1)},Default,,0,0,0,,{item}\n')
        draw(r'{\pos(428,540)\fs36\c&HBABABA&}B1220    /    FRAME')
        draw(r'{\pos(428,657)\fs176\c&H'+color+'&}'+f'{zone} {i:03}')
        draw(r'{\pos(428,775)\fs46}'+f'{t/600:0.3f} s    {(t-key)*1000/600:+05.0f} ms')
        # White guards and eight bits support independent readback after HEVC encoding.
        for n,on in enumerate('1'+f'{i:08b}'+'1'):
            x=188+48*n
            shade='FFFFFF' if on=='1' else '282828'
            draw(r'{\an7\pos('+str(x)+r',822)\p1\c&H'+shade+'&}m 0 0 l 38 0 38 26 0 26')
    return ''.join(text),csvbuf.getvalue()


def main():
    old=read((ROOT/'B1220-silver.livp').read_bytes())[1][1]
    ticks,key=timing(old)
    ass,listing=labels(ticks,key)
    outputs=[ROOT/('timing'+suffix) for suffix in ('.livp','.csv','-preview.mp4','-key.png')]
    require(not any(p.exists() for p in outputs),'Output already exists')
    with tempfile.TemporaryDirectory() as directory:
        tmp=Path(directory)
        (tmp/'time.ass').write_text(ass,encoding='utf-8')
        source=tmp/'marked.mp4'
        subprocess.run(FF+['-i',str(ROOT/'B1220-silver.mp4'),'-an','-vf','ass=time.ass',
                           '-c:v','libx264','-preset','fast','-crf','9','-pix_fmt','yuv420p',
                           str(source)],cwd=tmp,check=True)
        raw=build(source,compact=True,dense=True)
        (_,photo),(_,m)=inspect(raw)
        require(timing(m)==(ticks,key),'Time changed')
        require(all(payload(a,old)==payload(b,m) for a,b in zip(tracks(old)[1:],tracks(m)[1:])),
                'Unexpected audio or timed metadata changes')
        path=tmp/'marked.mov'
        path.write_bytes(m)
        data=subprocess.check_output(FF+['-i',str(path),'-vf','crop=480:26:188:822,format=gray',
            '-fps_mode','passthrough','-enc_time_base:v','1:600','-f','rawvideo','-'])
        require(len(data)==159*480*26,'Frame count changed')
        for i in range(159):
            start=(i*26+13)*480+19
            bits=''.join(str(int(data[start+48*k]>128)) for k in range(10))
            require(bits=='1'+f'{i:08b}'+'1',f'Bad marker at frame {i}: {bits}')
        print('Read back all 159 frame IDs')
        subprocess.run(FF+['-i',str(path),'-an','-vf','fps=60','-c:v','libx264','-crf','13',
                           '-movflags','+faststart',str(outputs[2])],check=True)
        subprocess.run(FF+['-i',str(path),'-vf',r'select=eq(n\,85),scale=428:926',
                           '-frames:v','1',str(outputs[3])],check=True)
        with outputs[0].open('xb') as f:
            f.write(raw)
        outputs[1].write_text(listing,encoding='utf-8')


if __name__=='__main__':
    main()
