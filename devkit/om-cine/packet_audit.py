"""Audit video packet timing and measured payload rates of a camera MOV."""
import argparse
import json
import struct
from fractions import Fraction
from pathlib import Path

import av

from clip import boxes, inspect

# E147 movie picker labels paired with the stock OMDS serializer.
MOVIE_LOOKS = {15:'Flat',16:'OM-Log400',19:'HLG',20:'OM-Cinema1',21:'OM-Cinema2'}


def movie_parameters(f):
    """Read only confirmed parameter fields. Skip camera identifiers and thumbnails."""
    ranges = [(0,f.seek(0,2))]
    for target in (b'moov',b'udta',b'TAGS'):
        ranges = [(pos,end) for start,stop in ranges
                  for kind,pos,end in boxes(f,start,stop) if kind==target]
    found = None
    for pos,end in ranges:
        if end-pos < 28:
            continue
        f.seek(pos+16)
        if f.read(12)!=b'OMDS'+struct.pack('>I',519)+b'prms':
            continue
        if end-pos < 16+523:
            raise ValueError('Truncated OMDS parameters')
        if found is not None:
            raise ValueError('Ambiguous OMDS parameters')
        def field(offset,fmt):
            f.seek(pos+16+offset)
            return struct.unpack(fmt,f.read(struct.calcsize(fmt)))
        found = dict(mode_code=field(282,'B')[0],codec_code=field(520,'B')[0],
                     filter_fields=list(field(431,'>hhh')),
                     capture_rate_override_fps=field(521,'>H')[0]/100 or None)
    if found and found['mode_code'] in MOVIE_LOOKS:
        found['movie_look'] = MOVIE_LOOKS[found['mode_code']]
    return found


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
    with open(path,'rb') as f:
        params = movie_parameters(f)
    if params is not None:
        params['codec_matches_stream'] = params['codec_code'] in {'h264':(1,),'hevc':(14,18)}[result['stream']['codec_name']]
        result['omds'] = params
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
