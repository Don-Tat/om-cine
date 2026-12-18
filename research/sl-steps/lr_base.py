#!/usr/bin/env python3
"""From Lightroom's Adobe Standard to the camera's own JPEG without a film: the correction under LookLab's Lightroom
profiles (webapp/src/data/lr_base.json).

usage: lr_base.py PAIRS.txt [--check]     each line: CAMERA.jpg<TAB>LIGHTROOM.jpg, same RAW, no film, full size
                                          (photos stay outside the repository). --check also leaves each photo out once.

The correction is a 9 x 9 x 9 table of changes, smooth where there are few colours. Each photo counts the same, and a
colour that fills much of a photo counts little more than a rare one."""
import json, sys
from pathlib import Path
import numpy as np, scipy.sparse as sp
from scipy.sparse.linalg import spsolve
from photos import blocks, de2000, even

OUT = Path(__file__).resolve().parents[2] / 'webapp/src/data/lr_base.json'
SIDE, SMOOTH, RIDGE = 9, 3e-5, 1e-5        # SMOOTH: the least left over on photos left out, of 1e-5 .. 1e-3
EVEN, CLIPPED, PER_COLOUR, CELL = 20, 253, 12, 10


def pairs(camera, lightroom):
    c, a = blocks(camera), blocks(lightroom)
    ok = even(c, EVEN) & even(a, EVEN) & (c.max(2) < CLIPPED) & (a.max(2) < CLIPPED)
    c, a = c[ok], a[ok]
    order = np.random.default_rng(0).permutation(len(a))
    cell = ((a // CELL).astype(int) @ [10000, 100, 1])[order]
    order, cell = order[np.argsort(cell, kind='stable')], np.sort(cell, kind='stable')
    first = np.r_[0, np.flatnonzero(np.diff(cell)) + 1]
    rank = np.arange(len(cell)) - np.repeat(first, np.diff(np.r_[first, len(cell)]))
    keep = order[rank < PER_COLOUR]
    return c[keep] / 255, a[keep] / 255


def basis(x):
    f = np.clip(x, 0, 1) * (SIDE - 1)
    i = np.minimum(f.astype(int), SIDE - 2)
    f = f - i
    col, val = [], []
    for k in range(8):
        b = [(k >> j) & 1 for j in (2, 1, 0)]
        val.append(np.prod([f[:, j] if b[j] else 1 - f[:, j] for j in range(3)], 0))
        col.append(((i[:, 0] + b[0]) * SIDE + i[:, 1] + b[1]) * SIDE + i[:, 2] + b[2])
    return sp.csr_matrix((np.concatenate(val), (np.tile(np.arange(len(x)), 8), np.concatenate(col))), (len(x), SIDE ** 3))


def smoothness():
    one, bend = sp.identity(SIDE), sp.diags([1, -2, 1], [0, 1, 2], (SIDE - 2, SIDE))
    step = sp.diags([-1, 1], [0, 1], (SIDE - 1, SIDE))
    parts = [(bend, one, one), (one, bend, one), (one, one, bend), (step, step, one), (one, step, step), (step, one, step)]
    return sum((q.T @ q) for q in (sp.kron(a, sp.kron(b, c)) for a, b, c in parts))


def fit(data):
    white = (np.ones((1, 3)), np.ones((1, 3)))             # white stays white
    data = [*data, white]
    a = sp.vstack([basis(x) / np.sqrt(len(x)) for _, x in data])
    b = np.vstack([(c - x) / np.sqrt(len(x)) for c, x in data])
    m = (a.T @ a + SMOOTH * smoothness() + RIDGE * sp.identity(SIDE ** 3)).tocsc()
    return np.stack([spsolve(m, a.T @ b[:, c]) for c in range(3)], 1)


def use(table, x):
    return np.clip(x + basis(x) @ table, 0, 1)


def main(argv):
    lines = [l.split('\t') for l in Path(argv[0]).read_text().splitlines() if l.strip()]
    data = [pairs(*l) for l in lines]
    table = fit(data)
    for i, (c, x) in enumerate(data):
        held = f', left out {de2000(use(fit(data[:i] + data[i + 1:]), x), c).mean():.2f}' if '--check' in argv else ''
        print(f'photo {i + 1}: {len(c)} colours, difference {de2000(x, c).mean():.2f}, corrected {de2000(use(table, x), c).mean():.2f}{held}')
    grey = np.repeat(np.linspace(0, 1, 11)[:, None], 3, 1)
    print('greys', (use(table, grey) * 255).round().astype(int).tolist())
    OUT.write_text(json.dumps({'note': "Adobe Standard to the camera's JPEG without a film: changes at 9 x 9 x 9 points, R slowest, B fastest. Made by research/sl-steps/lr_base.py; do not edit.",
                               'side': SIDE, 'change': np.round(table, 4).ravel().tolist()}, separators=(',', ':')) + '\n')


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
