"""Small offline checks. Use test-static-batch.py --real-hd for hardware tests."""
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image, ImageChops
import static_hd as hd

render = runpy.run_path(str(Path(__file__).with_name('render-static.py')))


class StaticHD(unittest.TestCase):
    def test_route(self):
        with Image.new('RGB',(100,100)) as src:
            for n,scale in [(99,0),(100,0),(149,0),(150,2),(200,2),(201,4),(400,4),(401,0)]:
                self.assertEqual(hd.route(src,(n,n),'auto')[0],scale)
            self.assertEqual(hd.route(src,(400,401),'auto')[1],'return-to-source')
            self.assertEqual(hd.route(src,(101,101),'required')[0],2)
            self.assertEqual(hd.route(src,(200,200),'off')[0],0)
            src.putpixel((55,3),(0,0,1))
            self.assertEqual(hd.route(src,(200,200),'auto')[1],'manual-color')
        with Image.new('RGBA',(100,100)) as src:
            self.assertEqual(hd.route(src,(200,200),'auto')[1],'manual-format')

    def test_fallback(self):
        with tempfile.TemporaryDirectory() as tmp, Image.new('RGB',(16,16)) as src:
            base = Path(tmp)/'test.png'
            src.resize((32,32)).save(base)
            before = base.read_bytes()
            with patch.object(hd,'model_for',side_effect=FileNotFoundError('missing')):
                hd.build(src,base,(32,32),'auto',None)
                with self.assertRaises(FileNotFoundError):
                    hd.build(src,base,(32,32),'required',None)
            self.assertEqual(before,base.read_bytes())
            reports = list(Path(tmp).glob('*/run.json'))
            self.assertEqual(len(reports),2)
            for report in reports:
                self.assertEqual(json.loads(report.read_text('utf-8'))['status'],'unavailable')

    def test_odd_edges_and_comparison(self):
        def engine(cmd,**kw):
            with Image.open(cmd[2]) as inp:
                self.assertEqual(inp.size,(34,36))
                inp.resize((68,72),Image.Resampling.NEAREST).save(cmd[4])
            return type('Result',(),dict(returncode=0))
        with tempfile.TemporaryDirectory() as tmp, Image.new('RGB',(33,35)) as src:
            src.putpixel((32,34),(255,255,255))
            base = Path(tmp)/'base.png'
            ai = Path(tmp)/'ai.png'
            src.resize((66,70)).save(base)
            with patch.object(hd.subprocess,'run',side_effect=engine):
                hd.infer(src,(66,70),2,(Path('bin'),'models','name','test'),ai)
            hd.compare(base,ai,[(65,69)])
            with Image.open(ai) as result, Image.open(Path(tmp)/'compare-1.png') as pair:
                self.assertEqual(result.getpixel((65,69)),(255,255,255))
                self.assertEqual(pair.size,(132,66))
                self.assertEqual(pair.getpixel((131,65)),(255,255,255))

    def test_contour(self):
        with render['contour']((640,480),.43,.08,-28) as result:
            self.assertEqual(result.getpixel((0,0)),(0,0,0))
            self.assertGreater(result.getextrema()[0][1],200)
            r,g,b = result.split()
            for channel in (g,b):
                self.assertIsNone(ImageChops.difference(r,channel).getbbox())


if __name__ == '__main__':
    unittest.main()
