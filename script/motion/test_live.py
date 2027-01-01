"""Promotional Live Photo regression tests using only generated fixtures."""
import json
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


if __name__ == '__main__':
    unittest.main(verbosity=2)
