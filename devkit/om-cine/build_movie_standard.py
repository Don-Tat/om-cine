"""Prepare a local E147 camera test package from the pinned Caduceus build."""
import argparse
import hashlib
import struct
import sys
from pathlib import Path

from build_dial_reapply import BASE, BASELINE, build as build_dial

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'firmware'))
from oe_container import encode, parse, wordsum


BASE_PACKAGE = 'd0e110d144bef85f15e7ddf3d57b99477208665cd85cd11ad2579d8beb281a31'
CARD_HASHES = {
    'GUIDES.BIN': 'a8d6f850fe059ea2509df73ffa4c0f413215ae7a4a8fd1afe17d9edd6247fd4b',
    'CODE.BIN': 'b356aa04a0ba2f441b0f711b67d3458d82f1c89f774e2c8b7c5239d644ca360e',
}
RANGE_OFFSET = 0x605d2450 - BASE
RANGE_PAIRS = (0, 254, 252, 254, 251, 254, 253, 254, 254, 254, 255, 255)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_checked(path, digest):
    data = path.read_bytes()
    if sha(data) != digest:
        raise ValueError(f'{path.name} differs from the pinned Caduceus build')
    return data


def build(baseline, toolchain, out):
    raw = read_checked(baseline / 'E1479999.BIN', BASE_PACKAGE)
    card = {name: read_checked(baseline / name, digest) for name, digest in CARD_HASHES.items()}
    main = build_dial(baseline / 'main.bin', toolchain)
    if struct.unpack_from('<12H', main, RANGE_OFFSET) != RANGE_PAIRS:
        raise ValueError('Unexpected E147 Movie Picture Mode table')
    main[RANGE_OFFSET + 2] = 0
    write_verified_package(raw, card, main, out)


def write_verified_package(raw, card, main, out):
    stock_main, *rest = parse(raw)
    if stock_main['addr'] != 0x50000000 or sha(stock_main['dec']) != BASELINE:
        raise ValueError('The decoded image does not match the pinned package')
    # Rebuild the first component with the regular Caduceus container codec.
    hdr, trl = stock_main['hdr'], bytearray(stock_main['trl'])
    struct.pack_into('<I', trl, 28, 0)
    checksum = -(wordsum(hdr) + wordsum(main) + wordsum(trl)) & 0xffffffff
    struct.pack_into('<I', trl, 28, checksum)
    tail = raw[rest[0]['offset']:]
    package = hdr + encode(main) + trl + tail
    decoded, *rebuilt_rest = parse(package)
    if (len(package) != len(raw) or decoded['dec'] != main or
            not all(component['checksum_ok'] for component in (decoded, *rebuilt_rest)) or
            package[rebuilt_rest[0]['offset']:] != tail):
        raise ValueError('Movie package failed round-trip verification')

    files = {
        'main.bin': main,
        'DCOLYMP/E1479999.BIN': package,
        **{f'OM3MOD/{name}': data for name, data in card.items()},
    }
    out.mkdir()
    for name, data in files.items():
        path = out / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)
    (out / 'SHA256SUMS').write_text(''.join(f'{sha(data)}  {name}\n' for name, data in files.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path, help='pinned macOS arm64 Caduceus build directory')
    parser.add_argument('toolchain', type=Path, help='MN10300 binutils build directory')
    parser.add_argument('out', type=Path, help='fresh local output directory')
    args = parser.parse_args()
    build(args.baseline, args.toolchain.resolve(), args.out)


if __name__ == '__main__':
    main()
