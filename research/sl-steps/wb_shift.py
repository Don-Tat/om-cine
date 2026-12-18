#!/usr/bin/env python3
"""The camera's WB shift, measured: how the sensor's light becomes JPEG values (data/wb_light.json, which colour_model.py
export hands to LookLab).

usage: wb_shift.py PHOTO_DIR ZERO A+5 A-5 G+5 G-5 [MIX_ZERO MIX_BLUE_SAT-4 MIX_BLUE_HUE-4]
  names of five JPEGs of one RAW of a colour chart (photos stay outside); with three more of another RAW (no film, Color
  Mix Blue Saturation -4, Color Mix Blue Hue -4) the curve also fits Color Mix, which is mixMatrix in light

The rule: JPEG values -> light (one curve for R, G and B) -> back through the camera's colour matrix to the sensor's
R, G, B -> red and blue gains -> the matrix -> the curve. The matrix and the gains are in the maker notes of those
JPEGs (ImageProcessing 0x0200 and 0x0100): a step is 2 % of red and blue, red + blue - for A, both - for G. Only the
curve is fitted here."""
import json, sys
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import least_squares
from photos import blocks, even

OUT = Path(__file__).resolve().parent / 'data' / 'wb_light.json'
MATRIX = np.array([[374, -92, -26], [-38, 344, -50], [4, -52, 304]]) / 256
STEP = 0.02
SHIFTS = [(5, 0), (-5, 0), (0, 5), (0, -5)]
MIXES = [[0, 0, 0, 0, 0, -4], [0, 0, 0, 0, -4, 0]]   # Color Mix as webapp/src/curves.ts: hue, saturation of R, G, B
MIX_UNIT = 8
KNOTS = np.array([0, .08, .16, .25, .35, .45, .55, .65, .75, .85, .93, 1])
EVEN, THIN = 14, 18                    # levels a block may differ from its neighbours; every n-th is used
DARK, LOW, HIGH = 40, 4, 250           # levels: too dark to say anything, and cut off at either end
SMOOTH = 60
POINTS = 129


def gains(ab, gm):
    return np.array([1 + STEP * (ab - gm), 1, 1 - STEP * (ab + gm)])


def mix_matrix(v):
    """webapp/src/curves.ts mixMatrix."""
    m = np.zeros((3, 3))
    for j in range(3):
        m[(j + 1) % 3][j] = MIX_UNIT * (v[2 * j] - v[2 * j + 1])
        m[(j + 2) % 3][j] = MIX_UNIT * (-v[2 * j] - v[2 * j + 1])
    for i in range(3):
        m[i][i] = 256 - m[i][(i + 1) % 3] - m[i][(i + 2) % 3]
    return m / 256


def light(p):
    y = np.concatenate([[0], np.cumsum(np.exp(p))])
    return PchipInterpolator(KNOTS, y / y[-1])


def develop(curve, rgb, m):
    x = np.linspace(0, 1, 2049)
    y = curve(x)
    return np.interp(np.clip(np.interp(rgb, x, y) @ m.T, 0, 1), y, x)


def shift(curve, rgb, gain):
    return develop(curve, rgb, MATRIX @ np.diag(gain) @ np.linalg.inv(MATRIX))


def colours(folder, names):
    photos = [blocks(Path(folder) / f'{n}.JPG') for n in names]
    ok = photos[0].max(2) > DARK
    for a in photos:
        ok &= (a.max(2) < HIGH) & (a.min(2) > LOW) & even(a, EVEN)
    return [a[ok][::THIN] / 255 for a in photos]


def main(folder, names):
    zero, *shifted = colours(folder, names[:5])
    mixed = colours(folder, names[5:]) if names[5:] else [np.zeros((0, 3))]
    start = np.log(np.diff(np.where(KNOTS <= .04045, KNOTS / 12.92, ((KNOTS + .055) / 1.055) ** 2.4)))
    left = lambda p: ([(shift(light(p), zero, gains(*s)) - t) * 255 for s, t in zip(SHIFTS, shifted)]
                      + [(develop(light(p), mixed[0], mix_matrix(v)) - t) * 255 for v, t in zip(MIXES, mixed[1:])])
    resid = lambda p: np.concatenate([*(e.ravel() for e in left(p)), np.diff(p - start) * SMOOTH])
    fit = least_squares(resid, start)
    print(len(zero) + len(mixed[0]), 'colours; RMS levels per photo:', *(f'{np.sqrt((e ** 2).mean()):.2f}' for e in left(fit.x)))
    curve = np.round(light(fit.x)(np.linspace(0, 1, POINTS)), 5).tolist()
    OUT.write_text(json.dumps({'wbStep': STEP, 'matrix': MATRIX.round(6).tolist(), 'curve': curve}) + '\n')


if __name__ == '__main__':
    if len(sys.argv) not in (7, 10):
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2:])
