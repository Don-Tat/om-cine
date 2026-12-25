"""Report section capacity for the pinned OM-3 build without importing its code."""
import argparse
import ast
import re
import struct
from pathlib import Path

from probe import BASE, HASHES, verify


def measure(repo, build):
    image = build / 'main.bin'
    verify(image, HASHES['baseline'])
    regions = {}
    for filename in ('build.py', 'gridlines.py'):
        for stmt in ast.parse((repo / 'firmware' / filename).read_text()).body:
            if not isinstance(stmt, ast.Assign):
                continue
            name = ast.unparse(stmt.targets[0])
            if re.fullmatch(r'EXT[1-9][0-9]?', name):
                regions[int(name[3:])] = ast.literal_eval(stmt.value)
            elif name == '(S4_WORD, S4_LO, S4_HI)':
                word, lo, hi = ast.literal_eval(stmt.value)
                with image.open('rb') as f:
                    f.seek(word - BASE)
                    end, = struct.unpack('<I', f.read(4))
                if not lo <= end <= hi:
                    raise ValueError('Invalid section 4 load boundary')
                regions[16] = lo, end
    with image.open('rb') as f:
        for index in range(1, 17):
            start, stop = regions[index]
            blob = (build / f'ext{index}.bin').read_bytes()
            f.seek(start - BASE)
            if len(blob) > stop-start:
                raise ValueError(f'ext{index} exceeds declared capacity')
            data = f.read(len(blob))
            if len(data) != len(blob):
                raise ValueError('Truncated image')
            changed = sum(a != b for a, b in zip(blob, data))
            print(f'ext{index},{start:#x},{stop:#x},{len(blob)},{stop-start-len(blob)},{changed}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo', type=Path)
    parser.add_argument('build', type=Path)
    args = parser.parse_args()
    print('section,start,end_exclusive,used,remaining,bytes_different_after_link')
    measure(args.repo, args.build)
