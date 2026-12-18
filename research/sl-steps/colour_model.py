#!/usr/bin/env python3
"""Calculates what the camera's and Lightroom's colour sliders do to a colour, from measurements.

Everything comes from files in this repo: the stock areas (sector_edges.py), the step tables in firmware/src/editor.s
and the measured patch colours in data/*.json (collect_patches.py makes them from photos and exports).

  colour_model.py areas                                   each camera colour's area, peak and strength at +5
  colour_model.py camera hue.Magenta=5 sat.Violet=-2      what these camera steps do, by hue angle
  colour_model.py lightroom hue.orange=40 sat.red=-20     what these Lightroom sliders do, per chart colour
  colour_model.py export [OUT.json]                       the numbers LookLab uses (webapp/src/data/measured_colour.json)
  colour_model.py check                                   the model's error on the measured photos

LookLab turns films into Lightroom sliders and back with these numbers (webapp/src/camcolour.ts).

Axes and units: hue = turn in degrees of the angle in the JPEG's Cb / Cr plane, sat = change of the Cb / Cr chroma
(0.2 = 20 % more), lum = change in L* points.
Camera rule: a colour's effect is 0 at the ends of its area, full at its peak, straight lines between. The peak is
where two areas of the other ring meet.

Measured on all 12 colours, both directions (data/camera.json, the fine target; data/levels.json, sl_target.py --levels
at four colour strengths): each axis has one strength per raw unit for every colour, so the colours differ only by the
firmware's raw values. Hue turns a colour in proportion to its chroma up to HUE_FULL and fully above it: a pale colour
turns less. Saturation and Lightness do not depend on the chroma beyond Lightness's own factor. Assumed: that overlapping
colours and Lightroom bands add up; straight lines between Lightroom's 12 chart colours and 20-unit values."""
import functools, json, re, sys
from pathlib import Path
import numpy as np
from sector_edges import LENGTH, NAMES, SAT_GAIN, SAT_STEP, START, angle, deg, place

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.append(str(ROOT / 'research/hue-steps'))
DATA = HERE / 'data'
AXES = ('hue', 'sat', 'lum')
UNIT = {'hue': 'degrees', 'sat': 'x chroma', 'lum': 'L* points'}
DIGITS = {'hue': 1, 'sat': 2, 'lum': 1}
SLOTS = range(12)
MAX_STEP = 5                 # the camera's settings go -5..+5
TAB_ZERO, TAB_COLS = 7, 16   # hue_tab: step 0's column, halfwords per colour
LUM_COLS = 15                # hl_lut: lightness raw for steps -7..+7
BANDS = ['red', 'orange', 'yellow', 'green', 'aqua', 'blue', 'purple', 'magenta']
VALUES = [v for v in range(-100, 101, 20) if v]
LR_COLOURS = 12              # lightroom.json: the chart's colours come first, then grey and white
CLIPPED = 0.01               # a channel this close to 0 or 1 is cut off: its patch says nothing about strength
FITTED = ('camera', 'levels') # the photos the strengths are fitted to; data/chart.json checks them
HUE_FULL_GRID = np.arange(.05, .6, .001)   # the chroma from which Hue turns fully: searched here


def wrap(d):
    return (np.asarray(d) + 180) % 360 - 180


def chroma(rgb):
    r, g, b = rgb
    return float(np.hypot(-.1687 * r - .3313 * g + .5 * b, .5 * r - .4187 * g - .0813 * b))


def lstar(rgb):
    v = np.asarray(rgb, float)
    y = np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4) @ [.2126, .7152, .0722]
    return float(116 * np.cbrt(y) - 16 if y > .008856 else 903.3 * y)


CHANGE = {'hue': lambda a, b: float(wrap(angle(b) - angle(a))), 'sat': lambda a, b: chroma(b) / chroma(a) - 1,
          'lum': lambda a, b: lstar(b) - lstar(a)}


# --- the camera -------------------------------------------------------------------------------------------------------

@functools.lru_cache
def source_table(label, count):
    """The first count halfwords at a label in the firmware source."""
    vals = []
    for line in (ROOT / 'firmware/src/editor.s').read_text().split(f'\n{label}:', 1)[1].split('\n')[1:]:
        m = re.match(r'\s*\.hword\s+([-\d,\s]+)', line)
        if m:
            vals += [int(v) for v in m[1].split(',') if v.strip()]
        if len(vals) >= count:
            return vals[:count]
    raise ValueError(f'{label}: {len(vals)} values, want {count}')


def raw_value(axis, s, step):
    """What the firmware writes for UI colour s at this step."""
    if axis == 'hue':
        return source_table('hue_tab', 12 * TAB_COLS)[s * TAB_COLS + step + TAB_ZERO]
    if axis == 'lum':
        return source_table('hl_lut', LUM_COLS)[step + TAB_ZERO]
    return int(step * ((SAT_STEP[s][step < 0] * SAT_GAIN[s]) >> 8) / 5)


def raw_for(axis, steps):
    return [raw_value(axis, s, steps[s]) for s in SLOTS]


def peak_angle(s):
    """Where slot s acts most: the one start of an area of the other ring that lies inside area s."""
    inside = [deg(START[o]) for o in SLOTS if (o - s) % 2 and place(s, deg(START[o])) is not None]
    if len(inside) != 1:
        raise ValueError(f'{NAMES[s]}: {len(inside)} boundaries inside its area')
    return inside[0]


def weight(s, a, peak=None):
    """Slot s's share at angle a (0..1). peak: its place in the area, else the rule's."""
    t, p = place(s, a), place(s, peak_angle(s)) if peak is None else peak
    if t is None:
        return 0.0
    return t / p if t < p else (1 - t) / (1 - p)


def weights(angles, peak=None):
    return np.array([[weight(s, a, peak) for s in SLOTS] for a in angles])


@functools.lru_cache
def load(name):
    return json.loads((DATA / f'{name}.json').read_text())


def readings(name, axis):
    """(angle before, raw of the 12 slots, measured change, usable for strength, chroma before) per patch, copies of this
    axis only."""
    zero, *copies = load(name)
    base = {(p[0], p[1]): p[2:] for p in zero['patches']}
    out = []
    for c in copies:
        if any(v for x in AXES if x != axis for v in c['steps'][x]):
            continue
        for p in c['patches']:
            a, b = base[p[0], p[1]], p[2:]
            out.append((angle(a), c['raw'][axis], CHANGE[axis](a, b), CLIPPED < min(*a, *b) and max(*a, *b) < 1 - CLIPPED,
                        chroma(a)))
    return out


def ramp(axis, chroma, full=None):
    """The share of a slider's change a colour of this chroma gets: Hue's grows with the chroma up to HUE_FULL."""
    c = np.asarray(chroma, float)
    return np.minimum(1, c / (hue_full() if full is None else full)) if axis == 'hue' else np.ones_like(c)


@functools.lru_cache
@functools.lru_cache
def fit(axis, peak=None):
    """(strength, HUE_FULL) from the usable patches of the FITTED photos: one change per raw unit at a slot's peak."""
    rows = [r for name in FITTED for r in readings(name, axis) if r[3] and any(r[1])]
    a, raw, change, _, c = zip(*rows)
    total, change = (weights(a, peak) * np.array(raw)).sum(1), np.array(change)
    best = None
    for full in HUE_FULL_GRID if axis == 'hue' else [None]:
        x = total * ramp(axis, c, full)
        k = x @ change / (x @ x)
        err = float(np.sum((k * x - change) ** 2))
        if best is None or err < best[0]:
            best = err, k, full
    return best[1], best[2]


def strength(axis, peak=None):
    """Change per raw unit at each slot's peak, 12 x (raw above 0, raw below 0): the same for every colour."""
    return np.full((12, 2), fit(axis, peak)[0])


def hue_full():
    """The chroma from which Hue turns a colour fully."""
    return fit('hue')[1]


def ycc_luma(rgb):
    return float(np.dot(rgb, [.299, .587, .114]))


def luma_readings():
    """(axis, slots' summed raw, chroma before, change of Y) per unclipped patch of the FITTED photos. The camera keeps Y
    for Hue and Saturation; Lightness adds to it in proportion to raw x chroma."""
    out = []
    for name in FITTED:
        zero, *copies = load(name)
        base = {(p[0], p[1]): p[2:] for p in zero['patches']}
        out += luma_of(copies, base)
    return out


def luma_of(copies, base):
    """luma_readings for one data file's copies, against its photo with every setting at 0."""
    out = []
    for c in copies:
        axis = next(x for x in AXES if any(c['steps'][x]))
        for p in c['patches']:
            a, b = base[p[0], p[1]], p[2:]
            raw = float(weights([angle(a)])[0] @ np.array(c['raw'][axis]))
            if raw and min(*a, *b) > CLIPPED and max(*a, *b) < 1 - CLIPPED:
                out.append((axis, raw, chroma(a), ycc_luma(b) - ycc_luma(a)))
    return out


@functools.lru_cache
def light_strength():
    """Change of Y (0..1) per Lightness raw unit and chroma."""
    x, y = np.array([(raw * c, dy) for axis, raw, c, dy in luma_readings() if axis == 'lum']).T
    return float(x @ y / (x @ x))


def peak_change(axis, raw, peak=None):
    """The change at each slot's peak for raw values (last dimension: the 12 slots)."""
    raw, k = np.asarray(raw), strength(axis, peak)
    return raw * np.where(raw < 0, k[:, 1], k[:, 0])


def camera_change(axis, steps, angles, chroma=1.0):
    """What 12 camera steps do to colours at these hue angles and chroma (default: strong enough for the full change)."""
    return weights(angles) @ peak_change(axis, raw_for(axis, steps)) * ramp(axis, chroma)


def rms(x):
    return float(np.sqrt(np.mean(np.square(x))))


# --- Lightroom --------------------------------------------------------------------------------------------------------

@functools.lru_cache
def lightroom_points(slider_axis, axis):
    """(chart angles, {(band, value): change per chart colour}) sorted by angle, for one slider axis."""
    base, *exports = load('lightroom')
    before = base['patches'][:LR_COLOURS]
    a = np.array([angle(p) for p in before])
    order = np.argsort(a)
    return a[order], {(e['band'], e['value']): np.array([CHANGE[axis](p, q) for p, q in zip(before, e['patches'])])[order]
                      for e in exports if e['axis'] == slider_axis}


def lightroom_change(slider_axis, sliders, angles=None, axis=None):
    """What Lightroom sliders {band: value} of one axis do at these angles (None: at the chart's own colours)."""
    a, points = lightroom_points(slider_axis, axis or slider_axis)
    total = np.zeros(len(a))
    for band, value in sliders.items():
        known = {0: np.zeros(len(a)), **{v: c for (b, v), c in points.items() if b == band}}
        xs = sorted(known)
        if not xs[0] <= value <= xs[-1]:
            raise ValueError(f'{band} {value}: measured from {xs[0]} to {xs[-1]}')
        total += [np.interp(value, xs, col) for col in np.array([known[x] for x in xs]).T]
    return total if angles is None else np.interp(angles, a, total, period=360)


@functools.lru_cache
def slider_points():
    """(chart angles, {(slider axis, band, axis): change at 0 and VALUES x chart colours}), clipping taken out."""
    chart = load('lightroom')
    cut = {(e['band'], e['value']): np.array([min(p) <= CLIPPED for p in e['patches'][:LR_COLOURS]])
           for e in chart[1:] if e['axis'] == 'sat'}
    order = np.argsort([angle(p) for p in chart[0]['patches'][:LR_COLOURS]])
    out = {}
    for slider_axis in AXES:
        for axis in AXES:
            a, points = lightroom_points(slider_axis, axis)
            for band in BANDS:
                known = {0: np.zeros(len(a)), **{v: points[band, v].copy() for v in VALUES}}
                if slider_axis == 'sat':
                    for c in range(len(a)):        # a clipped patch hides the slider's strength: go on in a straight line
                        bad = [v for v in VALUES if v > 0 and cut[band, v][order][c]]
                        if bad:
                            last = max(bad[0] - 20, 20)
                            for v in bad:
                                known[v][c] = known[last][c] * v / last
                out[slider_axis, band, axis] = np.array([known[x] for x in sorted(known)])
    return a, out


LR_CHART_ROW = 2              # lightroom_levels.json: the row as strong as lightroom.json's chart (sl_target.py 0.75)
LR_FULL = {'hue': 3, 'sat': .1, 'lum': 2}     # a change smaller than this at the chart's strength is too small to scale
LR_STRONG = 60                # Lightroom values at least this far from 0 are compared


@functools.lru_cache
def lightroom_strength():
    """How much of each Lightroom slider's change a colour gets by its chroma, against the chart's colours (1): the rows'
    mean chroma and, per axis, the median over the chart's colours and the values from LR_STRONG on (unclipped)."""
    base, *exports = load('lightroom_levels')
    rows, cells = len(base['levels']), len(base['patches']) // len(base['levels'])
    shape = lambda e: np.array(e['patches']).reshape(rows, cells, 3)[:, :LR_COLOURS]
    before = shape(base)
    usable = lambda c: CLIPPED < min(c) and max(c) < 1 - CLIPPED
    out = {'chroma': [round(float(np.mean([chroma(c) for c in row])), 3) for row in before]}
    for axis in AXES:
        ratios = [[] for _ in range(rows)]
        for e in exports:
            if e['axis'] != axis or abs(e['value']) < LR_STRONG:
                continue
            after = shape(e)
            for c in range(LR_COLOURS):
                chart = CHANGE[axis](before[LR_CHART_ROW, c], after[LR_CHART_ROW, c])
                if abs(chart) < LR_FULL[axis] or not usable(after[LR_CHART_ROW, c]):
                    continue
                for r in range(rows):
                    if usable(after[r, c]):
                        ratios[r].append(CHANGE[axis](before[r, c], after[r, c]) / chart)
        out[axis] = [round(float(np.median(v)), 3) for v in ratios]
    return out


# --- command line -----------------------------------------------------------------------------------------------------

def parse(args, names, limit):
    out = {}
    for arg in args:
        m = re.fullmatch(r'(hue|sat|lum)\.([a-z-]+)=([+-]?\d+)', arg, re.I)
        name = m and {n.lower(): n for n in names}.get(m[2].lower())
        if not name or abs(int(m[3])) > limit:
            sys.exit(f'{arg}: want AXIS.NAME=VALUE, AXIS hue, sat or lum, NAME one of {", ".join(names)}, '
                     f'VALUE -{limit}..{limit}')
        out.setdefault(m[1].lower(), {})[name] = int(m[3])
    if not out:
        sys.exit(f'give at least one AXIS.NAME=VALUE (NAME: {", ".join(names)})')
    return out


def show_areas():
    print('slot colour          from     to   peak | at +5 on the peak: hue deg   sat x  lum L*')
    at5 = {x: peak_change(x, raw_for(x, [MAX_STEP] * 12)) for x in AXES}
    for s in SLOTS:
        print(f'{s:4} {NAMES[s]:13}{deg(START[s]):6.1f} {deg(START[s] + LENGTH[s]) % 360:6.1f} {peak_angle(s):6.1f} |'
              f'                  {at5["hue"][s]:+8.1f} {1 + at5["sat"][s]:7.2f} {at5["lum"][s]:+7.1f}')


def show_camera(want):
    grid = sorted(set(range(0, 360, 10)) | {round(peak_angle(s)) for s in SLOTS})
    for axis, named in want.items():
        print(f'{axis} ({UNIT[axis]})')
        for a, c in zip(grid, camera_change(axis, [named.get(n, 0) for n in NAMES], grid)):
            if round(abs(c), DIGITS[axis]):
                print(f'  angle {a:3}: {c:+.{DIGITS[axis]}f}')


def show_lightroom(want):
    for axis, sliders in want.items():
        a, _ = lightroom_points(axis, axis)
        cols = [lightroom_change(axis, sliders, axis=x) for x in AXES]
        print(f'{axis} sliders, at the chart colours:  angle  hue deg   sat x  lum L*')
        for ang, h, c, l in zip(a, *cols):
            print(f'{"":35}{ang:6.0f} {h:+8.1f} {1 + c:7.2f} {l:+7.1f}')


def export(path=ROOT / 'webapp/src/data/measured_colour.json'):
    """The camera's areas and change per step at each peak, and Lightroom's sliders, as LookLab reads them."""
    num = lambda v, axis: np.round(v, {'hue': 2, 'sat': 4, 'lum': 2}[axis]).tolist()
    every = range(-MAX_STEP, MAX_STEP + 1)
    flat = [[-1000 * k] * 12 for k in every]                 # firmware up to v0.41: 1000 raw a step for every colour
    a, tables = slider_points()
    data = {'note': 'Measured on the camera and in Lightroom Classic. Made by research/sl-steps/colour_model.py export; '
                    'do not edit. Axes: hue = degrees of the Cb / Cr angle, sat = change of the Cb / Cr chroma, '
                    'lum = L* points, light = change of Y (0..1) per chroma. step.hue is the turn of a colour of chroma hueFull or more; '
                    'a paler one turns in proportion to its chroma. '
                    'camera.light (wb_shift.py): the curve from JPEG values to light, the matrix from the sensor to light, a WB step. '
                    'lightroom.strength: the share of a slider\'s change at each chroma, 1 at the chart\'s colours.',
            'camera': {'from': [round(deg(START[s]), 2) for s in SLOTS], 'length': [round(deg(LENGTH[s]), 2) for s in SLOTS],
                       'peak': [round(peak_angle(s), 2) for s in SLOTS],
                       'step': {**{x: [num(peak_change(x, raw_for(x, [k] * 12)), x) for k in every] for x in ('hue', 'sat')},
                                'light': [round(light_strength() * raw_value('lum', 0, k), 4) for k in every],
                                'hueFlat': [num(peak_change('hue', f), 'hue') for f in flat]},
                       'hueFull': round(hue_full(), 3),
                       'light': json.loads((DATA / 'wb_light.json').read_text())},
            'lightroom': {'angle': np.round(a, 2).tolist(), 'values': sorted([0, *VALUES]), 'strength': lightroom_strength(),
                          'sliders': {x: [{y: [num(row, y) for row in tables[x, b, y]] for y in AXES} for b in BANDS] for x in AXES}}}
    Path(path).write_text(json.dumps(data, separators=(',', ':')) + '\n')


def errors(name, axis, peak=None):
    """(model minus photo, measured change) for every usable reading."""
    rows = [r for r in readings(name, axis) if any(r[1]) and r[3]]
    a, raw, change, _, c = zip(*rows)
    return (weights(a, peak) * peak_change(axis, raw, peak)).sum(1) * ramp(axis, c) - change, np.array(change)


def show_check():
    for name, axis, note in [(n, x, 'fitted') for x in AXES for n in FITTED] + [('chart', 'hue', 'not used in the fit')]:
        err, change = errors(name, axis)
        mid, _ = errors(name, axis, .5)
        print(f'{axis} on {name}.json ({note}): {len(err)} readings, change up to {np.abs(change).max():.2f}, error '
              f'{rms(err):.2f} RMS, {np.abs(err).max():.2f} at worst {UNIT[axis]} (peak mid-area instead: {rms(mid):.2f})')


def main():
    cmd, args = (sys.argv[1:2] or [''])[0], sys.argv[2:]
    if cmd == 'areas':
        show_areas()
    elif cmd == 'camera':
        show_camera(parse(args, NAMES, MAX_STEP))
    elif cmd == 'lightroom':
        show_lightroom(parse(args, BANDS, 100))
    elif cmd == 'export' and len(args) < 2:
        export(*args)
    elif cmd == 'check':
        show_check()
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
