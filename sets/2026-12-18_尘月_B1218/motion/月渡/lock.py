"""Prearrange the full rise and stationary crescent for frames 72..85."""
import json,subprocess as sp
import render as scene
M=scene.M
args=[scene.ff,'-loglevel','error','-y','-f','rawvideo','-pix_fmt','gray','-s','856x1852','-r','60','-i','-','-vf','scale=out_range=tv,format=yuv420p','-c:v','libx264','-crf','7','-movflags','+faststart',str(M/'key.mp4')]
with sp.Popen(args,stdin=sp.PIPE) as p:
    data=scene.frame(0,star_tick=309).tobytes()
    for i in range(159):
        if 66<=i<72:
            data=scene.frame(scene.keys[0]*(i-65)/7,star_tick=309+2*(i-65)).tobytes()
        if 72<=i<=85:
            data=scene.frame(scene.keys[i-72],star_tick=323+2*(i-72)).tobytes()
        p.stdin.write(data)
    p.stdin.close()
    if p.wait(): raise RuntimeError('encode')
(M/'motion.json').write_text(json.dumps(dict(master='master.mp4',still='still.png',prearranged='key.mp4'),indent=2)+'\n')
