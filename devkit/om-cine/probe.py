"""Compare E147 codec rule data without producing firmware. See upstream PR 51."""
import argparse
import json
import struct
from pathlib import Path

from check import LOCK, verify

BASE = 0x60021020
TABLE = 0x605D2450
RULE = 0x605D24C8
HASHES = {
    'factory': LOCK['firmware']['MAIN_SHA'],
    'baseline': '8a71292f8ca96150d1f775c2659caded5b52e801371b1b94d5459d9cfba65d71',
    'pr51': 'e03f557cb898e252fe224916637763d57da7e3df0dae6cb082266f531057680c',
}


def inspect(kind, path):
    verify(path, HASHES[kind])
    with path.open('rb') as f:
        f.seek(RULE - BASE)
        if struct.unpack('<4I', f.read(16)) != (0x605D23E8, 1, TABLE, 0x08530006):
            raise ValueError('Unexpected codec record')
        f.seek(TABLE - BASE)
        values = struct.unpack('<12h', f.read(24))
    keys = (0, 252, 251, 253, 254, 255)
    expected = keys if kind == 'pr51' else (254, 254, 254, 254, 254, 255)
    if values[::2] != keys or values[1::2] != expected:
        raise ValueError('Unexpected picture mode mapping')
    return dict(zip(keys, expected))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=HASHES)
    parser.add_argument('image', type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.kind, args.image)))
