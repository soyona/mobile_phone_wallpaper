import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from static.record_publication import register, ws


class Registration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        scope = patch.object(ws, 'ROOT', root)
        scope.start()
        self.addCleanup(scope.stop)
        self.group = root/'sets/static/2027-01-01_测试_S0101a'
        self.group.mkdir(parents=True)
        self.file = self.group/'记录.md'
        self.body = """# 测试
## 当前进度
### static
- 阶段 06：发布准备已完成。
- 待执行：发布至小红书。
## 创作简报
- 编号：S0101a
## 平台发布
### 小红书
交付类型：static
成品验收：已通过
宣传图验收：通过
发布准备：已完成
发布状态：未发布
发布日期：
作品链接：
### 抖音
交付类型：static
发布状态：未发布
"""
        self.save(self.body)

    def save(self, body):
        self.file.write_bytes(body.replace('\n','\r\n').encode('utf-8-sig'))

    def test_incremental(self):
        def run(**kwargs):
            return register(self.group,'xhs',**kwargs)
        self.assertEqual(run()['missing'], ['发布日期','作品链接'])
        self.assertEqual(run(date='2027-01-01')['missing'], ['作品链接'])
        self.assertEqual(run(url='https://example.org/p')['missing'], [])
        before = self.file.read_bytes()
        self.assertFalse(run()['changed'])
        self.assertEqual(before, self.file.read_bytes())
        self.assertTrue(before.startswith(b'\xef\xbb\xbf'))
        body = before.decode()
        self.assertIn('发布日期：2027-01-01\r\n',body)
        self.assertIn('作品链接：https://example.org/p',body)
        self.assertNotIn('待执行',body)
        self.assertEqual(body.count('发布状态：未发布'),1)
        for args in [dict(date='2027-01-02'),dict(url='https://example.org/q')]:
            with self.assertRaises(ValueError):
                run(**args)
            self.assertEqual(before,self.file.read_bytes())

    def test_refuse(self):
        for old,new in [('已完成','待核验'),('通过','待验收'),('S0101a','S0101b'),
                        ('static','live'),('作品链接：','作品链接：\n作品链接：'),
                        ('### 抖音','### 小红书'),('阶段 06','暂停'),
                        ('发布至小红书。','发布至小红书。附备注')]:
            self.save(self.body.replace(old,new))
            before = self.file.read_bytes()
            with self.assertRaises(ValueError):
                register(self.group,'xhs')
            self.assertEqual(before,self.file.read_bytes())

    def test_concurrent_change(self):
        with patch.object(Path, 'read_bytes', side_effect=[self.body.encode(), b'changed']):
            with self.assertRaisesRegex(ValueError, '记录已变动'):
                register(self.group, 'xhs')
        self.assertIn('未发布', self.file.read_text('utf8'))

    def test_invalid_input(self):
        for args in [dict(date='2027-02-29'),dict(url='https://x\n伪造字段'),dict(url='file:///x'),
                     dict(url='https://example.org:99999/p')]:
            with self.assertRaises(ValueError):
                register(self.group,'xhs',**args)
        for path in [self.group.parent, self.group/'other', self.group/'other/..',
                     ws.ROOT/'sets/live/2027-01-01_测试_L0101a']:
            with self.assertRaises(ValueError):
                register(path,'xhs')


if __name__ == '__main__':
    unittest.main()
