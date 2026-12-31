"""Inspect the first video stream in a local, single-video MOV/MP4."""
import json
import re
import struct
import subprocess
import sys
from pathlib import Path


def boxes(f, start, end):
    while start < end:
        if end - start < 8:
            raise ValueError('Truncated box header')
        f.seek(start)
        size, kind = struct.unpack('>I4s', f.read(8))
        if size == 1:
            size, = struct.unpack('>Q', f.read(8))
        elif size == 0:
            size = end - start
        if start + size > end or start + size < f.tell():
            raise ValueError(f'Invalid {kind!r} size')
        yield kind, f.tell(), start + size
        start += size


def colors(f, start, end, level=0):
    chain = [b'moov', b'trak', b'mdia', b'minf', b'stbl', b'stsd']
    for kind, pos, stop in boxes(f, start, end):
        if level < len(chain):
            if kind == chain[level]:
                yield from colors(f, pos + (8 if kind == b'stsd' else 0), stop, level+1)
        elif level == len(chain) and kind in (b'hvc1', b'hev1', b'avc1', b'avc3'):
            yield from colors(f, pos+78, stop, level+1)
        elif level == len(chain)+1 and kind == b'colr':
            f.seek(pos)
            data = f.read(min(stop-pos, 11))
            if data[:4] in (b'nclc', b'nclx'):
                if len(data) < 10:
                    raise ValueError('Truncated colour description')
                p, t, m = struct.unpack('>HHH', data[4:10])
                item = dict(primaries=p, transfer=t, matrix=m)
                if data[:4] == b'nclx':
                    if len(data) < 11:
                        raise ValueError('Truncated nclx')
                    item['full_range'] = data[10] >> 7
                yield item


def compare(colr, vui):
    if len(colr) != 1:
        return 'inconclusive'
    common = colr[0].keys() & vui.keys()
    if any(2 in (colr[0][k], vui[k]) for k in common):
        return 'inconclusive'
    if any(colr[0][k] != vui[k] for k in common):
        return 'different'
    if not colr[0].keys() <= common:
        return 'inconclusive'
    return 'matching declared fields'


def inspect(path):
    path = str(Path(path).resolve(strict=True))
    info = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries',
        'stream=codec_name,profile,pix_fmt,width,height,avg_frame_rate,nb_frames,duration,bit_rate,color_range,color_space,color_transfer,color_primaries',
        '-of', 'json', path]))['streams']
    if len(info) != 1 or info[0]['codec_name'] not in ('h264', 'hevc'):
        raise ValueError('Expected one H.264 or HEVC video stream')
    with open(path, 'rb') as f:
        colr = list(colors(f, 0, f.seek(0, 2)))
    trace = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'info',
                            '-i', path, '-map', '0:v:0', '-c', 'copy', '-bsf:v',
                            'trace_headers', '-frames:v', '1', '-f', 'null', '-'],
                           capture_output=True, text=True, check=True).stderr
    vui = {}
    for field, name in [('colour_primaries', 'primaries'), ('transfer_characteristics', 'transfer'),
                        ('matrix_coefficients|matrix_coeffs', 'matrix'), ('video_full_range_flag', 'full_range')]:
        values = set(re.findall(r'\s(?:'+field+r')\s+[01]+\s+=\s+(\d+)', trace))
        if len(values) == 1:
            vui[name] = int(values.pop())
        elif values:
            raise ValueError('Conflicting sequence parameters for ' + name)
    return dict(stream=info[0], container=colr, initial_vui=vui, comparison=compare(colr, vui))


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('Usage: python3 clip.py FILE.mov')
    print(json.dumps(inspect(sys.argv[1]), indent=2))
