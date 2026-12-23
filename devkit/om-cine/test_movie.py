import subprocess
import tempfile
import unittest
from pathlib import Path

from render import render


def pixels(*inputs):
    return subprocess.check_output(['ffmpeg', '-v', 'error', *inputs, '-frames:v', '3',
                                    '-pix_fmt', 'yuv420p', '-f', 'rawvideo', '-'])


class MovieTests(unittest.TestCase):
    def test_speed_and_monitor(self):
        with tempfile.TemporaryDirectory() as tmp:
            prefix = Path(tmp) / 'speed'
            render(dict(code=30, fps=60000/1001, playback=30000/1001,
                        frames=5, t0=0, stopped=100000000), prefix)
            expected = pixels('-f', 'lavfi', '-i', 'testsrc2=size=640x360:rate=60000/1001')
            clean = pixels('-i', str(prefix)+'-clean.mp4')
            monitor = pixels('-i', str(prefix)+'-monitor.mp4')
            self.assertEqual(len(clean), 3*640*360*3//2)
            self.assertTrue(clean == expected)
            self.assertTrue(monitor != clean)
            self.assertEqual(monitor[46*640:47*640], bytes([235])*640)

    def test_wrong_count(self):
        with self.assertRaises(ValueError):
            render(dict(code=30, fps=30000/1001, playback=30000/1001,
                        frames=300, t0=0, stopped=1000000000), 'invalid')
