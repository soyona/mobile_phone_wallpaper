"""Static batch image operations. All generated files stay in the caller's fresh folder."""
from contextlib import redirect_stdout
import io

import numpy as np
from PIL import Image, ImageChops, ImageDraw
from release_archive import require
from review import footprints, review, sheet


def device_for(target):
    return 'mac' if target.startswith('macbook') else 'ipad' if target.startswith('ipad') else 'phone'


def box_ok(box, size):
    return (isinstance(box, list) and len(box) == 4 and all(type(n) is int for n in box)
            and 0 <= box[0] < box[2] <= size[0] and 0 <= box[1] < box[3] <= size[1])


def prepare(path, dest, options):
    """Opt-in grayscale. Only explicitly sampled background boxes may be flattened."""
    require(isinstance(options, dict) and options.keys() <= {'gray','black','limit'}
            and options.get('gray') is True, '预处理需 gray:true')
    boxes = options.get('black', [])
    limit = options.get('limit', 0)
    require(isinstance(boxes,list) and type(limit) is int and 0 <= limit < 255
            and (not boxes or 'limit' in options), '须指定背景黑位上限 limit')
    with Image.open(path) as src:
        require(src.mode == 'RGB' and 'transparency' not in src.info, '须使用不透明 RGB')
        gray = src.convert('L')
        hist = gray.histogram()
        changed = 0
        diff = ImageChops.difference(src,gray.convert('RGB'))
        extrema = diff.getextrema()
        del diff
        for box in boxes:
            require(box_ok(box,src.size), '黑区超出原图')
            require(max(v for _,v in src.crop(box).getextrema()) <= limit,
                    f'黑区含超限内容 {box}，未压暗，请复核')
            region = gray.crop(box)
            changed += region.width*region.height-region.histogram()[0]
            gray.paste(0,box)
        dest.parent.mkdir(parents=True,exist_ok=True)
        gray.convert('RGB').save(dest,icc_profile=src.info.get('icc_profile'))
        print(f'灰阶 {path.name} 最大通道改变量 {max(v for _,v in extrema)} '
              f'暗部1–15/16–31 {sum(hist[1:16])}/{sum(hist[16:32])} 背景归零 {changed}')
    return dest


def compare_points(paths, points, dest, side=224):
    """Native pixels, one column per candidate, same point in each row."""
    canvas = Image.new('RGB',(len(paths)*side,side*len(points)), '#282828')
    for col,path in enumerate(paths):
        with Image.open(path) as im:
            for row,(x,y) in enumerate(points):
                require(0 <= x < im.width and 0 <= y < im.height, f'检查点越界 {x},{y}')
                l,t = [max(0,min(v-side//2,d-side)) for v,d in zip((x,y),im.size)]
                canvas.paste(im.crop((l,t,min(l+side,im.width),min(t+side,im.height))),
                             (col*side,row*side))
    canvas.save(dest)


def adapt_jobs(group, plan, sizes, specs, source):
    allowed = {specs[size][0]: [] for size in sizes}
    for w,h in sizes:
        allowed[specs[w,h][0]].append((w,h))
    for i,work in enumerate(plan,1):
        require(isinstance(work,dict) and {'source','anchor','keep','targets'} <= work.keys()
                and work.keys() <= {'source','anchor','keep','targets','tolerance'}, '适配参数错误')
        path = source(group,work['source'])
        keep, anchor, tol = work['keep'], work['anchor'], work.get('tolerance',0)
        require(type(tol) is int and 0 <= tol < 255, '裁切容差错误')
        with Image.open(path) as im:
            require(im.mode=='RGB' and im.n_frames==1 and im.getexif().get(274,1)==1
                    and 'transparency' not in im.info and box_ok(keep,im.size), '需正向不透明 RGB 和有效保护框')
            require(isinstance(anchor,list) and len(anchor)==2 and all(type(v) is int for v in anchor)
                    and all(a<=v<b for a,v,b in zip(keep,anchor,keep[2:])), '锚点须在保护框内')
            require(isinstance(work['targets'],dict) and work['targets'], '缺少适配画幅')
            for key,values in work['targets'].items():
                require(key in allowed and isinstance(values,list) and len(values)==4
                        and all(type(v) is int for v in values), f'目标错误 {key}')
                w,h,x,y = values
                require(any(w*th==h*tw and 0<w<=tw and 0<h<=th for tw,th in allowed[key]),
                        f'画布比例或尺寸不符 {key}')
                dx,dy = x-anchor[0], y-anchor[1]
                box = [keep[0]+dx,keep[1]+dy,keep[2]+dx,keep[3]+dy]
                require(box_ok(box,(w,h)), f'保护框被裁切 {key}')
                yield i,path,key,(w,h),(dx,dy),box,(x,y),tol


def adapt_all(folder,jobs):
    overview = Image.new('RGB',(420*min(3,len(jobs)),360*((len(jobs)+2)//3)),'#242426')
    draw = ImageDraw.Draw(overview)
    for j,(i,path,key,(w,h),(dx,dy),box,point,tol) in enumerate(jobs):
        out = folder/f'{i:02}-{key}.png'
        with Image.open(path) as src:
            l,t,r,b = max(0,-dx),max(0,-dy),min(src.width,w-dx),min(src.height,h-dy)
            areas = [(0,0,src.width,t),(0,b,src.width,src.height),(0,t,l,b),(r,t,src.width,b)]
            peak = max((v for a in areas if a[2]>a[0] and a[3]>a[1]
                        for _,v in src.crop(a).getextrema()),default=0)
            require(peak<=tol, f'{key} 被裁区域峰值 {peak} 超过 {tol}，请复核')
            result = Image.new('RGB',(w,h))
            result.paste(src,(dx,dy))
            result.save(out,icc_profile=src.info.get('icc_profile'))
            with Image.open(out) as saved:
                check = saved.crop((l+dx,t+dy,r+dx,b+dy))
                require(ImageChops.difference(src.crop((l,t,r,b)),check).getbbox() is None,
                        '重叠区像素不一致')
        device = device_for(key)
        overlaps = [n for n,(a,c,e,f) in enumerate(footprints(device),1)
                    if box[0]<e*w and box[2]>a*w and box[1]<f*h and box[3]>c*h]
        dest = folder/out.stem
        with redirect_stdout(io.StringIO()):
            review(out,dest,device,[point])
        sheet(dest,[point],(w,h))
        result.thumbnail((396,312),Image.Resampling.LANCZOS)
        ox,oy = 420*(j%3),360*(j//3)
        overview.paste(result,(ox+(420-result.width)//2,oy+36+(312-result.height)//2))
        draw.text((ox+12,oy+9), f'{i:02}  {key}  {w} x {h}', fill='white',font_size=16)
        print(f'{out.name} offset={dx},{dy} RGB一致 裁去峰值={peak} 保护框与界面占位交叠={overlaps}')
    overview.save(folder/'overview.png')


def publication_risks(image, view, dest):
    # Fixed XHS layouts only. Never substitute these samples for a whole-screen check.
    layouts = {
        'front': [(280,130),(575,155),(760,155),(540,305),(540,800),(770,1280)],
        'front-borderless': [(288,144),(575,160),(535,820),(770,1260)],
        'outer-closed-portrait': [(142,135),(870,200),(540,860),(930,1280)],
        'ipad-borderless': [(95,400),(600,810),(980,1040)],
        'macbook-borderless': [(95,450),(670,720),(990,980)],
        'macbook-iphone-ipad-borderless': [(660,460),(200,1080),(725,1100),(345,780),(950,720)]
    }
    points = layouts[view]+[(965,1380)]
    canvas = Image.new('RGB',(4*224,224*((len(points)+3)//4)),'#242424')
    for i,(x,y) in enumerate(points):
        l,t = min(max(x-112,0),image.width-224),min(max(y-112,0),image.height-224)
        canvas.paste(image.crop((l,t,l+224,t+224)),(i%4*224,i//4*224))
    canvas.save(dest)
