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

    def test_film_and_scope(self):
        import os
        web = Path(os.environ.get('OM_CINE_WEB', Path(__file__).resolve().parents[2]/'webapp/src'))
        clip = dict(code=30, fps=60000/1001, playback=30000/1001,
                    frames=5, t0=0, stopped=100000000)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root/'input.mov'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
                            'testsrc2=size=320x180:rate=24', '-frames:v', '8',
                            '-c:v', 'libx264', str(source)], check=True)
            render(clip, root/'plain', source)
            render(clip, root/'film', source, 'Portra 400', web)
            render(clip, root/'scope', source, 'Portra 400', web, waveform=True)
            def read(name):
                return pixels('-i', str(root/(name+'.mp4')))
            self.assertTrue(read('plain-clean') != read('film-clean'))
            self.assertTrue(read('scope-clean') == read('film-clean'))
            self.assertTrue(read('scope-monitor') != read('film-monitor'))
