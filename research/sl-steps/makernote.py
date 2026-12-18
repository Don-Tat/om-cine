#!/usr/bin/env python3
"""The settings the camera wrote in a photo's maker notes (JPEG or ORF).

usage: makernote.py PHOTO [PHOTO ...]        every tag that differs between the photos (one photo: every tag)
       makernote.py --wb LIKE.JPG IN.ORF OUT.ORF   a copy of a RAW with another photo's white balance gains, for when
                                                   RAW Data Edit developed with Auto and Lightroom has to start the same

Tags seen to matter, SUBDIR.TAG in hex:
  2020.0502  WB shift: A, G                  2040.0100  red, blue gain (256 = 1), WB shift included
  2020.0539  Saturation of the 12 colours    2040.0200  sensor to sRGB matrix / 256, 16-bit signed, Color Mix included
  2020.052e  tone: code, value, min, max"""
import struct, sys
from pathlib import Path

FORMAT = {1: 'B', 3: 'H', 4: 'I', 5: 'II', 6: 'b', 7: 's', 8: 'h', 9: 'i', 10: 'ii', 13: 'I'}      # TIFF types, 2 = text
EXIF, MAKER_NOTE, SUBDIRS = 0x8769, 0x927c, (0x2010, 0x2020, 0x2030, 0x2040, 0x2050)
HEADER = 16                              # 'OM SYSTEM', byte order, version: the first directory follows
MOST_TAGS, SHOWN = 400, 300
WB = '2040.0100'


def directory(data, base, at):
    """{tag: (offset in the file, values)}. Offsets inside are from base."""
    count = struct.unpack_from('<H', data, base + at)[0]
    out = {}
    for i in range(count if count <= MOST_TAGS else 0):
        p = base + at + 2 + 12 * i
        tag, kind, n = struct.unpack_from('<HHI', data, p)
        if kind == 2:
            fmt = f'<{n}s'
        elif kind in FORMAT:
            fmt = f'<{n}s' if kind == 7 else '<' + FORMAT[kind] * n
        else:
            continue
        where = p + 8 if struct.calcsize(fmt) <= 4 else base + struct.unpack_from('<I', data, p + 8)[0]
        if where + struct.calcsize(fmt) <= len(data):
            out[tag] = where, struct.unpack_from(fmt, data, where)
    return out


def read(path):
    """{'SUBDIR.TAG': (offset, values)} of the maker notes."""
    data = Path(path).read_bytes()
    base = data.find(b'Exif\0\0') + 6 if data[:2] == b'\xff\xd8' else 0
    main = directory(data, base, struct.unpack_from('<I', data, base + 4)[0])
    note = directory(data, base, main[EXIF][1][0])[MAKER_NOTE][0]
    top, out = directory(data, note, HEADER), {}
    for tag, (where, values) in top.items():
        if tag in SUBDIRS:
            out |= {f'{tag:04x}.{t:04x}': v for t, v in directory(data, note, struct.unpack_from('<I', data, pointer(data, note, tag))[0]).items()}
        else:
            out[f'{tag:04x}'] = where, values
    return out


def pointer(data, note, tag):
    """Where a subdirectory's offset is written."""
    for i in range(struct.unpack_from('<H', data, note + HEADER)[0]):
        p = note + HEADER + 2 + 12 * i
        if struct.unpack_from('<H', data, p)[0] == tag:
            return p + 8
    raise KeyError(tag)


def show(paths):
    photos = [{k: v for k, (_, v) in read(p).items()} for p in paths]
    for k in sorted(set().union(*photos)):
        values = [repr(p.get(k)) for p in photos]
        if len(paths) == 1 or len(set(values)) > 1:
            print(k, *(f'\n   {Path(p).stem} {v[:SHOWN]}' for p, v in zip(paths, values)))


def with_wb(like, source, out):
    gains, (at, old) = read(like)[WB][1], read(source)[WB]
    data = bytearray(Path(source).read_bytes())
    struct.pack_into('<2H', data, at, *gains[:2])
    Path(out).write_bytes(data)
    print(f'{out}: red, blue gain {old[:2]} -> {gains[:2]}')


if __name__ == '__main__':
    args = sys.argv[1:]
    if args[:1] == ['--wb'] and len(args) == 4:
        with_wb(*args[1:])
    elif args and args[0] != '--wb':
        show(args)
    else:
        sys.exit(__doc__)
