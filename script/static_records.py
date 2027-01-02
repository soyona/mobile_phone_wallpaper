"""Explicit, post-acceptance registration for the standard static template."""
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

from PIL import Image, PngImagePlugin
import workspace as ws
from release_archive import archive, require, rows, section
from release_number import check_copy
from work_number import read_set, SIZE


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def stamp(image, dest, facts):
    metadata = PngImagePlugin.PngInfo()
    metadata.add_itxt('static-inputs',json.dumps(facts,ensure_ascii=False))
    image.save(dest,pnginfo=metadata)


def evidence(path):
    with Image.open(path,formats=['PNG']) as im:
        require('static-inputs' in im.info, '缺少本批次来源凭据，请改为人工核对')
        return json.loads(im.info['static-inputs'])


def inputs_for(group,job):
    _,view,inputs,options=job
    return [view,options,[[path.relative_to(group).as_posix(),digest(path)] for path,_ in inputs]]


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
    approved_masters,required_masters = {},{}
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
        batch=group/'.tmp/static'/Path(rel).parts[0]/f'{i:02}-{target}-{tier}'
        facts=evidence(ws.no_links(group,batch/'review/sheet.png'))
        require(facts['input']==[src.relative_to(group).as_posix(),digest(src),options,job[4],boxes]
                and facts['outputs'].get(candidate.relative_to(batch).as_posix())==digest(candidate)==digest(out),
                '原图、导出计划或候选内容与验收批次不符')
        which = candidate.relative_to(batch).as_posix()
        if which=='shared.png':
            required_masters[i]=facts['master']
        if (target,tier)==('ipad-landscape','8k'):
            approved_masters[i]=facts['outputs'][which]
        method = facts['methods'][which]+'，'+method
        with Image.open(out,formats=['PNG']) as image:
            require(image.size==(w,h),'成品尺寸不符')
            image.verify()
        check(out,boxes)
        with Image.open(src) as im:
            scale = f'{im.width} × {im.height}，{w/im.width:.3f}×'
        preprocessing = f'，灰阶 {options}' if options else ''
        lines.append(f'| {target}/{tier} | {src.relative_to(group).as_posix()} | '
                     f'{out.relative_to(group).as_posix()} | {w} × {h} | {scale}{preprocessing}，{method} |')
    require(all(approved_masters.get(i)==sha for i,sha in required_masters.items()),
            '4K 共享候选必须对应本次选定的 8K 母版')
    fill_table(group,record,'目标设备与比例 |',lines)


def register_publications(group, record, jobs, folder, names, describe):
    require(isinstance(folder,str) and re.fullmatch('compose-set-[a-z0-9_]+',folder),'须提供候选批次目录名')
    facts=evidence(archive(group,f'.tmp/static/{folder}/review/overview.png','.tmp/static'))
    lines=[]
    for i,job in enumerate(jobs):
        name=names(i,job[0])
        candidate=archive(group,f'.tmp/static/{folder}/{name}','.tmp/static')
        out=archive(group,'publish/xhs/'+name,'publish/xhs')
        require(facts[name][0]==inputs_for(group,job) and facts[name][1]==digest(candidate)==digest(out),
                '样机输入或归档文件与候选不符')
        with Image.open(out,formats=['PNG']) as image:
            require(image.size==SIZE,'宣传图画布错误')
            image.verify()
        lines.append(describe(group,name,job))
    fill_table(group,record,'上传图片（相对本组，按上传顺序） |',lines)


LABELS = {'standard':'iPhone 系列','iphone-duo-outer':'iPhone Duo 外屏',
          'iphone-duo-inner':'iPhone Duo 内屏','ipad-landscape':'iPad 横屏',
          'macbook-landscape':'MacBook'}


def draft_copy(group, record, sizes, specs, data, count, destination=None):
    """One paid bundle. Creative fields are supplied only after visual acceptance."""
    require(isinstance(data,dict) and set(data)=={'name','title','poem','style'},'需 name/title/poem/style')
    for field,value in data.items():
        require(isinstance(value,str) and value.strip() and not re.search(r'[\[\]\x60\r]',value)
                and (field=='poem' or '\n' not in value),f'文案字段错误 {field}')
    number=read_set(group)
    name,title=data['name'],data['title']
    require('｜' not in name,'作品名不能含分隔符')
    require(title.startswith(name+'｜') and len(title)<=20 and len(title)>len(name)+1,'笔记标题格式或长度错误')
    if isinstance(record,dict):
        from production import product_sizes
        products = [(None,None,p.relative_to(group).as_posix(),f'{w} × {h}')
                    for p,(w,h) in product_sizes(group,record).items()]
    else:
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
        block=re.split(r'(?m)^#### ',section(template,label,3)[0],1)[0]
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
    dest=ws.no_links(ws.ROOT,destination or group/'publish/xhs/发布文案.md')
    with dest.open('x',encoding='utf8',newline='\n') as f:
        f.write(result)
    print(f'文案待自检 标题 {len(title)}/{len(product)} 字，成品 {len(products)} 张')
