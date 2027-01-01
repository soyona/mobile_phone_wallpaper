"""Explicit, post-acceptance registration for the standard static template."""
import hashlib
import os
import re
import tempfile
from pathlib import Path

from PIL import Image
import workspace as ws
from release_archive import archive, require, rows, section
from release_number import check_copy
from work_number import read_set, SIZE


def same_file_contents(a,b):
    def digest(path):
        with path.open('rb') as stream:
            return hashlib.file_digest(stream,'sha256').digest()
    require(digest(a)==digest(b), f'归档与验收候选不一致 {b.name}')


def fill_table(group, record, header, lines):
    path = ws.no_links(ws.ROOT,group/'记录.md')
    raw = path.read_bytes()
    current = raw.decode('utf-8-sig')
    nl = '\r\n' if '\r\n' in current else '\n'
    require(current.replace('\r\n','\n') == record,'记录已变动，请重新核对')
    matches = list(re.finditer(r'(?m)^\| '+re.escape(header)+r'[^\n]*\n\|[- |:]+\|[ \t]*\n',record))
    require(len(matches)==1, f'未找到唯一标准表格 {header}')
    start = matches[0].end()
    end = start
    while record[end:].startswith('|'):
        end = record.find('\n',end)
        if end<0:
            end=len(record)
            break
        end+=1
    existing = record[start:end]
    body = '\n'.join(lines)+'\n'
    if existing.strip()==body.strip():
        return
    require(not existing.strip(' |\n\t'),f'{header} 已有记录，保留原内容，请手动核对')
    updated = (record[:start]+body+record[end:]).replace('\n',nl)
    encoding = 'utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8'
    with tempfile.NamedTemporaryFile(dir=group, delete=False) as temp:
        tmp = Path(temp.name)
        temp.write(updated.encode(encoding))
    try:
        require(path.read_bytes()==raw,'写入前记录已变化')
        os.replace(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)


def register_products(group, record, jobs, items, specs, check):
    require(isinstance(items,list) and len(items)==len(jobs),'按导出清单逐项提供验收信息')
    lines, seen = [],set()
    originals = {job[1] for job in jobs}
    for job,item in zip(jobs,items):
        i,src,w,h,_,boxes,_,options = job
        target,tier = specs[w,h]
        require(isinstance(item,list) and len(item)==3 and all(isinstance(v,str) and v.strip()
                and not re.search(r'[\r\n|]',v) for v in item),'需 [候选相对路径,成品文件名,处理及验收依据]')
        rel,name,method = item
        candidate = archive(group,'.tmp/static/'+rel,'.tmp/static')
        require(candidate.relative_to(group/'.tmp/static').parts[0].startswith('export-set-')
                and len(candidate.relative_to(group/'.tmp/static').parts)>=3
                and candidate.relative_to(group/'.tmp/static').parts[1]==f'{i:02}-{target}-{tier}',
                '候选与设备或作品不符')
        out = archive(group,'wallpapers/'+name,'wallpapers')
        require(out not in originals and out not in seen and name.endswith('.png'),'成品名重复或与原图冲突')
        seen.add(out)
        same_file_contents(candidate,out)
        with Image.open(out,formats=['PNG']) as image:
            require(image.size==(w,h),'成品尺寸不符')
            image.verify()
        check(out,boxes)
        with Image.open(src) as im:
            scale = f'{im.width} × {im.height}，{w/im.width:.3f}×'
        preprocessing = f'，灰阶 {options}' if options else ''
        lines.append(f'| {target}/{tier} | {src.relative_to(group).as_posix()} | '
                     f'{out.relative_to(group).as_posix()} | {w} × {h} | {scale}{preprocessing}，{method} |')
    fill_table(group,record,'目标设备与比例 |',lines)


def register_publications(group, record, jobs, folder, names, describe):
    require(isinstance(folder,str) and re.fullmatch('compose-set-[a-z0-9_]+',folder),'须提供候选批次目录名')
    lines=[]
    for i,job in enumerate(jobs):
        name=names(i,job[0])
        candidate=archive(group,f'.tmp/static/{folder}/{name}','.tmp/static')
        out=archive(group,'publish/xhs/'+name,'publish/xhs')
        same_file_contents(candidate,out)
        with Image.open(out,formats=['PNG']) as image:
            require(image.size==SIZE,'宣传图画布错误')
            image.verify()
        lines.append(describe(group,name,job))
    fill_table(group,record,'上传图片（相对本组，按上传顺序） |',lines)


LABELS = {'standard':'iPhone 系列','iphone-duo-outer':'iPhone Duo 外屏',
          'iphone-duo-inner':'iPhone Duo 内屏','ipad-landscape':'iPad 横屏',
          'macbook-landscape':'MacBook'}


def draft_copy(group, record, sizes, specs, data, count):
    """One paid bundle. Creative fields are supplied only after visual acceptance."""
    require(isinstance(data,dict) and set(data)=={'name','title','poem','style'},'需 name/title/poem/style')
    for field,value in data.items():
        require(isinstance(value,str) and value.strip() and not re.search(r'[\[\]\x60\r]',value)
                and (field=='poem' or '\n' not in value),f'文案字段错误 {field}')
    number=read_set(group)
    name,title=data['name'],data['title']
    require(title.startswith(name+'｜') and len(title)<=20 and len(title)>len(name)+1,'笔记标题格式或长度错误')
    products = [r for r in rows(section(record,'壁纸成品')[0]) if len(r)>=5 and r[2].startswith('wallpapers/')]
    require(len(products)==len(sizes)*count,'成品表未完整登记')
    found=set()
    dimensions=[]
    for row in products:
        path=archive(group,row[2],'wallpapers')
        require(path not in found,'成品重复')
        found.add(path)
        with Image.open(path,formats=['PNG']) as image:
            w,h=image.size
            require(re.fullmatch(rf'{w}\s*×\s*{h}',row[3]),'记录像素错误')
            dimensions.append((w,h))
    require(all(dimensions.count(size)==count for size in sizes),'成品档位不符')
    lines=[]
    tiers=set()
    for size in sizes:
        target,tier=specs[size]
        require(target in LABELS and tier in ('4k','8k'),'特殊规格请按模板单独撰写')
        label=LABELS[target]
        if target=='standard' and tier=='4k':
            label='iPhone 经典竖屏'
        elif target=='standard' and (2160,3840) in sizes:
            label='iPhone 全面屏'
        tiers.add(tier.upper())
        lines.append(f'· {label}｜{tier.upper()}｜{size[0]} × {size[1]} 像素')
    top=max(tiers)
    require(all(t.upper() in tiers for t in re.findall(r'\d+[kK]',title)),'笔记标题档位错误')
    product=next((f'{number}｜{name}｜{tag}' for tag in (top+'高清壁纸',top+'壁纸','壁纸')
                  if len(f'{number}｜{name}｜{tag}')<=20),None)
    require(product,'商品标题过长，需缩短作品名')
    text=(Path(__file__).resolve().parents[1]/'workflows/static/publish.md').read_text('utf-8-sig')
    template=section(text,'静态')[0]
    values={'作品名':name,'编号':number,'实际档位':' / '.join(sorted(tiers)),
            '总张数':str(len(products)),'实际格式':'PNG','风格':data['style'],
            '设备规格清单':'\n'.join(lines),'为这件壁纸原创的几句诗或短散文':data['poem']}
    def render(label):
        block=section(template,label,3)[0]
        matches=re.findall(r'(?ms)^\x60{3}text\n(.*?)\n\x60{3}$',block)
        require(len(matches)==1,'文案模板结构变化，请复核')
        return re.sub(r'\[([^]\n]+)\]',lambda m:values[m[1]],matches[0])
    parts=['## 发布笔记']
    for label,content in [('笔记标题',title),('笔记正文',render('笔记正文')),
                          ('商品标题',product),('商品介绍',render('商品介绍'))]:
        if label=='商品标题':
            parts.append('## 个人售卖')
        parts.extend(['### '+label,'\x60\x60\x60text\n'+content+'\n\x60\x60\x60'])
    result='\n\n'.join(parts)+'\n'
    check_copy(result,number)
    dest=ws.no_links(ws.ROOT,group/'publish/xhs/发布文案.md')
    with dest.open('x',encoding='utf8',newline='\n') as f:
        f.write(result)
    print(f'文案待自检 标题 {len(title)}/{len(product)} 字，成品 {len(products)} 张')
