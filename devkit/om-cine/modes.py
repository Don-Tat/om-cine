"""Read-only E147 table inventory for the three pinned builds."""
import argparse
import json
from pathlib import Path
import struct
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
        fields = struct.unpack_from('<6H', image, addr-BASE+8)
        rows.append(dict(index=i, address=hex(addr), pairs=list(zip(fields[::2], fields[1::2]))))
    return rows


def rates(image, addr):
    words = struct.unpack_from('<50I', image, addr-BASE)
    return dict(address=hex(addr), rows=[words[i:i+10] for i in range(0,40,10)], slow_quick=words[40:])


def report(kind, path):
    mapping = inspect(kind, path)
    image = path.read_bytes()
    return dict(build=kind, rule=mapping, geometry=geometry(image),
                rates={k:rates(image,a) for k,a in RATE.items()},
                readers={k:image[a-BASE:a-BASE+n].hex() for k,(a,n) in SITES.items()})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind',choices=HASHES)
    parser.add_argument('image',type=Path)
    args=parser.parse_args()
    print(json.dumps(report(args.kind,args.image),indent=2))
