"""Synthetic fixtures only. No project sets or personal materials."""
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image, ImageDraw
import production as prod
import workspace as ws
from static.finalize import finalize

batch = runpy.run_path(str(Path(__file__).with_name('static-batch.py')))['run']


class Delivery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = patch.object(ws,'ROOT',Path(temp.name))
        self.addCleanup(root.stop)
        root.start()

    def group(self,kind='static',count=1):
        g = ws.ROOT/'sets'/kind/('2027-01-02_测试_'+kind[0].upper()+'0102a')
        (g/'wallpapers').mkdir(parents=True)
        (g/'生成提示词.md').write_text('测试',encoding='utf8')
        state = dict(stage='02A',count=count,platform='xhs',accepted=[],pending=[],retries=0,
                     targets=[] if kind=='live' else [dict(target='ipad-landscape',delivery='4k')])
        prod.save(g,state)
        return g

    def test_live(self):
        g = self.group('live')
        (g/'motion').mkdir()
        (g/'motion/motion.json').write_text('{}')
        (g/'wallpapers/demo.livp').write_bytes(b'fixture')
        item = dict(file='demo.livp',config='motion.json',album=True,editor=True,
                    wake=True,still=False,device='test',os='test',power='off')
        state = prod.load(g)
        state['tested'] = [item]
        with self.assertRaises(ValueError):
            prod.validate_live(g,state)
        item['still'] = True
        self.assertEqual(len(prod.validate_live(g,state)),1)
        self.assertEqual(prod.expected(state),3)
        (g/'publish/xhs/live').mkdir(parents=True)
        prod.live_copy(g,state,dict(name='测试',title='测试｜潮·实况壁纸',style='极简',poem='潮来。'))
        self.assertIn('2140 × 4630',(g/'publish/xhs/live/发布文案.md').read_text('utf8'))

    def test_multi(self):
        g = self.group(count=2)
        state = prod.load(g)
        state['targets'] = [dict(target=k,delivery=v) for k,v in zip(
            ['standard','iphone-duo-outer','ipad-landscape','macbook-landscape'],['8k','4k','dual','4k'])]
        self.assertEqual(prod.expected(state),9)
        self.assertEqual(len(prod.sizes(state)),5)
        prod.save(g,state)
        self.assertEqual(prod.load(g),state)
        with self.assertRaises(ValueError):
            prod.product_sizes(g,state)

    def test_full(self):
        g = self.group()
        path = g/'wallpapers/orig.png'
        image = Image.new('RGB',(1024,768))
        ImageDraw.Draw(image).ellipse((450,350,570,470),fill='white')
        image.save(path)
        plan = [{'ipad-landscape/4k':['orig.png',[[2048,1600]],[[0,0,100,100]]]}]
        export = batch('export-set',g,plan,hd='off')
        self.assertEqual(prod.load(g)['stage'],'03')
        dest = g/'wallpapers/pad.png'
        choices = [{'ipad-landscape/4k':['pad.png','base']}]
        self.assertEqual(prod.select_products(g,prod.load(g),choices),['pad.png'])
        data=prod.load(g)
        data.update(products=['pad.png'],accepted=['wallpapers/orig.png'])
        prod.save(g,data)
        fields = dict(name='测试',title='测试｜月·4K壁纸',style='极简',poem='月亮落下。')
        batch('compose-set',g,[[dest.name]],copy_fields=fields)
        page = g/'publish/xhs/01-封面.png'
        self.assertTrue(page.exists())
        with self.assertRaises(ValueError):
            batch('compose-set',g,[[dest.name]],copy_fields=fields)
        tmp = g/'.tmp/static/keep.txt'
        tmp.write_text('unknown')
        with self.assertRaises(ValueError):
            finalize(g)
        self.assertTrue(prod.state_path(g).is_file())
        tmp.unlink()
        finalize(g)
        self.assertFalse((g/'.tmp').exists())
        self.assertTrue(page.is_file() and dest.is_file() and not (g/'记录.md').exists())


if __name__=='__main__':
    unittest.main()
