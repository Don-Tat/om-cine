"""Replay OM-Emu timing with a test pattern or local video and a separate monitor."""
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import subprocess

RATES = {23: '24000/1001', 24: '24', 25: '25', 30: '30000/1001', 50: '50', 60: '60000/1001'}


HERE = Path(__file__).resolve().parent


def footage(source, fps, count, film, web):
    # Decode by source timestamps before assigning the independent playback clock.
    command = ['ffmpeg', '-nostdin', '-v', 'error', '-i', str(Path(source).resolve(strict=True)),
               '-map', '0:v:0', '-vf', f'fps={fps},scale=640:360:force_original_aspect_ratio=decrease,'
               'pad=640:360:(ow-iw)/2:(oh-ih)/2,setsar=1', '-frames:v', str(count),
               '-pix_fmt', 'rgba', '-f', 'rawvideo', '-']
    if film:
        web = web or HERE.parents[1] / 'webapp/src'
        return [command, ['node', HERE/'look.mjs', web, film]]
    return [command]


def pipe(commands):
    from contextlib import ExitStack
    with ExitStack() as stack:
        jobs = []
        for index, cmd in enumerate(commands):
            prev = jobs[-1].stdout if jobs else None
            proc = stack.enter_context(subprocess.Popen(
                cmd, stdin=prev, stdout=subprocess.PIPE if index+1 < len(commands) else None))
            if prev:
                prev.close()
            jobs.append(proc)
        for job in reversed(jobs):
            if job.wait():
                raise subprocess.CalledProcessError(job.returncode, job.args)


def render(clip, prefix, source=None, film=None, web=None, waveform=False):
    rate = RATES[clip['code']]
    fps = clip['fps']
    count = clip['frames']
    if not (0 < fps <= 241 and 0 < count <= 3600 and
            count == math.floor((clip['stopped'] - clip['t0']) / 1e9 * fps)
            and math.isclose(float(Fraction(rate)), clip['playback'])):
        raise ValueError('Invalid recording interval')
    # Sample motion at capture speed. Present every sample once at playback speed.
    if film and not source:
        raise ValueError('A film requires input footage')
    inputs = footage(source, fps, count, film, web) if source else []
    media = (['-f', 'rawvideo', '-pixel_format', 'rgba', '-video_size', '640x360', '-framerate', rate, '-i', '-']
             if source else ['-r', rate, '-f', 'lavfi', '-i', f'testsrc2=size=640x360:rate={fps}'])
    filters = ("[0:v]format=yuv420p,split[clean][screen];"
               "[screen]geq=lum='if(gt(lum(X,Y),210)*lt(mod(X+Y,12),6),16,lum(X,Y))'"
               ":cb='cb(X,Y)':cr='cr(X,Y)',"
               "drawbox=x=0:y=46:w=640:h=268:color=white:t=2[monitor]")
    if waveform:
        filters = filters.replace('split[clean][screen]', 'split=3[clean][screen][scope]').replace(
            '[monitor]', '[marked];[scope]waveform=mode=column:display=overlay:components=1,'
            'scale=256:104[wave];[marked][wave]overlay=12:244[monitor]')
    command = ['ffmpeg', '-nostdin', '-v', 'error', '-n', *media, '-filter_complex', filters]
    title = film or ('source' if source else 'synthetic')
    outputs = []
    for label in ('clean', 'monitor'):
        path = f'{prefix}-{label}.mp4'
        outputs.append(path)
        command += ['-map', f'[{label}]', '-frames:v', str(count),
                    '-fps_mode', 'passthrough', '-c:v', 'libx264', '-preset', 'veryfast',
                    '-crf', '0', '-metadata', f'title=OM-Cine {title} {label}', path]
    pipe([*inputs, command])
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
    parser.add_argument('--source', type=Path)
    parser.add_argument('--film')
    parser.add_argument('--web', type=Path)
    parser.add_argument('--waveform', action='store_true')
    args = parser.parse_args()
    data = json.loads(args.report.read_text())
    args.directory.mkdir(parents=True, exist_ok=False)
    for index, clip in enumerate(data['clips']):
        render(clip, args.directory / f'take-{index}', args.source, args.film, args.web, args.waveform)
