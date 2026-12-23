"""Exercise actual FFmpeg output using flat patches and controlled edges."""
import subprocess
import unittest

from monitor import BANDS, effect


def apply(row, mode, threshold=100):
    width = len(row)
    height = 16
    raw = bytes(row)*height + bytes([128])*(width*height//2)
    return subprocess.run(['ffmpeg', '-v', 'error', '-f', 'rawvideo', '-pixel_format', 'yuv420p',
                           '-video_size', f'{width}x{height}', '-i', '-', '-vf', effect(mode, threshold),
                           '-pix_fmt', 'yuv420p', '-f', 'rawvideo', '-'],
                          input=raw, stdout=subprocess.PIPE, check=True).stdout


class MonitorTests(unittest.TestCase):
    def test_all_luma_codes(self):
        data = apply([y for y in range(256) for _ in range(16)], 'false-color')
        size = 4096*16
        for y in range(256):
            expected = next(yuv for limit, yuv in BANDS if y <= limit)
            actual = (data[16*y+8], data[size+8*y+4], data[size+size//4+8*y+4])
            self.assertEqual(actual, tuple(y if v == 'val' else v for v in expected), y)

    def test_edge_strength(self):
        row = [50]*32+[70]*32+[180]*32
        low = apply(row, 'peaking', 50)
        high = apply(row, 'peaking', 150)
        self.assertEqual(low[31:33], bytes([145,145]))
        self.assertEqual(high[31:33], bytes([50,70]))
        self.assertEqual(high[63:65], bytes([145,145]))
        self.assertEqual(high[8:24], bytes([50])*16)

    def test_invalid_threshold(self):
        for value in (-1, 0, 256, '1'):
            with self.assertRaises(ValueError):
                effect('peaking', value)
