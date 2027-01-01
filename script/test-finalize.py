"""Run only against synthetic sets under a system temporary directory."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
import finalize as f
import workspace as ws
import work_number as wn

RECORD = """## 当前进度
### static
阶段 06
### live
阶段 06
## 创作简报
- 编号：A1221
- 壁纸成品：1 张 PNG
- 壁纸成品：1 张 LIVP
## 素材来源
| sources/ref.png | 自拍 | 原图 |
## 壁纸成品
| 手机 | wallpapers/original.png | wallpapers/a.png | 16 × 16 | 通过 |
| 手机 | wallpapers/original.png | wallpapers/a.livp | 实况 | motion/motion.json |
## 实况制作与验收
| wallpapers/a.livp | iPhone | 通过 | 通过 | 通过 | 通过 | 通过 |
## 平台发布
### 小红书
交付类型：static
成品验收：已通过
宣传图验收：已通过
发布准备：待核验
| publish/xhs/01-a.png | wallpapers/a.png | 手机 | 正面 |
### 小红书
交付类型：live
成品验收：已通过
宣传图验收：已通过
发布准备：待核验
""" + ''.join(f'| publish/xhs/live/0{i}-a.livp | wallpapers/a.livp | 手机 | 展示 |\n' for i in range(1,4))


class Cleanup(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        patcher = patch.object(ws, 'ROOT', self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.g = self.root/'sets/2026-12-21_测试_A1221'
        self.record = self.g/'记录.md'
        self.static = self.g/'.tmp/static/round/1.png'
        self.live = self.g/'.tmp/live/clip.mp4'
        self.other = self.root/'sets/2026-12-21_其他_B1221/.tmp/static/original.png'
        self.ref = self.root/'inbox/source.png'
        for p in [self.static, self.live, self.ref, self.other, self.g/'sources/ref.png',
                  self.g/'wallpapers/original.png', self.g/'wallpapers/a.png', self.g/'publish/xhs/01-a.png']:
            p.parent.mkdir(parents=True, exist_ok=True)
            Image.new('RGB',(16,16)).save(p, 'PNG')
        self.record.write_text(RECORD, 'utf8')
        self.mock = patch.object(f, 'verify_number')
        self.verify = self.mock.start()
        self.addCleanup(self.mock.stop)

    def test_static_metadata(self):
        import static_hd
        (self.g/'publish/xhs/发布文案.md').write_text('测试文案', 'utf8')
        prompt = self.static.parent/'prompt.md'
        prompt.write_text('a complete prompt', 'utf8')
        saved = self.g/'生成提示词.md'
        saved.write_text('a complete prompt extended', 'utf8')
        with self.assertRaises(ValueError):
            f.finalize(self.g)
        saved.write_text('# 原图\n\na complete prompt\n', 'utf8')
        prompt.write_text('    a complete prompt', 'utf8')
        with self.assertRaisesRegex(ValueError, '未知文件'):
            f.finalize(self.g)
        self.assertTrue(prompt.exists() and self.static.exists())
        prompt.write_text('a complete prompt', 'utf8')
        with Image.new('RGB',(8,8)) as source, patch.object(static_hd,'model_for',side_effect=FileNotFoundError('missing')):
            static_hd.build(source,self.static,(16,16),'auto',None)
        report = next(self.static.parent.glob('*/run.json'))
        raw = report.read_bytes()
        malformed = dict(json.loads(raw), ratio=2)
        report.write_text(json.dumps(malformed, ensure_ascii=False, indent=2), 'utf8')
        with self.assertRaisesRegex(ValueError, '未知文件'):
            f.finalize(self.g)
        self.assertTrue(prompt.exists() and report.exists() and self.static.exists())
        report.write_text('{"unknown":true}', 'utf8')
        with self.assertRaises(ValueError):
            f.finalize(self.g)
        self.assertTrue(prompt.exists() and self.static.exists())
        report.write_bytes(raw)
        # Even a well-formed report needs its matching local baseline.
        original = self.static.read_bytes()
        self.static.unlink()
        with self.assertRaisesRegex(ValueError,'未知文件'):
            f.finalize(self.g)
        self.assertTrue(prompt.exists() and report.exists())
        self.static.write_bytes(original)
        def infer(source,size,scale,model,ai):
            ai.write_bytes(original)
        with Image.new('RGB',(8,8)) as source, patch.object(static_hd,'model_for',return_value=('a','b','test-2x','1')), patch.object(static_hd,'infer',infer):
            static_hd.build(source,self.static,(16,16),'required',[(0,0)])
        self.assertEqual(len(list(self.static.parent.glob('*/run.json'))),2)
        f.finalize(self.g)
        self.assertTrue(saved.exists() and self.live.exists())
        self.assertFalse(self.static.parent.exists())

    def test_real_number_and_copy(self):
        self.mock.stop()
        cover = Image.new('RGB', wn.SIZE, 'white')
        wn.draw(cover, 'A1221')
        pub = self.g/'publish/xhs'
        cover.save(pub/'01-a.png')
        (pub/'发布文案.md').write_text(''.join('```text\n'+x+'\n```\n' for x in
                                            ['标题','A1221','A1221｜示例｜4K壁纸','介绍']), 'utf8')
        f.finalize(self.g)
        f.finalize(self.g)
        self.assertFalse(self.static.exists())
        for file in (self.ref, self.other, self.live, self.record, pub/'01-a.png'):
            self.assertTrue(file.exists())

    def test_typed_groups_refuse_cross_workflow_and_clean_independently(self):
        static = self.root/'sets/static/2026-12-21_测试_S1221a'
        live = self.root/'sets/live/2026-12-21_测试_L1221a'
        static.parent.mkdir()
        self.g.rename(static)
        (static/'记录.md').write_text(RECORD.replace('A1221', 'S1221a'), 'utf8')
        (live/'.tmp/live').mkdir(parents=True)
        (live/'记录.md').write_text(RECORD.replace('A1221', 'L1221a'), 'utf8')
        static_temp = static/'.tmp/static/round/1.png'
        live_temp = live/'.tmp/live/clip.mp4'
        live_temp.write_bytes(b'clip')
        for group, is_live in [(static, True), (live, False)]:
            with self.assertRaisesRegex(ValueError, '流程不匹配'):
                f.finalize(group, is_live)
        with self.assertRaisesRegex(ValueError, '流程不匹配'):
            ws.output(None, [live/'wallpapers/a.png'], 'static', folder=True)
        self.assertTrue(static_temp.exists())
        self.assertTrue(live_temp.exists())
        self.verify.assert_not_called()
        self.assertEqual(wn.resolve([static_temp]), 'S1221a')
        self.assertEqual(wn.resolve([live_temp]), 'L1221a')
        self.mock.stop()
        cover = Image.new('RGB', wn.SIZE, 'white')
        wn.draw(cover, 'S1221a')
        pub = static/'publish/xhs'
        cover.save(pub/'01-a.png')
        (pub/'发布文案.md').write_text(''.join('```text\n'+value+'\n```\n' for value in
                                             ['标题', 'S1221a', 'S1221a｜示例｜4K壁纸', '介绍']), 'utf8')
        f.finalize(static)
        self.assertFalse(static_temp.exists())
        self.assertEqual(live_temp.read_bytes(), b'clip')

    def prepare_live(self):
        pub = self.g/'publish/xhs/live'
        pub.mkdir()
        for name in ['01-a.livp','02-a.livp','03-a.livp','发布文案.md']:
            (pub/name).write_bytes(b'x')
        (self.g/'wallpapers/a.livp').write_bytes(b'x')
        motion = self.g/'motion'
        motion.mkdir()
        config = motion/'motion.json'
        config.write_text(json.dumps({'master':'master.mov','still':'still.png'}))
        return config

    def test_live(self):
        self.prepare_live()
        with self.assertRaisesRegex(ValueError,'master.mov'):
            f.finalize(self.g, True)
        self.assertTrue(self.live.exists())
        with patch.object(f, 'check_replay') as replay:
            f.finalize(self.g, True)
            replay.assert_called_once()
        self.assertFalse(self.live.exists())
        self.assertTrue(self.static.exists())
        (self.g/'publish/xhs/发布文案.md').write_bytes(b'x')
        f.finalize(self.g)
        self.assertFalse((self.g/'.tmp').exists())

    def test_incomplete(self):
        for field in ('成品验收：已通过','宣传图验收：已通过','阶段 06','发布准备：待核验','16 × 16','1 张 PNG'):
            self.record.write_text(RECORD.replace(field, '待验收'), 'utf8')
            with self.subTest(field=field), self.assertRaises(ValueError):
                f.finalize(self.g)
        self.record.write_text(RECORD,'utf8')
        (self.g/'publish/xhs/发布文案.md').write_bytes(b'x')
        for name in ['sources/ref.png','wallpapers/original.png','wallpapers/a.png','publish/xhs/01-a.png','publish/xhs/发布文案.md']:
            p = self.g/name
            data = p.read_bytes()
            p.unlink()
            with self.subTest(name=name), self.assertRaises(ValueError):
                f.finalize(self.g)
            p.write_bytes(data)
        self.verify.side_effect = ValueError('编号')
        with self.assertRaisesRegex(ValueError, '编号'):
            f.finalize(self.g)
        self.assertTrue(self.static.exists())

    def test_paths(self):
        for p in [self.root, self.root/'inbox', self.g/'.tmp', self.g.parent, self.g/'wallpapers',
                  self.g/'..'/self.g.name]:
            with self.assertRaises(ValueError):
                f.finalize(p)
        for p in (self.ref, self.live, self.other, self.g/'wallpapers/a.png', self.g/'.tmp/static/../live/x.png'):
            with self.assertRaises(ValueError):
                ws.output(p, [self.static])
        self.assertEqual(ws.output(None, [self.g/'wallpapers/a.png'], folder=True), self.g/'.tmp/static')
        self.assertEqual(ws.output(Path('x.png'),[self.live],'live'), self.live.with_name('x.png'))
        self.assertTrue(self.ref.exists())

    def test_change_during_verification(self):
        (self.g/'publish/xhs/发布文案.md').write_bytes(b'x')
        self.verify.side_effect = lambda *a, **kw: self.static.with_name('new.png').write_bytes(b'x')
        with self.assertRaisesRegex(ValueError, '有变化'):
            f.finalize(self.g)
        self.assertTrue(self.static.exists())

    def test_other_platform(self):
        self.record.write_text(RECORD.replace('小红书','抖音').replace('publish/xhs','publish/douyin'),'utf8')
        (self.g/'publish/xhs').rename(self.g/'publish/douyin')
        f.finalize(self.g, platform='douyin')
        self.verify.assert_not_called()
        self.assertTrue(self.live.exists())
        self.assertFalse(self.static.exists())

    def test_unknown(self):
        self.static.with_suffix('.psd').write_bytes(b'x')
        with self.assertRaisesRegex(ValueError, '未知文件'):
            f.finalize(self.g)
        self.assertTrue(self.static.exists())

    @unittest.skipUnless(os.name == 'nt', 'Windows junction')
    def test_junction(self):
        link = self.static.parent/'link'
        subprocess.run(['pwsh','-NoProfile','-Command',
                        'New-Item -ItemType Junction -Path $env:LINK -Target $env:TARGET | Out-Null'],
                       env=dict(os.environ, LINK=str(link), TARGET=str(self.ref.parent)), check=True)
        self.assertTrue(link.is_junction())
        with self.assertRaisesRegex(ValueError, '重解析点'):
            f.finalize(self.g)
        self.assertTrue(self.ref.exists())

    @unittest.skipUnless(os.name == 'nt', 'Windows exclusive handle')
    def test_busy(self):
        (self.g/'publish/xhs/发布文案.md').write_bytes(b'x')
        with self.static.open('rb'), self.assertRaises(PermissionError):
            f.finalize(self.g)
        self.assertTrue(self.static.exists())

    @unittest.skipUnless((wn.SCRIPT.parent/'.runtime/livp/timeline.bin').is_file(), 'needs cached live runtime')
    def test_real_replay(self):
        config = self.prepare_live()
        sys.path.insert(0, str(wn.SCRIPT/'livp'))
        from timeline import FF
        frames = b''.join(bytes([i*12])*(214*463) for i in range(12))
        subprocess.run(FF+['-f','rawvideo','-pix_fmt','gray','-s','214x463','-r','60',
                           '-i','-','-c:v','png',str(config.parent/'master.mov')],input=frames,check=True)
        Image.new('RGB',(2140,4630),(132,)*3).save(config.parent/'still.png')
        target = self.g/'wallpapers/a.livp'
        target.unlink()
        subprocess.run([sys.executable, '-B', str(wn.SCRIPT/'motion/live.py'), 'lock',
                        str(config), str(target)], check=True, stdout=subprocess.DEVNULL)
        f.finalize(self.g, True)
        self.assertFalse(self.live.exists())


if __name__ == '__main__':
    with contextlib.redirect_stdout(io.StringIO()):
        unittest.main(verbosity=2)
