"""Read-only E147 table inventory for the three pinned builds."""
import argparse
import json
from pathlib import Path
import struct
import re
from probe import BASE, HASHES, inspect

GEOMETRY = 0x60663674
RATE = {'avc': 0x606df544, 'hevc': 0x606df60c}
SITES = {'sum': (0x6053c32d, 7), 'pair': (0x6053e6d8, 6), 'label': (0x611d01c7, 5)}


def geometry(image):
    if image[0x604ad64b-BASE:0x604ad661-BASE].hex() != '8115a530c4030014f91418f1e0fcd074366660de0000':
        raise ValueError('Unexpected geometry accessor')
    rows = []
    for i in range(48):
        addr = GEOMETRY + 24*i
        x, y, *fields, tag, flags, mx, my = struct.unpack_from('<II6H4B', image, addr-BASE)
        # Hypothesis only. Multiple consumers pair the first two words with +22/+23.
        width, height = fields[-2:]
        span = [width*x*mx/65536, height*y*my/65536] if all((width,height,x,y,mx,my)) else None
        rows.append(dict(index=i, address=hex(addr), pairs=list(zip(fields[::2], fields[1::2])),
                         words=[x,y], tags=[tag,flags], factors=[mx,my], candidate_span=span))
    return rows


def geometry_callers(image):
    # Match MN10300 direct CALL encodings only. Data may also match.
    sites = []
    for match in re.finditer(rb'[\xcd\xdd]', image):
        pos = match.start()
        size = 5 if image[pos] == 0xcd else 7
        if pos + size <= len(image):
            displacement = int.from_bytes(image[pos+1:pos+size-2], 'little', signed=True)
            if BASE + pos + displacement == 0x604ad64b:
                sites.append(hex(BASE + pos))
    return sites


def rates(image, addr):
    words = struct.unpack_from('<50I', image, addr-BASE)
    return dict(address=hex(addr), rows=[words[i:i+10] for i in range(0,40,10)], slow_quick=words[40:])


def report(kind, path):
    mapping = inspect(kind, path)
    image = path.read_bytes()
    return dict(build=kind, rule=mapping, geometry=geometry(image),
                geometry_call_candidates=geometry_callers(image),
                rates={k:rates(image,a) for k,a in RATE.items()},
                readers={k:image[a-BASE:a-BASE+n].hex() for k,(a,n) in SITES.items()})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind',choices=HASHES)
    parser.add_argument('image',type=Path)
    args=parser.parse_args()
    print(json.dumps(report(args.kind,args.image),indent=2))
