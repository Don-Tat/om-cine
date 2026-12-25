"""Measure the left ornament frame and center texture in four OM-3 reference clips."""
import argparse
from pathlib import Path

import av
import numpy as np

from reference import detail

# Native UHD pixel locations. The frame shifts between takes.
POST = {1490:300, 1491:180, 1502:670, 1503:780}


def edge(row, x):
    """Return 80-to-20% width and bright-side overshoot on a descending edge."""
    # The initial location comes from a four-pixel difference, not a single noisy pixel.
    left = x-48
    start = left + np.argmax(row[left:left+96]-row[left+4:left+100])
    segment = row[start-10:start+15]
    high, low = np.median(segment[:6]), np.median(segment[-6:])
    if high-low < 32:
        return None
    norm = (segment-low)/(high-low)
    crossings = []
    for threshold in (0.8,0.2):
        indices = np.flatnonzero((norm[:-1]>=threshold) & (norm[1:]<threshold))
        if len(indices)!=1:
            return None
        i = indices[0]
        crossings.append(i+(norm[i]-threshold)/(norm[i]-norm[i+1]))
    a,b = crossings
    if not 5 < a < b < 19:
        return None
    return b-a, 100*(norm[5:13].max()-1)


def measure(y, x):
    probes = [edge(y[i:i+8].mean(axis=0),x) for i in range(320,600,8)]
    valid = [v for v in probes if v is not None]
    # Cycling lights occasionally leave the post too dark for a stable crossing.
    width, halo = np.median(valid,axis=0) if len(valid)>=18 else (np.nan,np.nan)
    return width,halo,detail(y[824:1336,1664:2176])


def samples(path, number):
    with av.open(str(path)) as movie:
        stream = movie.streams.video[0]
        if (stream.codec_context.width,stream.codec_context.height)!=(3840,2160) or stream.frames<242:
            raise ValueError('Expected the full UHD original or its matched control')
        stream.thread_type = 'AUTO'
        for index,frame in enumerate(movie.decode(stream)):
            if index>240:
                break
            if index%8:
                continue
            if abs(frame.time-index*1001/24000)>0.001:
                raise ValueError('Unexpected frame timing')
            if frame.color_range!=2 or frame.format.name not in ('yuvj420p','yuv420p','yuv420p10le'):
                raise ValueError('Expected full-range planar 4:2:0')
            bits = frame.format.components[0].bits
            y = frame.to_ndarray()[:2160].astype(np.float32)*(255/((1<<bits)-1))
            yield measure(y,POST[number])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('originals',type=Path)
    parser.add_argument('--controls',type=Path)
    args = parser.parse_args()
    for number in POST:
        stem = f'PC25{number}'
        original = np.array(list(samples(args.originals/(stem+'.MOV'),number)))
        valid = np.isfinite(original[:,0])
        if len(original)!=31 or valid.sum()<5:
            raise ValueError(f'Too few usable samples for {stem}')
        print(stem, valid.sum(), 'of 31 usable edges, width_px, overshoot_pct, texture_rms (10th, 50th, 90th percentiles)')
        print(np.round(np.nanpercentile(original,[10,50,90],axis=0),3))
        if args.controls and number>=1502:
            control = np.array(list(samples(args.controls/(stem+'-control.mp4'),number)))
            if original.shape!=control.shape or len(control)!=31:
                raise ValueError('Incomplete pair')
            paired = valid & np.isfinite(control[:,0])
            if paired.sum()<5:
                raise ValueError('Too few matching edges')
            print('paired edges',paired.sum(),'median AVC minus original',
                  np.round(np.nanmedian(control-original,axis=0),3))


if __name__=='__main__':
    main()
