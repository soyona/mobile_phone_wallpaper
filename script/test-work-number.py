"""Run with .runtime/python/python.exe -B script/test-work-number.py."""
import runpy
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops

import work_number as wn

checks = runpy.run_path(str(wn.SCRIPT/'verify-work-number.py'))


class NumberTests(unittest.TestCase):
    def test_group(self):
        with tempfile.TemporaryDirectory() as folder:
            group = Path(folder)/'sets/2024-02-29_x_y_A0229'
            group.mkdir(parents=True)
            record = group/'记录.md'
            record.write_text('- 编号：A0229', encoding='utf8')
            self.assertEqual(wn.resolve([group/'wallpapers/a.png']), 'A0229')
            with self.assertRaises(ValueError):
                wn.resolve([group/'a.png'], 'B0229')
            record.write_text('- 编号：A0228', encoding='utf8')
            with self.assertRaises(ValueError):
                wn.read_set(group)
        for code in ('', 'a1227', 'A0001', 'A02230', 'A0230', 'XXXX'):
            with self.assertRaises(ValueError):
                wn.validate(code)

    def test_pixels(self):
        for number, color in [('A1227', '#d4d4d4'), ('M1227', 'white'), ('W1227', 'black'),
                              ('A1111', '#323232'), ('B0630', '#c4c6cb'), ('S1227a', 'white'), ('L1227a', 'black')]:
            base = Image.new('RGB', wn.SIZE, color)
            image = base.copy()
            wn.draw(image, number)
            box, mask = wn.layout(number)
            self.assertEqual(box[2:], (1023, 1407))
            self.assertEqual(ImageChops.difference(base, image).getbbox(), box)
            checks['check_pixels'](image.crop(box), mask)
            with self.assertRaises(ValueError):
                checks['check_pixels'](base.crop(box), mask)
            if number != 'A1227':
                other, reference = wn.layout('A1227')
                with self.assertRaises(ValueError):
                    checks['check_pixels'](image.crop(other), reference)
            with self.assertRaises(ValueError):
                wn.draw(image, number)
        with self.assertRaises(ValueError):
            wn.draw(Image.new('RGB', wn.SIZE, 'gray'), 'A1227')

    def test_copy(self):
        def check(fields):
            text = ''.join(f'```text\n{field}\n```\n' for field in fields)
            checks['check_copy'](text, 'A1227')
        fields = ['标题', '作品 A1227', 'A1227｜商品', '介绍']
        check(fields*2)
        for number in ('S1227a', 'L1227a'):
            updated = [block.replace('A1227', number) for block in fields]
            copy = ''.join('```text\n'+value+'\n```\n' for value in updated)
            checks['check_copy'](copy, number)
            with self.assertRaises(ValueError):
                checks['check_copy'](copy.replace(number, number[:-1]+'b'), number)
        with self.assertRaises(ValueError):
            check(fields[:2]+['商品｜A1227', '介绍'])
        for i, wrong in enumerate(['A1227', 'B1227', 'A1227', '介绍 A1227']):
            with self.assertRaises(ValueError):
                check(fields[:i]+[wrong]+fields[i+1:])


if __name__ == '__main__':
    unittest.main()
