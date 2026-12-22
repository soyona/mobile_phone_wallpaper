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


class PromotionTests(unittest.TestCase):
    def test_display_grid(self):
        for count in (9, 90, 360, 600):
            with self.subTest(count=count):
                indices = live.display_indices(count, {})
                self.assertEqual(len(indices), 90)
                self.assertEqual((indices[0], indices[-1]), (0, count - 1))
                self.assertEqual(sorted(indices), indices)
        self.assertEqual(live.display_indices(100, {'range': [3, 92]}), list(range(3, 93)))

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
            self.assertEqual(live.grid_count(clip), 120)
            pixels = subprocess.check_output(live.FF + [
                '-i', str(clip), '-vf', 'crop=4:8:0:0', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'
            ])
            stride = 4 * 8 * 3
            self.assertEqual(len(pixels), 120 * stride)
            for i, level in [(0, 210), (25, 210), (26, 32), (115, 128), (116, 210), (119, 210)]:
                with self.subTest(frame=i):
                    sample = pixels[i * stride:(i + 1) * stride]
                    self.assertLessEqual(max(abs(x - level) for x in sample), 3, (min(sample), max(sample)))


if __name__ == '__main__':
    unittest.main(verbosity=2)
