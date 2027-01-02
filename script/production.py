"""Transient state for one explicitly selected work group."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import tempfile
import sys
sys.path.insert(0, str(Path(__file__).parent/"livp"))
from PIL import Image
import workspace as ws
from release_archive import archive, require
from work_number import read_set

CATALOG = json.loads(Path(__file__).with_name('wallpaper-sizes.json').read_text('utf8'))


def state_path(group):
    return ws.no_links(group, group/'.tmp'/group.parent.name/'state.json')


def modern(group):
    return (group/'生成提示词.md').is_file() and not (group/'记录.md').exists()


def sizes(state):
    result = []
    for t in state['targets']:
        tiers = ('4k', '8k') if t['delivery'] == 'dual' else [t['delivery']]
        result.extend(tuple(CATALOG[t['target']][k]) for k in tiers)
    require(len(result) == len(set(result)), '重复规格')
    return result


def load(group):
    path = state_path(group)
    require(path.is_file(), '无活动任务，已交付作品请先按实际目标恢复')
    data = json.loads(path.read_text('utf-8-sig'))
    validate(group,data)
    return data


def validate(group,data):
    require(type(data['count']) is int and data['count'] > 0 and
            re.fullmatch('[a-z][a-z0-9_-]*', data['platform']), '任务参数错误')
    require(bool(sizes(data)) == (group.parent.name == 'static'), '交付类型与规格不符')


def save(group, data):
    validate(group,data)
    write_json(state_path(group),data)


def write_json(path,data):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    if path.exists() and path.read_text('utf-8-sig').strip() == text:
        return
    with tempfile.NamedTemporaryFile('w', dir=path.parent, encoding='utf8', delete=False) as f:
        tmp = Path(f.name)
        f.write(text)
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def product_sizes(group, state):
    result = {}
    for name in state.get('products', []):
        p = archive(group, 'wallpapers/'+name, 'wallpapers')
        require(p not in result and p.suffix == '.png', '重复或无效成品')
        with Image.open(p, formats=['PNG']) as im:
            result[p] = im.size
            im.verify()
    require(Counter(result.values()) == Counter(sizes(state)*state['count']), '成品数量或尺寸与目标不符')
    return result


def select_products(group, state, choices):
    """Promote only exact outputs from the selected export batch."""
    from static_records import digest, evidence
    require(state['stage']=='03' and len(state['pending'])==1,'请先完成 export-set')
    batch = ws.no_links(group,group/state['pending'][0])
    require(batch.parent==state_path(group).parent and batch.name.startswith('export-set-'),
            '当前批次无效')
    specs = {tuple(dim):(key,tier) for key,tiers in CATALOG.items() for tier,dim in tiers.items()}
    selected, masters, shared = {}, {}, {}
    for i,work in enumerate(choices,1):
        require(isinstance(work,dict) and len(work)==len(sizes(state)),'按目标逐项选片')
        for dim in sizes(state):
            target,tier = specs[dim]
            name, variant = work[target+'/'+tier]
            root = batch/f'{i:02}-{target}-{tier}'
            facts = evidence(ws.no_links(group,root/'review/sheet.png'))
            original = archive(group,facts['input'][0],'wallpapers')
            require(digest(original)==facts['input'][1],'原图已变化')
            sources = [k for k in facts['outputs'] if
                       ('shared' if k=='shared.png' else 'ai' if '/' in k else 'base')==variant]
            require(len(sources)==1,'未找到已通过技术检查的候选')
            rel = sources[0]
            src = archive(group,(root/rel).relative_to(group).as_posix(),'.tmp/static')
            sha = digest(src)
            require(sha==facts['outputs'][rel],'候选已变化')
            require(isinstance(name,str) and name.endswith('.png') and not Path(name).anchor
                    and '..' not in Path(name).parts and ':' not in name,'非法成品名')
            out = ws.no_links(group,group/'wallpapers'/name)
            require(out!=original and out not in selected and (not out.exists() or digest(out)==sha),
                    '成品重复或目标已有不同文件')
            selected[out] = src
            if variant=='shared':
                shared[i]=facts['master']
            if (target,tier)==('ipad-landscape','8k'):
                masters[i]=sha
    require(len(choices)==state['count'] and all(masters.get(i)==sha for i,sha in shared.items()),
            '作品数或共享母版不符')
    for out,src in selected.items():
        if not out.exists():
            out.parent.mkdir(parents=True,exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=out.parent,delete=False) as f:
                tmp=Path(f.name)
            try:
                import shutil
                shutil.copyfile(src,tmp)
                tmp.rename(out)
            finally:
                tmp.unlink(missing_ok=True)
    return [p.relative_to(group/'wallpapers').as_posix() for p in selected]


def validate_live(group, state):
    products = {}
    for item in state.get('tested', []):
        p = archive(group, 'wallpapers/'+item['file'], 'wallpapers')
        cfg = archive(group, 'motion/'+item['config'], 'motion')
        require(p.suffix == '.livp' and cfg.suffix == '.json' and p not in products and
                cfg not in products.values(), '实况成品或配置重复、类型不符')
        require(all(item.get(k) is True for k in ('album','editor','wake','still')) and
                all(str(item.get(k,'')).strip() for k in ('device','os','power')), '缺少真机验收')
        products[p] = cfg
    require(len(products) == state['count'], '实况真机验收数量不符')
    return products


def expected(state):
    if not state['targets']:
        return 3*state['count']
    keys = {item['target'].split('-')[0] for item in state['targets']}
    return (state['count']*(2*('standard' in keys)+('iphone' in keys))+
            ('ipad' in keys)+('macbook' in keys)+({'standard','ipad','macbook'} <= keys))


def install(group, files):
    """Move completed renders to stable paths without copying or replacing accepted work."""
    state = load(group)
    root = group/'publish'/state['platform']
    if group.parent.name == 'live':
        root /= 'live'
    proposals = []
    for name, src in files.items():
        require(Path(name).name == name and ':' not in name, '非法输出名')
        src = archive(group, src.relative_to(group).as_posix(), '.tmp/'+group.parent.name)
        dest = ws.no_links(group, root/name)
        require(not dest.exists(), f'文件已存在，保留原件 {dest}')
        proposals.append((src, dest))
    for src, dest in proposals:
        dest.parent.mkdir(parents=True, exist_ok=True)
        src.rename(dest)
    state.update(stage='04', status='awaiting_confirmation',
                 pending=[p.relative_to(group).as_posix() for p in sorted(root.glob('*.*'))
                          if p.suffix in ('.livp', '.png')])
    save(group, state)


def check_copy_specs(text, state, group):
    blocks = re.findall(r'(?ms)^\x60{3}(?:text)?[ \t]*\n(.*?)^\x60{3}[ \t]*$', text)
    require(blocks and len(blocks)%4 == 0, '文案缺少复制区')
    for i, block in enumerate(blocks):
        if i%2 == 0:
            require(0 < len(block.strip()) <= 20 and '\n' not in block.strip(), '标题超长或为空')
            continue
        pixels = Counter(tuple(map(int, pair)) for pair in re.findall(r'(\d+)\s*×\s*(\d+)', block))
        if state['targets']:
            require(pixels == Counter(sizes(state)), '文案像素与成品不符')
            for key in state['targets']:
                for tier, (w,h) in CATALOG[key['target']].items():
                    if key['delivery'] in ('dual', tier):
                        require(any(re.search(rf'{w}\s*×\s*{h}', line) and tier in line.lower()
                                    for line in block.splitlines()), '文案档位错误')
        else:
            from lock_settings import LOCK_SIZES, DEFAULT_KEY, STILL_SIZE
            for cfg in validate_live(group, state).values():
                key = json.loads(cfg.read_text('utf-8-sig')).get('lockSize', DEFAULT_KEY)
                require(tuple(STILL_SIZE) in pixels and tuple(LOCK_SIZES[key]) in pixels,
                        '实况静帧或动态画面规格不符')


def check(group, platform, verify, replay=None):
    state = load(group)
    kind = group.parent.name
    require(platform == state['platform'] and state['stage']=='04'
            and state['status']=='awaiting_confirmation', '尚未提交本平台交付物')
    archive(group, '生成提示词.md', '.')
    for name in state['accepted']:
        archive(group, name, name.split('/')[0])
    if kind == 'live':
        for target, cfg in validate_live(group, state).items():
            replay(cfg, target)
    else:
        product_sizes(group, state)
    root = ws.no_links(group, group/'publish'/platform/('live' if kind=='live' else ''))
    suffix = '*.livp' if kind == 'live' else '*.png'
    files = sorted(ws.no_links(group,p) for p in root.glob(suffix))
    require(len(files) == expected(state) and all(p.name.startswith(f'{i:02}-')
            for i,p in enumerate(files,1)), '宣传图数量或编号不符')
    if platform == 'xhs':
        copy = archive(group, (root/'发布文案.md').relative_to(group).as_posix(), 'publish')
        check_copy_specs(copy.read_text('utf-8-sig'), state, group)
        verify(group, quiet=True)
    return read_set(group)


def live_copy(group,state,fields):
    """Build the standard paid live bundle directly from the actual lock recipes."""
    from lock_settings import LOCK_SIZES, DEFAULT_KEY, STILL_SIZE
    from release_number import check_copy
    configs = validate_live(group,state)
    require(set(fields)=={'name','title','style','poem'} and
            all(isinstance(v,str) and v.strip() and not re.search(r'[\[\]\x60\r]',v)
                and (k=='poem' or '\n' not in v) for k,v in fields.items()), '需 name/title/style/poem')
    number = read_set(group)
    name = fields['name']
    require('｜' not in name and fields['title'].startswith(name+'｜'), '文案标题格式错误')
    title = next((x for tag in ('iPhone实况壁纸','实况壁纸','实况')
                  if len(x:=f'{number}｜{name}｜{tag}')<=20),None)
    require(title,'商品标题过长')
    template = (Path(__file__).parents[1]/'workflows/live/publish.md').read_text('utf-8-sig')
    dimensions = []
    for cfg in configs.values():
        key = json.loads(cfg.read_text('utf-8-sig')).get('lockSize',DEFAULT_KEY)
        wh = LOCK_SIZES[key]
        if wh not in dimensions:
            dimensions.append(wh)
    require(len(dimensions)==1,'混合规格请按模板逐件列明')
    def render(label):
        body = template.split('### '+label+'\n',1)[1]
        text = re.search(r'(?ms)^\x60{3}text\n(.*?)^\x60{3}',body)[1].strip()
        for k,v in [('作品名',name),('编号',number),('份数',str(state['count'])),
                    ('风格',fields['style']),('为这件壁纸原创的几句诗或短散文',fields['poem'])]:
            text = text.replace('['+k+']',v)
        for w,h in (STILL_SIZE,dimensions[0]):
            text = text.replace('[宽] × [高]',f'{w} × {h}',1)
        return text
    fence = chr(96)*3
    parts = ['## 发布笔记']
    for label,value in [('笔记标题',fields['title']),('笔记正文',render('笔记正文')),
                        ('商品标题',title),('商品介绍',render('商品介绍'))]:
        if label=='商品标题':
            parts.append('## 个人售卖')
        parts.extend(['### '+label, fence+'text\n'+value+'\n'+fence])
    text = '\n\n'.join(parts)+'\n'
    check_copy(text,number)
    check_copy_specs(text,state,group)
    dest = ws.no_links(group,group/'publish/xhs/live/发布文案.md')
    with dest.open('x', encoding='utf8',newline='\n') as f:
        f.write(text)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('kind', choices=('static','live'))
    parser.add_argument('group', type=Path)
    parser.add_argument('--stage', choices=('02A','02B','02C','03','04'))
    parser.add_argument('--pending', nargs='+')
    parser.add_argument('--accept', nargs='+')
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument('--select',type=json.loads)
    inputs.add_argument('--products', type=json.loads)
    parser.add_argument('--tested', type=json.loads)
    parser.add_argument('--copy-fields', type=json.loads)
    parser.add_argument('--resume', type=json.loads)
    parser.add_argument('--retry', action='store_true')
    a = parser.parse_args()
    group = ws.absolute(a.group)
    require(ws.group_for(group)==group and modern(group), '请指定新流程作品组，旧组沿用旧记录')
    ws.require_kind(group,a.kind)
    if a.resume:
        require(not state_path(group).exists(), '已有未完成任务')
        data = dict(stage='02A', status='working', retries=0, pending=[], accepted=[],
                    targets=a.resume.get('targets',[]), count=a.resume['count'],platform=a.resume.get('platform','xhs'))
    else:
        data = load(group)
    if a.stage and a.stage != data['stage']:
        data.update(stage=a.stage, status='working', pending=[], retries=0)
    if a.retry:
        data['retries'] += 1
    if a.accept:
        for name in a.accept:
            require(name.split('/')[0] in ('sources','wallpapers','motion'), '验收文件须已归档')
            archive(group, name, name.split('/')[0])
        data.update(accepted=list(dict.fromkeys(data['accepted']+a.accept)),pending=[],status='working')
    if a.pending:
        for name in a.pending:
            archive(group,name,'publish' if name.startswith('publish/') else '.tmp/'+a.kind)
        data.update(pending=a.pending,status='awaiting_confirmation')
    if a.select is not None:
        require(a.kind=='static','仅静态批次支持选片')
        a.products = select_products(group,data,a.select)
    if a.products is not None:
        require(a.kind=='static', '实况需 --tested')
        data.update(products=a.products,stage='04',status='working',pending=[])
        product_sizes(group,data)
    if a.tested is not None:
        require(a.kind=='live', '静态需 --products')
        data.update(tested=a.tested,stage='04',status='working',pending=[])
        products = validate_live(group,data)
        for cfg, item in zip(products.values(), data["tested"]):
            from lock_settings import read_object
            recipe = read_object(cfg)
            recipe["deviceTest"] = {k:v for k,v in item.items() if k!='config'}
            write_json(cfg,recipe)
    if a.copy_fields:
        require(a.kind=='live','静态文案由 compose-set 生成')
        live_copy(group,data,a.copy_fields)
    save(group,data)
    print(json.dumps(data,ensure_ascii=False))


if __name__=='__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, IndexError) as exc:
        raise SystemExit(str(exc))
