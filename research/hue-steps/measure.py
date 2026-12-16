#!/usr/bin/env python3
"""#172: measure the hue target photos (hue_target.py shown full screen, photographed with one colour's Hue changed per
shot). Finds the target's patches in each JPEG, reads each one's colour (median of its middle), and prints the hue
change against the plain shot per patch, in LookLab's hue degrees (the angle in the JPEG's Cb / Cr plane) and Lab.
Each photo's Hue settings come from its own XMP (the camera writes the look in, #115; needs exiftool).

usage: measure.py PHOTO_DIR [--fine] [--json OUT.json]   (photos stay outside the repo; --fine: hue_target.py --fine)"""
import argparse, json, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

SECTORS = ['Yellow', 'Orange', 'Orange-red', 'Red', 'Magenta', 'Violet', 'Blue', 'Blue-cyan', 'Cyan', 'Green-cyan',
           'Green', 'Yellow-green']
ROWDEF = [(1.0, 1.0), (0.5, 1.0), (1.0, 0.6)]     # hue_target.py's colour rows: (saturation, value)


def xmp_hue(path):
    out = subprocess.run(['exiftool', '-s3', '-XMP:Hue', str(path)], capture_output=True, text=True).stdout.strip()
    return [int(v) for v in out.split(',')] if out else None


FINE = False


def layout(r, c):
    """(kind, target hue) of grid patch (r, c): kind 0 full colour, 1 half saturation, 2 darker, 3 grey."""
    if FINE:
        return (0 if r % 2 == 0 else 2), (r // 2 * 12 + c) * 7.5
    return r % 4, (r // 4 * 12 + c) * 15


def patches(path, scale=4):
    """{(row, col): rgb 0..1} for the target's 8 x 12 grid (row 3 / 7 greys), found as bright squares on black."""
    full = np.asarray(Image.open(path).convert('RGB'), float) / 255
    small = full[::scale, ::scale]
    mask = small.max(2) > 0.12
    lab, n = ndimage.label(mask)
    objs = ndimage.find_objects(lab)
    boxes = []
    for i, sl in enumerate(objs):
        h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        area = (lab[sl] == i + 1).sum()
        if h > 8 and w > 8 and 0.7 < w / h < 1.4 and area > 0.85 * h * w:
            boxes.append((sl[0].start, sl[0].stop, sl[1].start, sl[1].stop, h * w))
    med = np.median([b[4] for b in boxes])
    boxes = [b for b in boxes if 0.6 * med < b[4] < 1.6 * med]
    cy = np.array([(b[0] + b[1]) / 2 for b in boxes]); cx = np.array([(b[2] + b[3]) / 2 for b in boxes])
    # rows / cols: group the centres (the target is close to square-on; allow a little tilt via a fitted line)
    order = np.argsort(cy)
    rows, cur = [], [order[0]]
    step = np.sqrt(med)
    for k in order[1:]:
        if cy[k] - np.mean(cy[cur]) > 0.7 * step:
            rows.append(cur); cur = [k]
        else:
            cur.append(k)
    rows.append(cur)
    out = {}
    if len(rows) != 8:
        raise SystemExit(f'{path.name}: {len(rows)} rows of patches found, want 8')
    xs = sorted(cx[k] for k in rows[0])        # row 0 has all 12
    if len(xs) != 12:
        raise SystemExit(f'{path.name}: {len(xs)} patches in row 0, want 12')
    pitch = (xs[-1] - xs[0]) / 11
    for r, ks in enumerate(rows):
        x0 = min(cx[k] for k in rows[0]) if r < 4 else min(cx[k] for k in rows[4])
        for k in ks:
            c = int(round((cx[k] - x0) / pitch))
            if r in (3, 7) and not FINE:          # the grey rows may miss their darkest patches: place by row 0 / 4
                c = int(round((cx[k] - min(cx[j] for j in rows[0 if r == 3 else 4])) / pitch))
            y0, y1, x0b, x1b = boxes[k][:4]
            hy, hx = (y1 - y0) // 4, (x1b - x0b) // 4
            reg = full[(y0 + hy) * scale:(y1 - hy) * scale, (x0b + hx) * scale:(x1b - hx) * scale]
            out[(r, c)] = np.median(reg.reshape(-1, 3), 0)
    return out


def ycc_angle(rgb):
    r, g, b = rgb
    cb = -0.168736 * r - 0.331264 * g + 0.5 * b; cr = 0.5 * r - 0.418688 * g - 0.081312 * b
    return np.degrees(np.arctan2(cr, cb)) % 360, np.hypot(cb, cr)


def lab(rgb):
    x = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    X, Y, Z = M @ x / np.array([0.95047, 1, 1.08883])
    f = lambda t: np.where(t > 0.008856, np.cbrt(t), 7.787 * t + 16 / 116)
    L, a, b = 116 * f(Y) - 16, 500 * (f(X) - f(Y)), 200 * (f(Y) - f(Z))
    return L, np.hypot(a, b), np.degrees(np.arctan2(b, a)) % 360


def dang(a, b):
    return (b - a + 180) % 360 - 180


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('photos', type=Path)
    ap.add_argument('--json', type=Path)
    ap.add_argument('--fine', action='store_true')
    a = ap.parse_args()
    global FINE
    FINE = a.fine
    shots = []
    for p in sorted(a.photos.glob('*.JPG')):
        h = xmp_hue(p)
        if h is None:
            continue
        try:
            shots.append((p, h, patches(p)))
        except SystemExit as e:                    # a blurred or moved shot: say so and go on
            print(f'skipped: {e}')
    plain = [s for s in shots if not any(s[1])]
    if not plain:
        sys.exit('no plain shot (every Hue 0)')
    res = []
    for i, (p, h, pt) in enumerate(shots):
        if not any(h):
            continue
        base = min(plain, key=lambda s: abs(shots.index(s) - i))[2]     # the nearest plain shot (drift)
        rows = []
        for (r, c), rgb in sorted(pt.items()):
            kind, th = layout(r, c)
            if kind == 3 or (r, c) not in base:
                continue
            a0, c0 = ycc_angle(base[(r, c)]); a1, c1 = ycc_angle(rgb)
            L0, C0, H0 = lab(base[(r, c)]); L1, C1, H1 = lab(rgb)
            rows.append(dict(row=r, col=c, kind=kind, target_hue=th, ycc0=float(a0), dycc=float(dang(a0, a1)),
                             chroma0=float(c0), lab_h0=float(H0), dlab_h=float(dang(H0, H1)), dC=float(C1 - C0),
                             dL=float(L1 - L0)))
        res.append(dict(photo=p.name, hue=h, patches=rows))
        k = [i for i, v in enumerate(h) if v]
        name = SECTORS[k[0]] if len(k) == 1 else 'all'
        big = max(rows, key=lambda d: abs(d['dycc']) if d['kind'] in (0, 2) else 0)
        print(f'{p.name} {name:12} {h[k[0]]:+d}: largest turn {big["dycc"]:+6.1f} deg (LookLab) at a patch of hue '
              f'{big["ycc0"]:5.1f} (target {big["target_hue"]:5.1f}, {"full" if big["kind"] == 0 else "dark"}), Lab {big["dlab_h"]:+6.1f}')
    if a.json:
        a.json.write_text(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
