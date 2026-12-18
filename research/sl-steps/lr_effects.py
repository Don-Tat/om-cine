#!/usr/bin/env python3
"""Lightroom's Clarity, vignette and grain closest to the camera's Glow, Clarity, Shading and Film Grain: the numbers in
webapp/src/presetexport.ts (LR_GLOW, LR_CLARITY, LR_SHADING, LR_GRAIN).

usage: lr_effects.py EXPORT_DIR      the plug-in's "effects" exports of one photo: effects-base.jpg, effects-clarity+20.jpg ...

Glow, Clarity and Shading of the camera are LookLab's preview put on effects-base.jpg. Film Grain is the noise measured on a
camera (GRAIN_CAMERA). Grain is read on the smooth parts of the photo, so it needs some."""
import subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps
from scipy.ndimage import gaussian_filter
from compare import WEBAPP
from photos import blocks

LUMA = np.array([.299, .587, .114], np.float32)
SHRINK = 4
CLARITY = (-100, -70, -40, -20, 20, 40, 70, 100)
VIGNETTE, MIDPOINTS, MIDPOINT_AMOUNT = (-60, -40, -20, 20, 40, 60), (0, 25, 75), -40
RINGS, RING = np.arange(.15, 1, .05), .05
GRAIN_CAMERA = 15.9                                       # Y noise of Film Grain 3, levels (calibration card 2, 2026-11-18)
GRAIN_GAIN = np.array([400, 650, 1024, 1280, 1536]) / 1024       # strengths 1..5 against 3 (preview.ts)
GRAIN_AMOUNTS, GRAIN_SIZES, GRAIN_SIZE_AMOUNT, GRAIN_BASE_SIZE = (15, 30, 50, 75), (10, 50), 50, 25


def rms(x):
    return float(np.sqrt(np.mean(np.square(x))))


def between(values, pictures, x):
    """The picture at slider value x, straight lines between the exports."""
    i = min(max(np.searchsorted(values, x) - 1, 0), len(values) - 2)
    f = (x - values[i]) / (values[i + 1] - values[i])
    return pictures[i] * (1 - f) + pictures[i + 1] * f


def camera(base):
    """{effect: the preview's picture} for the base picture."""
    h, w = base.shape[:2]
    with tempfile.TemporaryDirectory() as d:
        np.dstack([base.round(), np.full((h, w), 255)]).astype(np.uint8).tofile(f'{d}/in.rgba')
        subprocess.run(['node', 'scripts/looklab.mjs', 'effects', f'{d}/in.rgba', str(w), d], cwd=WEBAPP, check=True)
        return {p.stem: np.fromfile(p, np.uint8).reshape(h, w, 4)[..., :3].astype(np.float32)
                for p in Path(d).glob('*.rgba') if p.stem != 'in'}


def clarity(load, base, cam):
    values = sorted([0, *CLARITY])
    change = [(load(f'clarity{v:+d}') - base)[::2, ::2] if v else 0 * base[::2, ::2] for v in values]
    for effect in ('glow', 'clarity'):
        for n in range(1, 6):
            want = (cam[f'{effect}{n}'] - cam['zero'])[::2, ::2]
            left, x = min((rms(between(values, change, x) - want), x) for x in range(-100, 101, 2))
            print(f'{effect} {n}: Clarity {x:+d}, levels left {left:.2f} of {rms(want):.2f}')


def vignette(load, base, cam):
    h, w = base.shape[:2]
    y, x = np.mgrid[:h, :w]
    r = np.hypot(x - (w - 1) / 2, y - (h - 1) / 2) / np.hypot(w / 2, h / 2)
    y0 = base @ LUMA
    rings = [(r >= a) & (r < a + RING) for a in RINGS]
    area = np.array([k.sum() for k in rings])
    usable = (y0 > 30) & (y0 < 170)                       # away from the ends, where the ratio says nothing
    ratio = lambda a: np.array([np.median(np.log(np.maximum(a @ LUMA, 1) / y0)[k & usable]) for k in rings])
    values = sorted([0, *VIGNETTE])
    amount = [ratio(load(f'vignette{v:+d}')) if v else np.zeros(len(RINGS)) for v in values]
    mid = amount[values.index(MIDPOINT_AMOUNT)]
    points = sorted([50, *MIDPOINTS])
    shape = [np.clip(ratio(load(f'vignette-midpoint{m:+d}')) / np.minimum(mid, -.004), 0, 12) if m != 50 else np.ones(len(RINGS))
             for m in points]

    def model(a, m):
        end = values[0] if a < values[0] else values[-1] if a > values[-1] else a
        return between(values, amount, end) * a / (end or 1) * between(points, shape, m) if a else amount[0] * 0
    for n in (-5, -4, -3, -2, -1, 1, 2, 3, 4, 5):
        want = np.exp(ratio(cam[f'shading{n}']))
        error = lambda a, m: float(np.sqrt((area * (np.exp(model(a, m)) - want) ** 2).sum() / area.sum()))
        left, a, m = min((error(a, m), a, m) for a in (range(-80, 0, 2) if n < 0 else range(2, 82, 2)) for m in range(0, 76, 5))
        print(f'shading {n:+d}: amount {a:+d}, midpoint {m}, brightness ratio left {left:.3f} of {error(0, 50):.3f}')


def grain(folder):
    luma = lambda name: np.asarray(ImageOps.exif_transpose(Image.open(folder / f'effects-{name}.jpg')).convert('RGB')).astype(np.float32) @ LUMA
    base = luma('base')
    mean = gaussian_filter(base, 8)
    smooth = (gaussian_filter((base - mean) ** 2, 8) < 16) & (mean > 40) & (mean < 215)
    noise = lambda name: float((luma(name) - base)[smooth].std())
    a = np.array(GRAIN_AMOUNTS)
    per = {GRAIN_BASE_SIZE: float(a @ [noise(f'grain{x:+d}') for x in a] / (a @ a)),
           **{s: noise(f'grain-size{s:+d}') / GRAIN_SIZE_AMOUNT for s in GRAIN_SIZES}}
    for size, name in zip(sorted(per), ('fine', 'medium', 'coarse')):
        want = np.minimum(100, (GRAIN_CAMERA * GRAIN_GAIN / per[size]).round()).astype(int)
        print(f'grain {name}: size {size}, {per[size]:.3f} levels per amount, amounts for 1..5 {want.tolist()}')


def main(folder):
    load = lambda name: blocks(folder / f'effects-{name}.jpg', SHRINK)
    base = load('base')
    cam = camera(base)
    clarity(load, base, cam)
    vignette(load, base, cam)
    grain(folder)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]))
