"""Check a live.mjs E147 capture, including decoded display frames."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from fractions import Fraction


def validate(report):
    first, *frames, last = report['log']
    rec = report['recording']
    count = report['count']
    if not 2 <= count <= 60 or len(frames) != count:
        raise ValueError('Unexpected sample count')
    if first['label'] != 'before' or last['label'] != 'after':
        raise ValueError('Missing standby captures')
    if not first['ns'] < rec['t0'] < rec['stopped'] < last['ns']:
        raise ValueError('Recording outside standby captures')
    prev = first['ns']
    for i, row in enumerate(frames):
        if row['index'] != i or row['label'] != f'frame{i}':
            raise ValueError(f'Skipped or repeated input at {i}')
        if not rec['t0'] <= row['ns'] < rec['stopped'] or row['ns'] <= prev:
            raise ValueError(f'Invalid sample time at {i}')
        prev = row['ns']
    counter = report['counter']
    if len(counter) != count+2 or (count >= 30 and len(set(counter[1:-1])) < 2):
        raise ValueError('Missing or frozen counter region')
    return count


def verify(directory):
    report = json.loads((directory/'trace.json').read_text())
    count = validate(report)
    files = ['before.png', 'display.mp4', 'after.png']
    if 'card' in report:
        clean = (directory/'clean.mp4').read_bytes()
        if hashlib.sha256(clean).hexdigest() != report['card']['sha256']:
            raise ValueError('Clean stream differs from original card readback')
        if not (directory/'movie.omsd').is_file():
            raise ValueError('Missing virtual card')
        files.append('clean.mp4')
    for name in files:
        stream, = json.loads(subprocess.check_output([
            'ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v',
            '-show_entries', 'stream=width,height,nb_read_frames,avg_frame_rate',
            '-of', 'json', str(directory/name)]))['streams']
        video = name.endswith('mp4')
        expected = (640, 360) if name == 'clean.mp4' else (900, 600)
        if (stream['width'], stream['height']) != expected:
            raise ValueError(f'Unexpected dimensions in {name}')
        if int(stream['nb_read_frames']) != (count if video else 1):
            raise ValueError(f'Unexpected decoded count in {name}')
        if video and Fraction(stream['avg_frame_rate']) != 15:
            raise ValueError('Unexpected display playback rate')
    print(f'{directory} verified {count} ordered samples and two standby captures')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    verify(parser.parse_args().directory)
