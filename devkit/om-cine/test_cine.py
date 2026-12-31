import hashlib
import io
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

import check
import clip


def box(kind, data):
    return struct.pack('>I4s', 8+len(data), kind) + data


class CineTests(unittest.TestCase):
    def test_firmware_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'input'
            path.write_bytes(b'test')
            check.verify(path, hashlib.sha256(b'test').hexdigest())
            with self.assertRaises(ValueError):
                check.verify(path, check.LOCK['firmware']['STOCK_SHA'])

    def test_sources(self):
        for source in check.LOCK['sources']:
            self.assertRegex(source['commit'], '^[a-f0-9]{40}$')
        for item in check.LOCK['files']:
            self.assertRegex(item['git_blob'], '^[a-f0-9]{40}$')
            self.assertIn(item['source'], range(len(check.LOCK['sources'])))

    def test_unspecified(self):
        self.assertEqual(clip.compare([dict(matrix=2)], dict(matrix=1)), "inconclusive")

    def test_box_boundaries(self):
        for size in (4, 100):
            with self.assertRaises(ValueError):
                list(clip.boxes(io.BytesIO(struct.pack('>I4s', size, b'mdat')), 0, 8))

    def test_extended_size(self):
        data = struct.pack('>I4sQ', 1, b'mdat', 16)
        self.assertEqual(list(clip.boxes(io.BytesIO(data), 0, 16)), [(b'mdat', 16, 16)])

    def test_container(self):
        tag = box(b'colr', struct.pack('>4sHHHB', b'nclx', 9, 14, 9, 128))
        data = box(b'stsd', bytes(8)+box(b'hvc1', bytes(78)+tag))
        for name in [b'stbl', b'minf', b'mdia', b'trak', b'moov']:
            data = box(name, data)
        data += box(b'mdat', tag)
        result = list(clip.colors(io.BytesIO(data), 0, len(data)))
        self.assertEqual(result, [dict(primaries=9, transfer=14, matrix=9, full_range=1)])
        self.assertEqual(clip.compare(result, result[0]), 'matching declared fields')
        self.assertEqual(clip.compare(result, dict(matrix=1)), 'different')
        self.assertEqual(clip.compare(result, {}), 'inconclusive')
        self.assertEqual(clip.compare(result*2, result[0]), 'inconclusive')

    def test_real_mux(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'sample.mov'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=size=128x96:rate=24',
                            '-vf','setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709','-frames:v','6','-c:v','libx264','-color_primaries','bt709',
                            '-color_trc','bt709','-colorspace','bt709','-movflags','+write_colr',str(path)], check=True)
            before = path.read_bytes()
            report = clip.inspect(path)
            self.assertEqual(report['comparison'], 'matching declared fields')
            self.assertEqual(report['initial_vui']['matrix'], 1)
            self.assertEqual(before, path.read_bytes())


    def test_hevc_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/'source.mov'
            dst = Path(tmp)/'conflict.mov'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=160x120:rate=30',
                            '-vf','setparams=color_primaries=bt2020:color_trc=bt2020-10:colorspace=bt2020nc',
                            '-frames:v','6','-c:v','libx265','-pix_fmt','yuv420p10le',
                            '-x265-params','pools=none:log-level=error','-movflags','+write_colr',str(src)], check=True)
            subprocess.run(['ffmpeg','-v','error','-i',str(src),'-c','copy','-movflags','+write_colr',
                            '-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709',str(dst)], check=True)
            report = clip.inspect(dst)
            self.assertEqual(report['stream']['profile'], 'Main 10')
            self.assertEqual(report['initial_vui']['matrix'], 9)
            self.assertEqual(report['container'][0]['matrix'], 1)
            self.assertEqual(report['comparison'], 'different')


if __name__ == '__main__':
    unittest.main()
