"""Sample native luma in eight evenly spaced frames per camera original."""
import argparse
from pathlib import Path
from statistics import median

import av
import numpy as np


def luma_crop(frame):
    # Read the plane directly to retain precision and avoid RGB range conversion.
    plane = frame.planes[0]
    bits = frame.format.components[0].bits
    if frame.format.name not in ('yuvj420p', 'yuv420p', 'yuv420p10le'):
        raise ValueError(frame.format.name)
    dtype = np.dtype('u1' if bits == 8 else '<u2')
    rows = np.frombuffer(plane, dtype).reshape(-1, plane.line_size // dtype.itemsize)
    y, x = frame.height // 2, frame.width // 2
    if min(x, y) < 256 or frame.color_range not in (1, 2):
        raise ValueError('Need a 512-square sample and known range')
    span = (1 << bits) - 1 if frame.color_range == 2 else 219 << (bits-8)
    black = 0 if frame.color_range == 2 else 16 << (bits-8)
    return (rows[y-256:y+256, x-256:x+256].astype(float) - black) * (255 / span)


def detail(crop):
    lap = 4*crop[1:-1,1:-1] - crop[2:,1:-1] - crop[:-2,1:-1] - crop[1:-1,2:] - crop[1:-1,:-2]
    return np.sqrt(np.mean(lap**2))


def inspect(path):
    with av.open(str(path)) as movie:
        stream = movie.streams.video[0]
        if stream.frames < 8:
            raise ValueError('Need a known frame count of at least eight')
        scores, rounded = [], []
        for i in range(8):
            target = (stream.start_time or 0) + stream.duration * (2*i+1)//16
            movie.seek(target, stream=stream)
            frame = next(f for f in movie.decode(stream) if f.pts >= target)
            crop = luma_crop(frame)
            scores.append(detail(crop))
            rounded.append(detail(np.rint(crop)))
        print(path.name, stream.codec_context.name, frame.format.name,
              'full' if frame.color_range == 2 else 'limited', frame.width, frame.height,
              stream.average_rate, stream.frames, f'{median(scores):.2f}', f'{median(rounded):.2f}', sep=',')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('movies', nargs='+', type=Path)
    print('file,codec,format,range,width,height,fps,frames,median_luma_laplacian_rms,rounded_8bit_rms')
    for path in parser.parse_args().movies:
        inspect(path)
