"""Audit video packet timing and measured payload rates of a camera MOV."""
import argparse
import json
from fractions import Fraction
from pathlib import Path

import av

from clip import inspect


def timing(packets, rate, time_base):
    ordered = sorted(packets)
    if len(ordered)<2 or rate<=0 or time_base<=0:
        raise ValueError('Need timed video packets')
    step = 1/(rate*time_base)
    if step<1:
        raise ValueError('Timebase too coarse')
    start = ordered[0][0]
    # Allow rounding to integral ticks. Frame order in the file may include B frames.
    errors = [i for i,(pts,_) in enumerate(ordered)
              if abs(pts-start-i*step)>=1 or (i and pts<=ordered[i-1][0])]
    duration = (ordered[-1][0]-start)*time_base + 1/rate
    total = sum(size for _,size in ordered)
    return dict(packets=len(ordered),seconds=float(duration),irregular_indices=errors,
                payload_mbps=round(float(8*total/duration/1_000_000),3))


def audit(path):
    result = inspect(path)
    with av.open(str(path)) as movie:
        stream = movie.streams.video[0]
        packets = []
        for packet in movie.demux(stream):
            if packet.size:
                if packet.pts is None:
                    raise ValueError('Missing presentation timestamp')
                packets.append((packet.pts,packet.size))
        result['timing'] = timing(packets,Fraction(stream.average_rate),stream.time_base)
        if stream.frames and len(packets)!=stream.frames:
            raise ValueError('Packet count differs from declared frames')
    return result


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('movies',type=Path,nargs='+')
    print(json.dumps([dict(name=p.name,**audit(p)) for p in parser.parse_args().movies],indent=2))
