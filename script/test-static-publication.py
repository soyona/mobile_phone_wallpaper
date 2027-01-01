import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import publication
from static.record_publication import register, ws
from live.register_publish import register as live_register


class Registration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        scope = patch.object(ws, 'ROOT', root)
        scope.start()
        self.addCleanup(scope.stop)
        self.index = root/'发布记录.md'
        self.index.write_text(publication.HEADER, encoding='utf8')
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
        self.assertEqual(run(date='2027-01-01')['missing'], ['作品链接'])
        self.assertEqual(run(date='2027-01-01')['missing'], ['作品链接'])
        self.assertEqual(run(url='https://example.org/p')['missing'], [])
        before = self.file.read_bytes()
        self.assertFalse(run()['changed'])
        self.assertEqual(before, self.file.read_bytes())
        self.assertTrue(before.startswith(b'\xef\xbb\xbf'))
        body = before.decode()
        self.assertIn('发布时间：2027-01-01\r\n',body)
        self.assertIn('作品链接：https://example.org/p',body)
        self.assertNotIn('待执行',body)
        self.assertEqual(body.count('发布状态：未发布'),1)
        for args in [dict(date='2027-01-02'),dict(url='https://example.org/q')]:
            with self.assertRaises(ValueError):
                run(**args)
            self.assertEqual(before,self.file.read_bytes())

    def test_time_and_repair(self):
        with patch.object(publication, 'local_minute', return_value='2027-01-01 19:31'):
            result = register(self.group, 'xhs')
        self.assertEqual(result['time'], '2027-01-01 19:31')
        self.assertFalse(register(self.group, 'xhs')['changed'])
        self.save(self.body)
        self.assertEqual(register(self.group, 'xhs')['time'], result['time'])
        self.index.write_text(publication.HEADER, encoding='utf8')
        self.assertTrue(register(self.group, 'xhs')['changed'])
        register(self.group, 'xhs', '2027-01-02 20:30', correct_time=True)
        self.assertIn('2027-01-02 20:30', self.index.read_text('utf8'))
        self.assertIn('2027-01-02 20:30', self.file.read_text('utf8'))
        self.save(self.body.replace('发布日期：','发布时间：2027-01-03'))
        with self.assertRaises(ValueError):
            register(self.group, 'xhs')

    def test_groups(self):
        first = self.body.split('### 抖音')[0]
        self.save(first + '### 抖音' + first.split('### 小红书')[1])
        register(self.group, 'xhs', '2027-01-01')
        register(self.group, 'douyin', '2027-01-01 10:00')
        other = self.group.with_name('2028-01-01_测试_S0101a')
        other.mkdir()
        (other/'记录.md').write_text(first, encoding='utf8')
        register(other, 'xhs', '2028-01-01')
        live = ws.ROOT/'sets/live/2027-01-01_潮 汐_L0101a'
        live.mkdir(parents=True)
        (live/'记录.md').write_text(first.replace('static','live').replace('S0101a','L0101a')
                                    .replace('发布日期','发布时间'), encoding='utf8')
        self.assertEqual(live_register(live, '2027-01-01 11:30'), ['作品链接'])
        live_register(live, link='https://example.com')
        self.assertNotIn('待执行', (live/'记录.md').read_text('utf8'))
        rows = self.index.read_text('utf8').splitlines()[4:]
        self.assertEqual(len(rows), 4)
        for row, expected in zip(rows, ['2028-01-01_', '潮%20汐', '抖音', '2027-01-01 | 小红书']):
            self.assertIn(expected, row)

    def test_interruption(self):
        original = publication.replace
        def interrupt(path, before, after):
            if path == self.index:
                raise OSError('interrupted')
            original(path, before, after)
        with patch.object(publication, 'replace', interrupt), self.assertRaises(OSError):
            register(self.group, 'xhs', '2027-01-01 12:34')
        self.assertEqual(register(self.group, 'xhs')['time'], '2027-01-01 12:34')

    def test_parallel_clis(self):
        scripts = ws.ROOT/'script'
        for rel in ('publication.py', 'workspace.py', 'static/record_publication.py',
                    'live/register_publish.py'):
            dest = scripts/rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(Path(__file__).resolve().parent/rel, dest)
        live = ws.ROOT/'sets/live/2027-01-01_另一组_L0101a'
        live.mkdir(parents=True)
        (live/'记录.md').write_text(self.body.replace('static','live').replace('S0101a','L0101a'),
                                   encoding='utf8')
        cmds = [[scripts/'static/record_publication.py', self.group, '--platform','xhs'],
                [scripts/'live/register_publish.py', live]]
        procs = [subprocess.Popen([sys.executable, '-I', '-B', '-X', 'utf8', *args,
                                   '--date', '2027-01-01 10:05'], stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE) for args in cmds]
        results = [proc.communicate(timeout=20) for proc in procs]
        self.assertEqual([proc.returncode for proc in procs], [0, 0], results)
        text = self.index.read_text('utf8')
        self.assertEqual(text.count('| S0101a |'), 1)
        self.assertEqual(text.count('| L0101a |'), 1)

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
        with patch.object(Path, 'read_bytes', side_effect=[self.body.encode(), publication.HEADER.encode(), b'changed']):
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
