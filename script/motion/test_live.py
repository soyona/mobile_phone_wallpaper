"""Promotional Live Photo regression tests using only generated fixtures."""
import io
import json
from contextlib import redirect_stdout
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import live
from preflight import check_endpoint, estimate, inspect_motion, regions, window
from timeline import action_filter, action_indices


class PlaybackTests(unittest.TestCase):
    def test_motion_styles(self):
        from lock_settings import output_size, validate, SETTINGS, PROFILES
        for name,n in [('calm',86),('natural',86),('power',50),('fast',36),('burst',24)]:
            start = window(name).start
            self.assertEqual(output_size(name),(180,1800))
            picked = action_indices(240,None,start,name)
            self.assertEqual((len(picked),picked[-1]),(n,239))
            self.assertEqual(picked,sorted(set(picked)))
            self.assertEqual(picked[0],103 if name=='calm' else 0)
            self.assertEqual(action_indices(n,None,start,name),list(range(n)))
            explicit = list(range(10,10+n))
            self.assertEqual(action_indices(240,{'frames':explicit},start,name),explicit)
            chosen = action_indices(240,{'start':0.5,'end':3},start,name)
            self.assertEqual((chosen[0],chosen[-1]),(30,180))
            with self.assertRaises(ValueError):
                action_indices(n-1,None,start,name)
        burst = action_indices(240,None,window('burst').start,'burst')
        self.assertGreater(burst[20]-burst[14],burst[6]-burst[0])
        for bad in ({'curve':[[0,0],[.4,.8],[.5,.6],[1,1]]},{'timelineFrom':'burst'},
                    {'sourceStart':1}):
            profiles = dict(PROFILES,burst={**PROFILES['burst'],**bad})
            with self.assertRaises(ValueError):
                validate(SETTINGS,profiles)

    def test_rise86_timeline(self):
        from lock_settings import boundaries, output_size
        self.assertEqual(output_size('flow50'), (159, 1586))
        self.assertEqual(output_size('rise86'), (180, 1800))
        edges = boundaries(*output_size('rise86'))
        self.assertEqual(edges[:86], boundaries()[:86])
        self.assertEqual((len(edges), edges[85], edges[-1]), (181, 852, 1800))
        report = live.describe('rise86')
        self.assertEqual(report['count'], 86)
        self.assertEqual(report['timing']['tailFrames'], 94)
        self.assertIsNone(report['timing']['wakeSeconds'])

    def test_profiles_and_estimates(self):
        self.assertEqual(list(window('compat9')), list(range(77,86)))
        span = window('wake14')
        self.assertEqual(list(span), list(range(72,86)))
        self.assertAlmostEqual(estimate({'size':162,'distance':170},span)['meanStep'],170/13)
        data = estimate({'size':100,'positions':[[x,0] for x in [0,40]+[5]*12]},span)
        self.assertEqual((data['maxStep'],data['distance'],data['reversals']), (40,75,[73]))
        self.assertEqual(data['lastSteps'],[0,0,0])
        with self.assertRaises(ValueError):
            window('unknown')
        for plan in ({'size':0,'distance':2}, {'size':10,'positions':[[0,0]]},
                     {'size':10,'distance':-1}, {'size':10,'distance':float('nan')}):
            with self.assertRaises(ValueError):
                estimate(plan,span)

    def test_endpoint_and_fixed_area(self):
        still = Image.new('RGB',(100,100))
        shift = still.copy()
        shift.paste('white',(5,5,10,10))
        # This small change passes the global check, but violates the protected region.
        check_endpoint(shift,still,{})
        stats = inspect_motion([still,shift,still],still,{'subject':[5,5,10,10]})
        self.assertEqual(stats['brightnessSteps'], [255,-255])
        self.assertEqual(stats['changes'], [255,255])
        with self.assertRaisesRegex(ValueError,'Endpoint mismatch'):
            check_endpoint(shift,still,{'subject':[5,5,10,10]})
        with self.assertRaisesRegex(ValueError,'Fixed region'):
            inspect_motion([still,shift,still],still,{'fixed':[5,5,10,10]})
        for box in ([0,0,857,12],[0,0,0,1],[-1,0,2,2]):
            with self.assertRaises(ValueError):
                regions({'fixed':box})

    def test_14_frame_timeline(self):
        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder)/'ramp.mov'
            data = b''.join(bytes([i])*256 for i in range(120))
            subprocess.run(live.FF+['-f','rawvideo','-pix_fmt','gray','-s','16x16','-r','60',
                                   '-i','-','-c:v','png',str(src)],input=data,check=True)
            for action, indices in [(None,[round(i*119/13) for i in range(14)]),
                                    ({'frames':list(range(1,29,2))},list(range(1,29,2))),
                                    ({'start':.5,'end':1.15},list(range(30,70,3)))]:
                filt = action_filter(src,action,72)
                raw = subprocess.check_output(live.FF+['-i',str(src),'-vf',filt,'-r','60',
                                                        '-pix_fmt','gray','-f','rawvideo','-'])
                self.assertEqual(list(raw[::256]),[indices[0]]*72+indices+[indices[-1]]*73)
        for action in ({'frames':list(range(9))},{'end':0.2},{'frames':[0]*14}):
            with self.assertRaises(ValueError):
                action_indices(120,action,72)
        with self.assertRaises(ValueError):
            action_indices(13,None,72)

    def test_keys_and_independent_display_range(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            master = root/'master.mov'
            data = b''.join(bytes([i*10])*(214*463) for i in range(20))
            subprocess.run(live.FF+['-f','rawvideo','-pix_fmt','gray','-s','214x463','-r','60',
                                   '-i','-','-c:v','png',str(master)],input=data,check=True)
            still = root/'still.png'
            Image.new('RGB',(2140,4630),(190,)*3).save(still)
            cfg = root/'motion.json'
            for name, shape in [(None,(642,1389)),('wake14',(1498,926))]:
                settings = dict(master=master.name,still=still.name,display={'range':[2,11]})
                if name:
                    settings['playback']=name
                cfg.write_text(json.dumps(settings),encoding='utf-8')
                out = root/f'{name}.png'
                with patch.object(sys,'argv',['live.py','keys',str(cfg),str(out)]):
                    live.main()
                with Image.open(out) as sheet:
                    self.assertEqual(sheet.size,shape)
                    self.assertLess(sheet.convert('L').getpixel((20,20)),3)
                    self.assertAlmostEqual(sheet.convert('L').getpixel((shape[0]-20,shape[1]-20)),190,delta=2)
            result=live.preflight(master,still,None,None,window('wake14'),{})
            self.assertEqual(result['sourceFrames'][-1],19)
            self.assertEqual(live.display_indices(20,settings['display'])[-1],11)


    def test_long_keys_and_compact_preflight(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            master = root/'master.mov'
            data = b''.join(bytes([2*i])*(214*463) for i in range(86))
            subprocess.run(live.FF+['-f','rawvideo','-pix_fmt','gray','-s','214x463','-r','60',
                                   '-i','-','-c:v','png',str(master)],input=data,check=True)
            Image.new('RGB',live.STILL_SIZE,(170,)*3).save(root/'still.png')
            cfg = root/'motion.json'
            cfg.write_text(json.dumps(dict(master=master.name,still='still.png',playback='rise86')))
            def run(*args):
                buf = io.StringIO()
                with patch.object(sys,'argv',['live.py',args[0],str(cfg),*args[1:],'--summary']), redirect_stdout(buf):
                    live.main()
                return json.loads(buf.getvalue())['result']
            for length in (50,86):
                w,h = live.key_layout(length)
                self.assertGreaterEqual(w*h,length)
                self.assertLess(w*214/(h*463),2)
            for limit in (86, 25):
                sheets = run('keys',str(root/f'sheet{limit}.png'),'--page-size',str(limit))
                seen = []
                for sheet in sheets:
                    start, last = sheet['lock']
                    with Image.open(sheet['path']) as im:
                        for n in range(start,last+1):
                            y,x = divmod(n-start,sheet['columns'])
                            self.assertAlmostEqual(im.getpixel((214*x+10,463*y+10))[0],2*n,delta=2)
                            seen.append(n)
                self.assertEqual(seen,list(range(86)))
            report = run('preflight')
            self.assertEqual(report['sourceRange'],[0,85])
            self.assertNotIn('sourceFrames',report)
            self.assertEqual(len(report['brightnessSteps']['last']),3)
            self.assertEqual(report['changes']['lockPair'], report['changes']['sourcePair'])
            preset = root/'preset.mov'
            subprocess.run(live.FF+['-i',str(master),'-vf','tpad=stop_mode=clone:stop=73',
                                   '-c:v','png',str(preset)],check=True)
            cfg.write_text(json.dumps(dict(master=master.name,still='still.png',playback='flow50',
                                           prearranged=preset.name)))
            sheet = run('keys',str(root/'preset.png'))[0]
            self.assertEqual(sheet['lock'],[36,85])
            with Image.open(sheet['path']) as im:
                for i in range(50):
                    y,x = divmod(i,sheet['columns'])
                    self.assertAlmostEqual(im.getpixel((214*x+10,463*y+10))[0],2*(36+i),delta=2)
            self.assertEqual(run('preflight')['mode'],'prearranged')
            Image.new('RGB',live.STILL_SIZE,'black').save(root/'still.png')
            with self.assertRaises(SystemExit), patch.object(sys,'stderr',io.StringIO()) as err:
                run('preflight')
            self.assertIn('Endpoint mismatch',err.getvalue())


class PromotionTests(unittest.TestCase):
    def test_display_grid(self):
        for count in (9, 90, 360, 600):
            with self.subTest(count=count):
                indices = live.display_indices(count, {})
                self.assertEqual(len(indices), 150)
                self.assertEqual((indices[0], indices[-1]), (0, count - 1))
                self.assertEqual(sorted(indices), indices)
        self.assertEqual(live.display_indices(160, {'range': [3, 152]}), list(range(3, 153)))

    def test_invalid_ranges(self):
        for count in (8, 601):
            with self.assertRaises(ValueError):
                live.display_indices(count, {})
        for interval in ([], [2], [2, 2], [5, 3], [0, 9], [-1, 3], [True, 3], '03', None):
            with self.subTest(interval=interval), self.assertRaises(ValueError):
                live.display_indices(9, {'range': interval})

    def run_task(self, task, src, dst):
        with patch.object(sys, 'argv', ['live.py', task, str(src), str(dst)]):
            live.main()

    def test_batch_failure_and_input_change(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cfg = root/'motion.json'
            settings = dict(master='master.mov', still='still.png')
            for name in settings.values():
                (root/name).write_bytes(b'input')
            for mode in ('second', 'config', 'master'):
                cfg.write_text(json.dumps(settings))
                out = root/mode
                def export(task, master, still, style, number, dest):
                    if task == 'borderless':
                        raise ValueError('test failure')
                    dest.write_bytes(b'candidate')
                    if mode == 'config':
                        cfg.write_text('{}')
                    elif mode == 'master':
                        master.write_bytes(b'changed')
                with patch.object(live,'export_promo',export), patch.object(live,'preview'):
                    expected = 'borderless/encode' if mode=='second' else 'Batch input changed'
                    with self.assertRaisesRegex(ValueError,expected):
                        live.promo_batch(cfg,settings,out,None)
                    self.assertEqual((out/'front.livp').read_bytes(),b'candidate')
                    self.assertFalse((out/'fullscreen.livp').exists())

    def test_batch_real_media(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cfg, out = root/'motion.json', root/'batch'
            frames = b''.join(bytes([16*i])*(214*463) for i in range(9))
            subprocess.run(live.FF+['-f','rawvideo','-pix_fmt','gray','-s','214x463','-r','60',
                                   '-i','-','-c:v','png',str(root/'master.mov')],input=frames,check=True)
            Image.new('RGB',live.STILL_SIZE,(128,)*3).save(root/'still.png')
            cfg.write_text(json.dumps(dict(master='master.mov',still='still.png')))
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.run_task('promo-batch',cfg,out)
            report = json.loads(buf.getvalue())['result']
            self.assertEqual(report['completed'],list(live.PROMO_VIEWS))
            self.assertEqual(report['views']['front']['watermark'],'clock signature')
            self.assertIn('opacity',report['views']['borderless']['watermark'])
            self.assertEqual(report['views']['fullscreen']['size'],[1284,2778])
            for task in live.PROMO_VIEWS:
                self.assertTrue((out/(task+'.livp')).is_file())
                self.assertTrue((out/task/'review.png').is_file())
                self.assertEqual(live.grid_count(out/task/'preview.mp4'),180)
            self.assertFalse(list(out.glob('*.json')))
            with self.assertRaises(FileExistsError):
                live.promo_batch(cfg,live.read_object(cfg),out,None)

    def test_fullscreen_short_master(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cfg = root / 'motion.json'
            out = root / '03-fullscreen.livp'
            # The display range excludes both ends. Each frame has a distinct gray value.
            frames = b''.join(bytes([16 * i]) * (428 * 926) for i in range(12))
            subprocess.run(live.FF + [
                '-f', 'rawvideo', '-pix_fmt', 'gray', '-s', '428x926', '-r', '60',
                '-i', '-', '-c:v', 'png', str(root / 'source.mov')
            ], input=frames, check=True)
            Image.new('RGB', (2140, 4630), (210,) * 3).save(root / 'still.png')
            cfg.write_text(json.dumps({
                'master': 'source.mov', 'still': 'still.png',
                'display': {'range': [2, 8], 'background': '#ff0000'},
            }), encoding='utf-8')
            with patch.object(live, 'studio', side_effect=AssertionError('Unexpected mockup')):
                self.run_task('fullscreen', cfg, out)
            original = out.read_bytes()
            with self.assertRaisesRegex(ValueError, 'unused'):
                self.run_task('fullscreen', cfg, out)
            self.assertEqual(original, out.read_bytes())
            self.run_task('preview', out, root / 'preview')
            self.assertTrue((root / 'preview/review.png').is_file())
            clip = root / 'preview/preview.mp4'
            self.assertEqual(live.grid_count(clip), 180)
            pixels = subprocess.check_output(live.FF + [
                '-i', str(clip), '-vf', 'crop=4:8:0:0', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'
            ])
            stride = 4 * 8 * 3
            self.assertEqual(len(pixels), 180 * stride)
            for i, level in [(0, 210), (25, 210), (26, 32), (175, 128), (176, 210), (179, 210)]:
                with self.subTest(frame=i):
                    sample = pixels[i * stride:(i + 1) * stride]
                    self.assertLessEqual(max(abs(x - level) for x in sample), 3, (min(sample), max(sample)))


class RegistrationTests(unittest.TestCase):
    def test_unknown_diagnostics_still_block_cleanup(self):
        from release_archive import inventory
        with tempfile.TemporaryDirectory() as folder, patch.object(live.workspace,'ROOT',Path(folder).resolve()):
            root = live.workspace.ROOT
            (root/'summary.json').write_text('{}')
            with self.assertRaisesRegex(ValueError,'未知文件'):
                inventory(root)
            self.assertTrue((root/'summary.json').is_file())

    def test_record_only(self):
        from runpy import run_path
        register = run_path(str(live.ROOT/'script/live/register_publish.py'))['register']
        with tempfile.TemporaryDirectory() as folder, patch.object(live.workspace,'ROOT',Path(folder).resolve()):
            group = live.workspace.ROOT/'sets/live/2026-12-01_test_L1201a'
            group.mkdir(parents=True)
            path = group/'记录.md'
            head = '# test\n## 平台发布\n### 小红书\n交付类型：static\n发布状态：未发布\n'
            body = '### 小红书\n交付类型：live\n发布准备：已完成\n发布状态：未发布\n发布日期：\n作品链接：\n'
            path.write_bytes((head+body).replace('\n','\r\n').encode('utf-8-sig'))
            self.assertEqual(register(group),['发布日期','作品链接'])
            self.assertEqual(register(group,'2026-12-01','https://example.org/test'),[])
            saved = path.read_bytes()
            self.assertTrue(saved.startswith(head.replace('\n','\r\n').encode('utf-8-sig')))
            self.assertIn('发布状态：已发布',saved.decode())
            self.assertEqual(register(group),[])
            with self.assertRaises(ValueError):
                register(group,'2026-12-02')
            self.assertEqual(path.read_bytes(),saved)
            for invalid in (body+body,body.replace('已完成','待核验')):
                path.write_bytes((head+invalid).encode())
                with self.assertRaises(ValueError):
                    register(group)
                self.assertEqual(path.read_bytes(),(head+invalid).encode())


if __name__ == '__main__':
    unittest.main(verbosity=2)
