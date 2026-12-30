"""Run from the project root with both reference files in inbox."""
import io
import os
import unittest
from contextlib import redirect_stdout
from livp import (Path, read, package, inspect, zipfile, tracks, table, get, codec, number)
from render import cover, live_samples, metadata_track, render, W, H
from PIL import Image
import pillow_heif

LAB = Path(os.environ.get('WALLPAPER_LAB', '.runtime/livp/fixtures'))
GOOD=Path('inbox/success.livp')
BAD=Path('inbox/failed.livp')

class LivePhotoInfoTest(unittest.TestCase):
    def test_stabilization(self):
        from timeline import stabilize_live_photo_info
        original = bytes((i+j)%256 for i in range(159) for j in range(144))
        for frame in (0,37,85,158):
            with self.subTest(frame=frame):
                source = bytearray(original)
                result = stabilize_live_photo_info(source,frame)
                self.assertEqual(source,original)
                self.assertEqual(len(result),len(original))
                self.assertEqual(stabilize_live_photo_info(result,frame),result)
                reference = original[144*frame+76:144*frame+112]
                for off in range(0,len(original),144):
                    self.assertEqual(result[off:off+76],original[off:off+76])
                    self.assertEqual(result[off+76:off+112],reference)
                    self.assertEqual(result[off+112:off+144],original[off+112:off+144])

    def test_invalid_metadata(self):
        from timeline import stabilize_live_photo_info
        for size in (71*144,159*144-1,159*144+1):
            with self.assertRaisesRegex(ValueError,'metadata layout'):
                stabilize_live_photo_info(bytes(size),0)
        for frame in (-1,159,1.5,None):
            with self.assertRaisesRegex(ValueError,'marker frame'):
                stabilize_live_photo_info(bytes(159*144),frame)

    @unittest.skipUnless(Path('.runtime/livp/timeline.bin').exists(),'Requires cached timeline')
    def test_profile_modes_and_a_reference(self):
        from timeline import load_profile, payload, prepare_timeline
        native = load_profile()
        info = payload(tracks(native)[3],native)
        records = [info[i:i+144] for i in range(0,len(info),144)]
        dense_info = b''.join(records[round(i*70/158)] for i in range(159))
        stable = bytearray(dense_info)
        for i in range(159):
            stable[144*i+76:144*i+112] = dense_info[144*85+76:144*85+112]
        self.assertNotEqual(stable,dense_info)
        for compact,dense,expected in [(False,False,info),(True,False,info),
                                       (False,True,dense_info),(True,True,stable)]:
            with self.subTest(compact=compact,dense=dense):
                _,actual,marker,ticks,frame = prepare_timeline(native,compact,dense)
                self.assertEqual(actual,expected)
                self.assertEqual(len(ticks),159 if dense else 71)
                if dense:
                    self.assertEqual((marker,frame),(852,85))


class LivpTest(unittest.TestCase):
    def test_action_window(self):
        from timeline import FF, action_filter
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/'action.mov'
            ramp=b''.join(bytes([i])*256 for i in range(120))
            subprocess.run(FF+['-f','rawvideo','-pix_fmt','gray','-s','16x16','-r','60',
                               '-i','pipe:0','-c:v','png',str(source)],input=ramp,check=True)
            out=subprocess.check_output(FF+['-i',str(source),'-vf',action_filter(source),
                                            '-r','60','-pix_fmt','gray','-f','rawvideo','-'])
            self.assertEqual(list(out[::256]),[0]*77+[0,15,30,45,60,74,89,104,119]+[119]*73)
            for action, expected in [
                ({'start':0.25, 'end':1.45}, list(range(15,88,9))),
                ({'frames':[2,4,6,11,50,75,80,90,116]}, [2,4,6,11,50,75,80,90,116]),
            ]:
                data=subprocess.check_output(FF+['-i',str(source),'-vf',action_filter(source,action),
                                                 '-r','60','-pix_fmt','gray','-f','rawvideo','-'])
                self.assertEqual(list(data[::256]),[expected[0]]*77+expected+[expected[-1]]*73)
            for invalid in [{'start':1,'end':0},{'end':2.5},{'frames':[0]*9},{'end':0.04}]:
                with self.assertRaises(ValueError):
                    action_filter(source,invalid)

    @unittest.skipUnless((LAB/'B1220/B1220-key.livp').exists() and (LAB/'B1220/B1220.png').exists(),
                         'Requires the B1220 key pair')
    def test_hd_pairing(self):
        from size_probe import with_master
        source=(LAB/'B1220/B1220-key.livp')
        def normalized(raw,expected):
            (_,a),(_,m)=read(raw)
            im=Image.open(io.BytesIO(a))
            self.assertEqual(im.size,expected)
            uid=im.getexif().get_ifd(34665)[37500][32:-1]
            self.assertEqual(m.count(uid),1)
            return m.replace(uid,b'0'*36)
        with redirect_stdout(io.StringIO()):
            hd=with_master(source,source.with_name('B1220.png'))
        self.assertTrue(normalized(source.read_bytes(),(856,1852))==normalized(hd,(2140,4630)))

    @unittest.skipUnless((LAB/'K-motion.livp').exists() and (LAB/'C-motion.mp4').exists(),
                         'Requires K reference and its source')
    def test_fullscreen(self):
        from timeline import build, payload
        import struct
        ref=tracks(read((LAB/'K-motion.livp').read_bytes())[1][1])
        (_,photo),(_,movie)=read(build((LAB/'C-motion.mp4'),fullscreen=True))
        actual=tracks(movie)
        self.assertEqual(len(actual),5)
        for before,after in zip(ref,actual):
            self.assertEqual(get(before,b'edts'),get(after,b'edts'))
            self.assertEqual(get(table(before),b'stts'),get(table(after),b'stts'))
        self.assertEqual(get(actual[0],b'tkhd')[-8:],struct.pack('>II',2778<<16,1284<<16))
        self.assertEqual(payload(actual[-1],movie)[-8:],struct.pack('>ff',2778,1284))
        self.assertEqual(pillow_heif.read_heif(photo).size,(1284,2778))

    @unittest.skipUnless((LAB/'J-timeline.livp').exists() and (LAB/'eclipse.mp4').exists(),
                         'Requires J reference fixture and eclipse source')
    def test_j_resource_reproduction(self):
        from timeline import build, payload
        pillow_heif.register_heif_opener()
        def normalized(raw):
            (_,a),(_,m)=read(raw)
            uid=Image.open(io.BytesIO(a)).getexif().get_ifd(34665)[37500][32:-1]
            self.assertEqual(len(uid),36)
            self.assertIn(uid,m)
            self.assertEqual(len(tracks(m)),5)
            self.assertEqual(set(payload(tracks(m)[1],m)),{0})
            return a.replace(uid,b'0'*36),m.replace(uid,b'0'*36)
        import hashlib
        def digests(raw):
            return [hashlib.sha256(data).hexdigest() for data in normalized(raw)]
        self.assertEqual(digests(build((LAB/'eclipse.mp4'))),
                         digests((LAB/'J-timeline.livp').read_bytes()))

    def test_roundtrip(self):
        for path in (GOOD,BAD):
            with self.subTest(path=path):
                raw=path.read_bytes()
                with redirect_stdout(io.StringIO()):
                    entries=inspect(raw)
                self.assertEqual(package(entries),raw)
                self.assertEqual(b'live-photo-info' in table(tracks(entries[1][1])[-2]),path==GOOD)

    def test_corruption(self):
        raw=bytearray(GOOD.read_bytes())
        raw[100]^=1
        with self.assertRaises(zipfile.BadZipFile):
            read(raw)
        raw[-1]^=1
        with self.assertRaises(ValueError):
            read(raw)

    def test_timed_samples(self):
        m=read(GOOD.read_bytes())[1][1]
        t=tracks(m)[-2]
        self.assertEqual(len(live_samples(table(t),m)),144*120)
        st=table(metadata_track(t,400,120,10))
        self.assertEqual(number(get(st,b'stco'),16),400)
        self.assertEqual(number(get(st,b'stsz'),16),120)

    def test_cover(self):
        buf=io.BytesIO()
        Image.new('RGB',(128,256)).save(buf,format='PNG')
        uid=b'8EF4E4C4-4927-47E0-B069-B7C7AF52FCAB'
        heic=cover(buf.getvalue(),uid)
        pillow_heif.register_heif_opener()
        note=Image.open(io.BytesIO(heic)).getexif().get_ifd(34665)[37500]
        self.assertEqual(note[32:],uid+b'\0')

    @unittest.skipUnless((LAB/'eclipse.mp4').exists(),'Generate demo source first')
    def test_rotated_pair(self):
        import tempfile
        import subprocess
        import imageio_ffmpeg
        from PIL import ImageChops, ImageStat
        raw=render((LAB/'eclipse.mp4'),rotate=True)
        (_,a),(_,m)=read(raw)
        pillow_heif.register_heif_opener()
        photo=Image.open(io.BytesIO(a))
        self.assertEqual(photo.info['original_orientation'],6)
        self.assertEqual(photo.size,(W,H))
        uid=photo.getexif().get_ifd(34665)[37500][32:-1]
        self.assertEqual(len(uid),36)
        self.assertIn(uid,m)
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'test.mov'
            p.write_bytes(m)
            png=subprocess.check_output([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error',
                '-i',str(p),'-frames:v','1','-f','image2pipe','-c:v','png','-'])
            frame=Image.open(io.BytesIO(png)).convert('RGB')
            self.assertEqual(frame.size,photo.size)
            self.assertLess(max(ImageStat.Stat(ImageChops.difference(frame,photo)).mean),2)

    @unittest.skipUnless((LAB/'eclipse.mp4').exists(),'Generate demo source first')
    def test_video(self):
        raw=render((LAB/'eclipse.mp4'))
        (_,a),(_,m)=read(raw)
        self.assertEqual(pillow_heif.read_heif(a).size,(W,H))
        self.assertEqual([codec(t) for t in tracks(m)],[b'hvc1',b'mebx',b'mebx'])
        video,info,still=tracks(m)
        self.assertEqual(number(get(info,b'mdia mdhd'),20),60000)
        self.assertEqual(number(get(still,b'edts elst'),16),250)
        for t in (info,still):
            self.assertEqual(number(get(t,b'tref cdsc'),8),number(get(video,b'tkhd'),20))
        with redirect_stdout(io.StringIO()):
            inspect(raw)
        self.assertNotIn(b'2CFD5B4D-C49C-4753-9C29-1465605B2277',raw)
        self.assertEqual(m.count(b'com.apple.quicktime.content.identifier'),1)
        pillow_heif.register_heif_opener()
        uid=Image.open(io.BytesIO(a)).getexif().get_ifd(34665)[37500][32:-1]
        self.assertEqual(len(uid),36)
        self.assertIn(uid,m)

if __name__=='__main__':
    unittest.main(verbosity=2)
