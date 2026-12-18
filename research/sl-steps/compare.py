#!/usr/bin/env python3
"""Colour difference (CIEDE2000) between developments of one RAW, over even, not too dark areas, and by hue.

usage: compare.py WANTED.jpg GOT.jpg [--film NAME [RECIPES.json] | --preset FILE.xmp]
  WANTED GOT               as they are: the camera's film JPEG against Lightroom's export of it
  --film NAME              GOT is the picture without a film: LookLab's camera model puts the film on first
  --preset FILE.xmp        GOT is Lightroom's export without a preset: LookLab's reading of the preset goes on first"""
import subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from photos import blocks, de2000, even, lab

WEBAPP = Path(__file__).resolve().parents[2] / 'webapp'
EVEN, DARK = 20, 40                      # levels


def looklab(command, what, rgb, *more):
    with tempfile.TemporaryDirectory() as d:
        src, out = Path(d) / 'in', Path(d) / 'out'
        rgb.astype(np.float32).tofile(src)
        subprocess.run(['node', 'scripts/looklab.mjs', command, what, src, out, *more], cwd=WEBAPP, check=True)
        return np.fromfile(out, np.float32).reshape(-1, 3)


def main(wanted, got, how='', what='', *more):
    a, b = blocks(wanted), blocks(got)
    ok = even(a, EVEN) & even(b, EVEN) & (b.max(2) > DARK)
    want, start = a[ok] / 255, b[ok] / 255
    path = lambda p: str(Path(p).resolve())
    if how:
        have = looklab(how[2:], what if how == '--film' else path(what), start, *map(path, more))
        print(f'before: {de2000(start, want).mean():.2f}')
    else:
        have = start
    d, (_, x, y) = de2000(have, want), lab(start).T
    hue = np.degrees(np.arctan2(y, x)) % 360
    print(f'difference: mean {d.mean():.2f}, 95 of 100 below {np.percentile(d, 95):.2f}, {len(d)} areas')
    for h in range(0, 360, 30):
        on = abs((hue - h + 180) % 360 - 180) < 15
        if on.any():
            print(f'  Lab hue {h:3}: {d[on].mean():.1f}')


if __name__ == '__main__':
    if len(sys.argv) < 3 or len(sys.argv) > 3 and (sys.argv[3] not in ('--film', '--preset') or len(sys.argv) < 5):
        sys.exit(__doc__)
    main(*sys.argv[1:])
