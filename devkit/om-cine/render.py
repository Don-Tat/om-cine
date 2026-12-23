"""Replay OM-Emu timing with a moving synthetic scene and a separate monitor."""
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import subprocess

RATES = {23: '24000/1001', 24: '24', 25: '25', 30: '30000/1001', 50: '50', 60: '60000/1001'}


def render(clip, prefix):
    rate = RATES[clip['code']]
    fps = clip['fps']
    count = clip['frames']
    if not (0 < fps <= 241 and 0 < count <= 3600 and
            count == math.floor((clip['stopped'] - clip['t0']) / 1e9 * fps)
            and math.isclose(float(Fraction(rate)), clip['playback'])):
        raise ValueError('Invalid recording interval')
    # Sample motion at capture speed. Present every sample once at playback speed.
    source = f'testsrc2=size=640x360:rate={fps}'
    filters = ("[0:v]split[clean][screen];"
               "[screen]geq=lum='if(gt(lum(X,Y),210)*lt(mod(X+Y,12),6),16,lum(X,Y))'"
               ":cb='cb(X,Y)':cr='cr(X,Y)',"
               "drawbox=x=0:y=46:w=640:h=268:color=white:t=2[monitor]")
    command = ['ffmpeg', '-nostdin', '-v', 'error', '-n', '-r', rate, '-f', 'lavfi', '-i', source,
               '-filter_complex', filters]
    outputs = []
    for label in ('clean', 'monitor'):
        path = f'{prefix}-{label}.mp4'
        outputs.append(path)
        command += ['-map', f'[{label}]', '-frames:v', str(count),
                    '-fps_mode', 'passthrough', '-c:v', 'libx264', '-preset', 'veryfast',
                    '-crf', '0', '-metadata', 'title=OM-Cine synthetic ' + label, path]
    subprocess.run(command, check=True)
    for path in outputs:
        stream = json.loads(subprocess.check_output([
            'ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v:0',
            '-show_entries', 'stream=nb_read_frames,avg_frame_rate', '-of', 'json', path
        ]))['streams'][0]
        if int(stream['nb_read_frames']) != count or Fraction(stream['avg_frame_rate']) != Fraction(rate):
            raise ValueError(f'Unexpected timing in {path}')
        print(path, count, rate)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path)
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    data = json.loads(args.report.read_text())
    args.directory.mkdir(parents=True, exist_ok=False)
    for index, clip in enumerate(data['clips']):
        render(clip, args.directory / f'take-{index}')
