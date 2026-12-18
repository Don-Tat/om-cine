#!/usr/bin/env python3
"""Photos and exports -> the small data files colour_model.py calculates from (data/*.json, patch colours only).

camera     fine-target RAW Data Edit copies: {file, steps and raw: {hue, sat, lum: 12 values},
           patches: [[target hue, row, r, g, b]]}
chart      the same for the 12-colour chart photos (sl_target.py: 12 bars, grey, white)
levels     the same for sl_target.py --levels photos: patches [[colour, chart saturation, r, g, b]], a row of bars each
lightroom  sl_target.py exports named BAND_AXIS_VALUE.png, with baseline.png: {band, axis, value, patches: [[r, g, b]]}.
           Exports of sl_target.py --levels go to data/lightroom_levels.json, the rows' patches one after another
The first camera or chart photo must have every colour setting at 0. Each copy's steps come from its own XMP. The raw
values they stood for come from the tables in firmware/src/editor.s, so collect with the tables the photos were taken with.

usage: collect_patches.py camera ZERO.jpg COPY.jpg ... | chart|levels ZERO.jpg COPY.jpg ... | lightroom EXPORT_DIR"""
import json, re, sys
from pathlib import Path
import numpy as np
from PIL import Image
from colour_model import AXES, DATA, raw_for
from sector_edges import NAMES
from sl_target import CELLS, LEVELS, MARGIN

XMP_BYTES = 400000
DIGITS = 5
XMP_NAME = {'hue': 'Hue', 'sat': 'Saturation', 'lum': 'Light'}
EXPORT = re.compile(r'(red|orange|yellow|green|aqua|blue|purple|magenta)_(hue|sat|lum)_([+-]?\d+)\.(?:png|tif)$')

BRIGHT = 0.12                 # a chart photo's column is a bar above this, a black gap below
ROWS = slice(3, 7)            # tenths of the height a bar is read in
NARROWEST = 0.01              # of the width or height: anything thinner is not a bar
ROW_FILLED = 0.3              # a photo's line is in a row of bars when this much of it is bright


def picture(path):
    return np.asarray(Image.open(path).convert('RGB'), float) / 255


def middle(arr, x0, x1, y0, y1):
    return rounded(np.median(arr[int(y0):int(y1), int(x0):int(x1)].reshape(-1, 3), axis=0))


def look_steps(path):
    xmp = open(path, 'rb').read(XMP_BYTES)
    out = {}
    for axis in AXES:
        m = re.search(rb'cad:%s="([^"]*)"' % XMP_NAME[axis].encode(), xmp)
        if not m:
            sys.exit(f'{path}: no Caduceus look in its XMP')
        out[axis] = [int(v) for v in m[1].split(b',')]
    return out


def rounded(rgb):
    return [round(float(v), DIGITS) for v in rgb]


def fine_patches(path):
    import measure
    measure.FINE = True
    return [[measure.layout(*k)[1], 'full' if measure.layout(*k)[0] == 0 else 'dark', *rounded(v)]
            for k, v in sorted(measure.patches(path).items())]


def find_rows(arr):
    """(y0, y1) of each row of bars, top to bottom."""
    h = arr.shape[0]
    on = (arr.max(axis=2) > BRIGHT).mean(axis=1) > ROW_FILLED
    edges = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0]))
    return [(a, b) for a, b in zip(edges[::2], edges[1::2]) if b - a > h * NARROWEST]


def find_bars(arr):
    """(x0, x1) of the chart's bars, left to right, also when the photo is tilted or off the middle."""
    h, w = arr.shape[:2]
    on = arr[h * ROWS.start // 10:h * ROWS.stop // 10].max(axis=2).mean(axis=0) > BRIGHT
    edges = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0]))
    bars = [(a, b) for a, b in zip(edges[::2], edges[1::2]) if b - a > w * NARROWEST]
    if len(bars) != CELLS:
        sys.exit(f'found {len(bars)} bars, expected {CELLS}: check the photo')
    return bars


def chart_patches(path):
    arr = picture(path)
    rows = find_rows(arr)
    if len(rows) not in (1, len(LEVELS)):
        sys.exit(f'{path}: found {len(rows)} rows of bars, expected 1 or {len(LEVELS)}')
    out = []
    for (y0, y1), label in zip(rows, ['full'] if len(rows) == 1 else LEVELS):
        row = arr[y0:y1]
        h = y1 - y0
        out += [[name, label, *middle(row, a + (b - a) // 4, b - (b - a) // 4, h * ROWS.start // 10, h * ROWS.stop // 10)]
                for name, (a, b) in zip(NAMES, find_bars(row))]
    return out


def photos(paths, read):
    out = []
    for p in paths:
        steps = look_steps(p)
        out.append({'file': Path(p).name, 'steps': steps, 'raw': {x: raw_for(x, steps[x]) for x in AXES},
                    'patches': read(p)})
    if any(v for x in AXES for v in out[0]['steps'][x]):
        sys.exit(f'{paths[0]}: the first photo must have every colour setting at 0')
    return out


def export_patches(arr, rows=1):
    """An export is the target itself, so its cells are where sl_target.py drew them. The middle half of each is read,
    row by row."""
    h, w = arr.shape[:2]
    m = int(w * MARGIN)
    cell, high = (w - 2 * m) / CELLS, (h - 2 * m) / rows
    return [middle(arr, m + i * cell + cell / 4, m + (i + 0.75) * cell, m + (r + 0.25) * high, m + (r + 0.75) * high)
            for r in range(rows) for i in range(CELLS)]


def lightroom(folder):
    base = picture(Path(folder) / 'baseline.png')
    rows = len(find_rows(base))
    if rows not in (1, len(LEVELS)):
        sys.exit(f'baseline.png: found {rows} rows of bars, expected 1 or {len(LEVELS)}')
    out = [{'band': None, 'patches': export_patches(base, rows), **({'levels': LEVELS} if rows > 1 else {})}]
    for p in sorted(Path(folder).iterdir()):
        m = EXPORT.match(p.name)
        if m:
            arr = picture(p)
            if arr.shape != base.shape:
                sys.exit(f'{p}: its size differs from the baseline')
            out.append({'band': m[1], 'axis': m[2], 'value': int(m[3]), 'patches': export_patches(arr, rows)})
    return out


def main():
    kind, args = sys.argv[1], sys.argv[2:]
    rows = {'camera': lambda: photos(args, fine_patches), 'chart': lambda: photos(args, chart_patches),
            'levels': lambda: photos(args, chart_patches),
            'lightroom': lambda: lightroom(args[0])}[kind]()
    if kind == 'lightroom' and 'levels' in rows[0]:
        kind = 'lightroom_levels'
    path = DATA / f'{kind}.json'
    path.write_text('[\n' + ',\n'.join(json.dumps(r) for r in rows) + '\n]\n')
    print(f'{path}: {len(rows)} pictures, {len(rows[0]["patches"])} patches each')


if __name__ == '__main__':
    main()
