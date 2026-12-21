// Rebuild the two original B1220 inputs without overwriting the archived files.
const {spawn}=require('node:child_process'),{once}=require('node:events')
const path=require('node:path')
const [ff,mode,output]=process.argv.slice(2)
if(!ff||!['key','master'].includes(mode)||!output)throw Error('node render.cjs ffmpeg.exe key|master new.mp4')
const w=856,h=1852
const args=['-v','error','-nostdin','-n']
const input=spawn(ff,[...args,'-loop','1','-framerate','60','-i',path.join(__dirname,'still.png'),
  '-vf','scale=856:1852:flags=lanczos','-frames:v','159','-pix_fmt','gray','-f','rawvideo','pipe:1'],{stdio:['ignore','pipe','inherit']})
const outputVideo=spawn(ff,[...args,'-f','rawvideo','-pix_fmt','gray','-s','856x1852','-r','60','-i','pipe:0',
  '-vf','scale=in_range=full:out_range=tv,format=yuv420p','-c:v','libx264','-crf','10','-preset','fast','-an',output],{stdio:['pipe','ignore','inherit']})
const pi=Math.PI
function animate(src,f){
  // Remap the normal-speed preview onto the original lock animation.
  const preview=mode==='master'
  if(preview) f=73+12*Math.min(1,Math.max(0,(f-10)/90))
  const t=f<77 ? .69*(preview ? Math.max(0,(f-73)/4) : f/77) :
    f<=85 ? .69+.31*(f-77)/8 : 1+(f-85)/73
  {
    const p=.185+.099*(f-77)
    const strength=Math.max(0,Math.min(1,(f-73)/4,(85-f)/2))
    const mix=.5-.5*Math.cos(pi*strength)
    for(let y=700;y<1660;y++){
      for(let x=0;x<w;x++){
        const j=y*w+x,b=src[j]
        if(b<=5)continue
        const d=x/w-.24*(y/h-.65)-p
        const spec=Math.exp(-d*d*73)*1.65+Math.exp(-d*d*290)*4

        const lit=.34*b+(247-.34*b)*(1-Math.exp(-spec*(b-5)/154))
        src[j]=Math.round(b+(lit-b)*mix)
      }
    }
  }
  const a=56*Math.sin(pi*t),b=25*Math.sin(2*pi*t)
  const frame=Buffer.alloc(w*h)
  const proj=new Float32Array(w)
  const lift=new Float32Array(w)
  for(let i=0;i<w;i++){
    const u=Math.min(1,Math.max(0,(i-98)/660))
    const s=Math.sin(pi*u),d=Math.sin(2*pi*u)
    const damping=1-.59*Math.min(1,Math.max(0,(t-.6)/1.2))
    const disp=(a*s+b*d)*damping
    const depth=(a*d-b*s)*(.42*damping)
    const scale=1800/(1800-depth)
    proj[i]=428+(i-428)*scale
    lift[i]=disp*scale
  }
  // Inverse projection and bilinear sampling keep the bright strands continuous.
  let i=0
  for(let x=0;x<w-1;x++){
    while(i<w-2 && proj[i+1]<x)i++
    const r=(x-proj[i])/(proj[i+1]-proj[i])
    const dy=lift[i]*(1-r)+lift[i+1]*r
    const inv=Math.abs(x-428)>1?(i+r-428)/(x-428):1/(proj[429]-proj[428])
    const j0=Math.floor(i+r),dx=i+r-j0
    for(let y=620;y<1690;y++){
      const sy=1190+(y+dy-1190)*inv
      const iy=Math.floor(sy),v=sy-iy,j=iy*w+j0
      frame[y*w+x]=Math.round((1-v)*((1-dx)*src[j]+dx*src[j+1])+v*((1-dx)*src[j+w]+dx*src[j+w+1]))
    }
  }
  return frame
}
async function main(){
  let f=0,buf=Buffer.alloc(w*h),n=0
  for await(const part of input.stdout){
    let p=0
    while(p<part.length){
      const count=part.copy(buf,n,p);n+=count;p+=count
      if(n===buf.length){
        if(!outputVideo.stdin.write(animate(buf,f++)))await once(outputVideo.stdin,'drain')
        n=0
      }
    }
  }
  outputVideo.stdin.end()
  if((await once(outputVideo,'exit'))[0]||f!==159||n)throw Error('Incomplete render')
}
main().catch(e=>{outputVideo.kill();throw e})

