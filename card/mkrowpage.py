#!/usr/bin/env python3
"""The Halation and Film Grain pages (feature/menu-order): one row each in Picture Mode, both values at once.

The page is the guide picture (680 x 120 at y 464, mkhbar.PW / PH) on the colour wheel screen, as the Split toning
row's bar, with the camera's wheel and its dial labels hidden. Top to bottom: the title and a white note (neither
effect shows in live view), then two bars: Strength (the rear dial) and Radius or Size (the front dial). Each bar: the
dial's sign, its name and value, and a slider drawn in the camera's slider style (our own drawing): - and + at the
ends, a black line with a dot at each step, a white dot above the value as built, a lime knob on the value. Lower values
always on the left.

Values: Halation Strength 0..5, Radius 1 Tight, 2 Medium, 3 Wide; Film Grain Strength 0..5, Size 1 Fine, 2 Medium,
3 Coarse.

Each row of the picture is made of parts (rowpages.s pg_join does what stream() does): a title row (680 px) per page,
or a bar row: its label part (PG_LW: margin, sign, name and value), its scale part (PG_SW) and a clear part to the
picture's width. The scale is cut into one part per step (SW / n wide), each with and without the knob. The parts are
stored once each in a pool of 9-bit tokens (as card/mkbars.py) with their own colour map; the knob's lime is palette
62's spare entry 108 (mkhbar.SLOT0), written at each draw (pg_pal).

usage: mkrowpage.py OUT.inc [--preview PNG]"""
import argparse
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from mkguides import raster, BOLD
from mkhbar import SLOT0, SHOW, PW, PH, GHDR, row_tokens, pack

TH, BH = 52, 34                       # the title band's rows (clear), each bar's rows (TH + 2 BH = PH)
LW, SW = 270, 386                     # a bar row's label (name, value, filler) and its scale (cells); the rest is clear
NW, DW = 222, 40                      # the label's name part (margin, sign, name) and value part ("5", "-5", "±0")
TITLE_CAP, NOTE_CAP, NAME_CAP = 32, 24, 22   # letter heights (camera tests 1, 2: 21 / 13 / 16, then 17 / 21 too small; the title
                                             # 32: with its ascenders 34 rows, as the camera's "Sharpness" (om-emu))
LEGEND_CAP = 17                       # the slider's end names under it (Glow / Clarity)
TITLE_BASE, NAME_BASE = 34, 27      # the title's baseline 12 rows over the camera's band (y 510, row 46 of the page at
                                    # y 464; its descenders 5 over it), as the camera's own slider titles
X0 = 24                               # the label part's margin (the block centred under the screen's middle)
SIGN = (X0, X0 + 34)                      # the dial sign's columns
NAME_X = X0 + 44
NOTE = 'not shown live'
NOTE_R = 4                            # the note's right margin: its outline flush with the box's right edge
GROUND = 0                            # clear: the bars lie on the camera's own slider band (rgbcurves.inc, the frame's
                                      # picture on the row pages)
LINE_Y = 19                           # the slider's line (2 rows from here up), dots and knob centred on it
EDGE = 17                             # the scale's - and + parts, each side of the steps' cells
KNOB, STEP_R, DEF_R = 10, 2.5, 3      # radii: the knob, a step's dot, the dot above the value as built
DEF_Y = LINE_Y - 15                   # the value-as-built dot's centre row
LIME = 0xffd4ec00                     # the knob (the camera's slider knob colour, matched by eye)
OLIVE = 0xff6e8501                    # the selected word's box (the camera's own Off / On row, om-emu: 110, 133, 1)
LINE = 7                              # palette 62: 0xff000000, black as the camera's own slider line
NPAL = 2                              # entries 108 (knob), 109 (selected word's box), the same on every page
WORD_PAD, WORD_ROWS = 24, (1, 33)     # the selected word's box: columns past the word each side, rows
# the value parts: 0..5, -5..+5, blank
DIGITS = [str(v) for v in range(6)] + [('\u00b10' if v == 0 else f'{v:+d}') for v in range(-5, 6)] + ['']
DG_S, DG_BLANK = 6, len(DIGITS) - 1
# a bar: (name, front dial?, kind, steps (slider: count; words: the words), the value as built (slider step), the value
# part's first entry in DIGITS (None: blank), which value it shows (0 the rear dial's, 1 the front dial's)).
# kind 'legend': one full-width picture under the bar above (its ends named).
PAGES = (
    ('Halation', NOTE, (('Strength', False, 'slider', 6, 0, 0, 0), ('Radius', True, 'slider', 3, 1, 1, 1))),
    ('Film Grain', NOTE, (('Strength', False, 'slider', 6, 0, 0, 0), ('Size', True, 'slider', 3, 1, 1, 1))),
    # Noise Filter on the front dial: written by SetValue from the dial's own event (as ed_l / ed_r), never inside the
    # rear dial's write (tn_set, itself inside a SetValue)
    ('Corrections', None, (('Noise Filter', True, 'words', ('Off', 'Low', 'Std', 'High'), None, None, 1),
                           ('Vignette', False, 'words', ('Off', 'On'), None, None, 0))),
    ('Glow / Clarity', '* ' + NOTE, (('Amount', False, 'slider', 11, 5, DG_S, 0),
                                      ('legend', None, 'legend', ('Clarity *', 'Glow'), None, None, None))),
)
NP = len(PAGES)
assert TH + 2 * BH == PH and LINE_Y + KNOB + 2 <= BH and DEF_Y - DEF_R >= 0


def sets():
    """the distinct cell sets: (kind, steps, the value as built) in first-use order"""
    out = []
    for _, _, bars in PAGES:
        for b in bars:
            if b[2] != 'legend' and (b[2], b[3], b[4]) not in out: out.append((b[2], b[3], b[4]))
    return out


def names():
    out = []
    for _, _, bars in PAGES:
        for b in bars:
            if b[2] != 'legend' and (b[0], b[1]) not in out: out.append((b[0], b[1]))
    return out


def edge(fillm, soft=None):
    """a white fill in a 2-px dark outline, its soft edge pixels light grey: mkguides.edge without the outer rings,
    so the bigger letters fit HB_BUF (camera test 1)"""
    e = ndimage.distance_transform_edt(~fillm)
    out = np.zeros(fillm.shape, dtype=np.uint8)
    out[(e > 0) & (e <= 2.0)] = 7
    if soft is not None: out[(e > 0) & (e <= 1.0) & soft] = 11
    out[fillm] = 10
    return out


def pal(p):
    """page p's colours (ARGB) of entries 108..: the knob's lime, the selected word's olive (every page the same)"""
    return [LIME, OLIVE]


def text(word, cap, bold=False):
    paths = BOLD if bold else None
    kw = {'paths': paths} if bold else {}
    for fs in range(8, 60):
        r = np.nonzero((raster('H', fs, 1.0, **kw) > 128).any(axis=1))[0]
        if r.max() - r.min() + 1 >= cap: break
    a = raster(word, fs, 1.0, **kw)
    base = np.nonzero((raster('H', fs, 1.0, **kw) > 128).any(axis=1))[0].max()
    return a, base


def put_text(out, word, cap, x, base_row, bold=False, flat=False):
    """word with its baseline on base_row from column x, the camera's outline style -> its width"""
    a, base = text(word, cap, bold)
    m = np.zeros(out.shape, dtype=bool); s = np.zeros(out.shape, dtype=bool)
    y0 = base_row - base
    h, w = a.shape
    ys, xs = slice(max(0, y0), min(out.shape[0], y0 + h)), slice(x, x + w)
    sub = a[ys.start - y0:ys.stop - y0]
    m[ys, xs] = sub > 128; s[ys, xs] = (sub > 40) & (sub <= 128)
    e = edge(m, s & ~m)
    if flat:
        e[e == 11] = 10                                         # soft edge white too: one colour, longer runs
    out[e != 0] = e[e != 0]
    return w


def sign(out, front):
    """the dial's sign: a toothed arc band, its teeth up (front dial) or down (rear dial)"""
    S = 4
    w, h = SIGN[1] - SIGN[0], 20
    im = Image.new('L', (w * S, h * S), 0); d = ImageDraw.Draw(im)
    cx, ro, ri = w * S / 2, 11 * S, 6 * S
    cy = (h - 3) * S if front else 3 * S
    a0, a1 = (195, 345) if front else (15, 165)
    d.pieslice((cx - ro, cy - ro, cx + ro, cy + ro), a0, a1, fill=255)
    for t in range(5):
        ang = np.radians(a0 + (a1 - a0) * (t + 0.5) / 5)
        tx, ty = cx + (ro + 1.5 * S) * np.cos(ang), cy + (ro + 1.5 * S) * np.sin(ang)
        d.ellipse((tx - 2.5 * S, ty - 2.5 * S, tx + 2.5 * S, ty + 2.5 * S), fill=255)
    d.ellipse((cx - ri, cy - ri, cx + ri, cy + ri), fill=0)
    m = np.array(im.resize((w, h), Image.LANCZOS)) > 100
    y0 = (BH - h) // 2
    reg = np.zeros(out.shape, dtype=bool); reg[y0:y0 + h, SIGN[0]:SIGN[1]] = m
    e = edge(reg)
    put = e != 0
    out[put] = e[put]


def name_part(name, front):
    """NW x BH: the dial's sign and the name"""
    out = np.full((BH, NW), GROUND, dtype=np.uint8)
    sign(out, front)
    w = put_text(out, name, NAME_CAP, NAME_X, NAME_BASE)
    assert NAME_X + w + 6 <= NW, name
    return out


def digit_part(v):
    """DW x BH: the value ("" blank)"""
    out = np.full((BH, DW), GROUND, dtype=np.uint8)
    if v:
        a, _ = text(v, NAME_CAP)
        put_text(out, v, NAME_CAP, (DW - a.shape[1]) // 2, NAME_BASE)
    return out


def disc(shape, cx, cy, r):
    """a disc's pixels (centre and radius in pixels, 4 x supersampled)"""
    S = 4
    im = Image.new('L', (shape[1] * S, shape[0] * S), 0)
    ImageDraw.Draw(im).ellipse(((cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S), fill=255)
    return np.array(im.resize((shape[1], shape[0]), Image.LANCZOS)) > 127


def scale(n, knob, dflt):
    """the whole n-step slider (SW x BH): - , n cells of cw with a step at each one's centre (so the knob stays in its
    own cell), + ; the knob on step knob (None: no knob), the as-built dot over step dflt"""
    cw = (SW - 2 * EDGE) // n
    out = np.full((BH, SW), GROUND, dtype=np.uint8)
    xs = [EDGE + cw * i + cw / 2 - 0.5 for i in range(n)]
    out[LINE_Y - 1:LINE_Y + 1, 20:EDGE + n * cw - 3] = LINE           # from - to +, as the camera's own slider
    for x in xs:
        out[disc(out.shape, x, LINE_Y - 0.5, STEP_R)] = LINE
    sym = np.zeros(out.shape, dtype=bool)
    e2 = EDGE + n * cw                                         # the + part's first column
    sym[LINE_Y - 1:LINE_Y + 1, 1:15] = True                    # -
    sym[LINE_Y - 1:LINE_Y + 1, e2 + 2:e2 + 16] = True          # +
    sym[LINE_Y - 7:LINE_Y + 7, e2 + 8:e2 + 10] = True
    d = disc(out.shape, xs[dflt], DEF_Y, DEF_R)
    e = edge(sym | d)
    out[e != 0] = e[e != 0]
    if knob is not None:
        out[disc(out.shape, xs[knob], LINE_Y - 0.5, KNOB + 1.5)] = 7
        out[disc(out.shape, xs[knob], LINE_Y - 0.5, KNOB)] = SLOT0
    return out


def plain(out, word, cap, x, base_row, colour=10):
    """word in one colour, no outline (the camera's Off / On row), its soft edge grey -> its ink's width"""
    if not word:
        return 0
    a, base = text(word, cap)
    ink = np.nonzero((a > 40).any(axis=0))[0]
    a = a[:, ink[0]:ink[-1] + 1]
    y0 = base_row - base
    h, w = a.shape
    reg = out[max(0, y0):y0 + h, x:x + w]
    sub = a[max(0, -y0):max(0, -y0) + reg.shape[0], :reg.shape[1]]
    reg[sub > 128] = colour
    if colour == 10: reg[(sub > 60) & (sub <= 128)] = 11
    return w


def word_part(word, sel, cw):
    """cw x BH: a word's cell (Off / On, Off / Low / Std / High), the word centred, on the camera's olive box when selected"""
    out = np.full((BH, cw), GROUND, dtype=np.uint8)
    a, _ = text(word, NAME_CAP)
    ink = np.nonzero((a > 40).any(axis=0))[0]
    w = ink[-1] - ink[0] + 1
    x = (cw - w) // 2
    if sel:
        pad = min(WORD_PAD, x, cw - x - w)   # a wide word in a narrow cell ("High" of four): the box stays in its cell
        out[WORD_ROWS[0]:WORD_ROWS[1], x - pad:x + w + pad] = SLOT0 + 1
    plain(out, word, NAME_CAP, x, NAME_BASE)
    return out


def cell_w(kind, steps):
    if kind == 'slider':
        return steps, (SW - 2 * EDGE) // steps
    return len(steps), SW // len(steps)


def cell_part(st, k, sel):
    """set st's cell k, selected (the knob, or the word's box) or not"""
    kind, steps, dflt = st
    n, cw = cell_w(kind, steps)
    if kind == 'words':
        return word_part(steps[k], sel, cw)
    return scale(n, k if sel else None, dflt)[:, EDGE + k * cw:EDGE + (k + 1) * cw]


def lead_part(st):
    """the filler after the value, then the slider's - part"""
    g = np.full((BH, LW - NW - DW), GROUND, dtype=np.uint8)
    if st[0] != 'slider':
        return g
    return np.concatenate([g, scale(st[1], None, st[2])[:, :EDGE]], axis=1)


def trail_part(st):
    """the slider's + part, then the ground to the picture's width"""
    n, cw = cell_w(st[0], st[1])
    x = (EDGE if st[0] == 'slider' else 0) + n * cw
    tail = scale(st[1], None, st[2])[:, x:] if st[0] == 'slider' else np.full((BH, SW - x), GROUND, dtype=np.uint8)
    return np.concatenate([tail, np.full((BH, PW - LW - SW), GROUND, dtype=np.uint8)], axis=1)


def legend_part(words):
    """PW x BH: the slider's ends named under them (white), the left word from the first step, the right to the last"""
    out = np.full((BH, PW), GROUND, dtype=np.uint8)
    base = 22
    plain(out, words[0], LEGEND_CAP, LW + EDGE + 4, base)
    if words[1]:
        a, _ = text(words[1], LEGEND_CAP)
        ink = np.nonzero((a > 40).any(axis=0))[0]
        plain(out, words[1], LEGEND_CAP, LW + SW - EDGE - 4 - (ink[-1] - ink[0] + 1), base)
    return out


def title_part(p):
    out = np.zeros((TH, PW), dtype=np.uint8)                   # clear: the title and note over the live view, as the camera's
    title, note, _ = PAGES[p]
    w = put_text(out, title, TITLE_CAP, X0, TITLE_BASE)         # regular weight, as the camera's titles; left-aligned
    if note:
        a, _ = text(note, NOTE_CAP)
        ink = np.nonzero((a > 40).any(axis=0))[0]
        x = PW - NOTE_R - ink[-1] - 1                           # right-aligned with the box
        assert x + ink[0] >= X0 + w + 12, 'the note runs into the title'
        put_text(out, note, NOTE_CAP, x, TITLE_BASE, flat=True)        # white: a grey one looked see-through in the viewfinder
    return out


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def bar_desc(b):
    """bar b -> (name part, steps, cell set, cell width, value part base or None, value index)"""
    name, front, kind, steps, dflt, dg, vi = b
    st = (kind, steps, dflt)
    n, cw = cell_w(kind, steps)
    return names().index((name, front)), n, sets().index(st), cw, dg, vi


def rows(p, v0, v1, P=None):
    """page p, the rear dial's value step v0 and the front dial's v1 -> the picture's rows as parts"""
    P = P or pieces()
    out = [[P['title'][p][y]] for y in range(TH)]
    for b in PAGES[p][2]:
        if b[2] == 'legend':
            out += [[P['legend'][p][y]] for y in range(BH)]
            continue
        nm, n, si, cw, dg, vi = bar_desc(b)
        i = clamp((v0, v1)[vi], 0, n - 1)
        d = DG_BLANK if dg is None else dg + i
        parts = ([P['name'][nm], P['digit'][d], P['lead'][si]] + [P['cell'][si][k][int(k == i)] for k in range(n)] +
                 [P['trail'][si]])
        out += [[q[y] for q in parts] for y in range(BH)]
    return out


def pieces():
    return dict(title=[title_part(p) for p in range(NP)], name=[name_part(n, f) for n, f in names()],
                digit=[digit_part(v) for v in DIGITS], lead=[lead_part(st) for st in sets()],
                trail=[trail_part(st) for st in sets()],
                cell=[[[cell_part(st, k, c) for c in (0, 1)] for k in range(cell_w(st[0], st[1])[0])] for st in sets()],
                legend={p: legend_part(PAGES[p][2][1][3]) for p in range(NP) if PAGES[p][2][1][2] == 'legend'})


def render(p, v0, v1, P=None):
    a = np.array([np.concatenate(r) for r in rows(p, v0, v1, P)], dtype=np.uint8)
    assert a.shape == (PH, PW)
    return a


def stream(p, v0, v1, P=None):
    toks = []
    for r in rows(p, v0, v1, P):
        for part in r: toks += row_tokens(part)
    return pack(toks)


def states():
    """every (page, v0, v1) the camera can show"""
    for p, (_, _, bars) in enumerate(PAGES):
        n = [1, 1]
        for b in bars:
            if b[2] != 'legend': n[b[6]] = cell_w(b[2], b[3])[0]
        for v0 in range(n[0]):
            for v1 in range(n[1]):
                yield p, v0, v1


def inc(P=None):
    """rowpage.inc for rowpages.s (.ext11): pg_pool / pg_cmap (9-bit tokens, as mkbars); token tables pg_t (NP x TH
    title rows), pg_nm (names x BH), pg_dg (DIGITS x BH), pg_cs (the cell sets, each cell x 2 (selected) x BH),
    pg_lt (each set's lead and trail parts, BH rows each), pg_lg (the legend pages' BH rows); pg_bd: per page, per bar,
    16 halfwords: name, steps (0 legend: its pg_lg offset first), cell set offset in pg_cs, cell width, value part
    base (0xffff blank), lead offset in pg_lt, lead width, trail offset, trail width, value index (0 rear, 1 front);
    pg_pal (NPAL entries a page), PG_WORST (the longest stream)."""
    P = P or pieces()
    toks, at = [], {}

    def tid(row):
        t = tuple(row_tokens(row))
        if t not in at:
            at[t] = len(toks); toks.extend(t)
        return at[t]
    t = [tid(P['title'][p][y]) for p in range(NP) for y in range(TH)]
    nm = [tid(part[y]) for part in P['name'] for y in range(BH)]
    dg = [tid(part[y]) for part in P['digit'] for y in range(BH)]
    cs, soff = [], []
    for cells in P['cell']:
        soff.append(len(cs))
        cs += [tid(cells[k][c][y]) for k in range(len(cells)) for c in (0, 1) for y in range(BH)]
    lt, ld, tr = [], [], []
    for si in range(len(sets())):
        ld.append(len(lt)); lt += [tid(P['lead'][si][y]) for y in range(BH)]
        tr.append(len(lt)); lt += [tid(P['trail'][si][y]) for y in range(BH)]
    lg, loff = [], {}
    for p, part in P['legend'].items():
        loff[p] = len(lg)
        lg += [tid(part[y]) for y in range(BH)]
    bd = []
    for p, (_, _, bars) in enumerate(PAGES):
        for b in bars:
            if b[2] == 'legend':
                bd += [loff[p]] + [0] * 15
                continue
            nmi, n, si, cw, d, vi = bar_desc(b)
            # every part pg_row puts out at least 1 px wide: its loop never ends on a 0 px part (an om-emu fault)
            assert min(NW, DW, cw, P['lead'][si].shape[1], P['trail'][si].shape[1]) > 0, b
            bd += [nmi, n, soff[si], cw, 0xffff if d is None else d, ld[si], P['lead'][si].shape[1], tr[si],
                   P['trail'][si].shape[1], vi] + [0] * 6
    cols = sorted({x >> 4 for x in toks})
    assert len(cols) <= 32 and len(toks) < 65536 and len(cs) < 65535
    code = {c: i for i, c in enumerate(cols)}
    bits = nb = 0; pool = bytearray()
    for x in toks:
        bits |= (code[x >> 4] << 4 | (x & 15)) << nb; nb += 9
        while nb >= 8:
            pool.append(bits & 255); bits >>= 8; nb -= 8
    if nb: pool.append(bits & 255)
    pool += b'\0\0'
    worst = max(len(stream(*st, P)) for st in states())
    hw = lambda xs: ''.join(' .short ' + ','.join(str(x) for x in xs[i:i + 16]) + '\n' for i in range(0, len(xs), 16))
    bw = lambda xs: ''.join(' .byte ' + ','.join(str(x) for x in xs[i:i + 32]) + '\n' for i in range(0, len(xs), 32))
    return (f'.set PG_WORST, {worst}\n.set PG_TH, {TH}\n.set PG_BH, {BH}\n.set PG_LW, {LW}\n.set PG_SW, {SW}\n'
            f'.set PG_NPAL, {NPAL}\n.set PG_NW, {NW}\n.set PG_DW, {DW}\n'
            f'.set PG_NP, {NP}\n.set PG_DGB, {DG_BLANK}\n'
            '.balign 4\npg_pal:\n' + ''.join(f' .long {x:#010x}\n' for p in range(NP) for x in pal(p)) +
            '.balign 2\npg_bd:\n' + hw(bd) + 'pg_t:\n' + hw(t) + 'pg_nm:\n' + hw(nm) + 'pg_dg:\n' + hw(dg) +
            'pg_cs:\n' + hw(cs) + 'pg_lt:\n' + hw(lt) + 'pg_lg:\n' + hw(lg or [0]) +
            'pg_cmap:\n' + bw(cols) + 'pg_pool:\n' + bw(list(pool)) + '.balign 4\n')


def preview(shown, path, scale=2, ground=(30, 30, 30)):
    P = pieces()
    sheet = Image.new('RGB', (PW * scale, (PH + 6) * scale * len(shown)), (60, 60, 60))
    for k, st in enumerate(shown):
        b = render(*st, P=P)
        show = {**SHOW, GROUND: ground, 0: ground, 9: tuple(round(x * 0.47) for x in ground),
                **{SLOT0 + i: ((c >> 16) & 255, (c >> 8) & 255, c & 255) for i, c in enumerate(pal(st[0]))}}
        rgb = Image.new('RGB', (PW, PH)); rgb.putdata([show.get(int(v), (255, 0, 255)) for v in b.flatten()])
        sheet.paste(rgb.resize((PW * scale, PH * scale), Image.NEAREST), (0, k * (PH + 6) * scale))
    sheet.save(path)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--preview')
    a = ap.parse_args()
    s = inc()
    open(a.out, 'w').write(s)
    if a.preview:
        preview([(0, 3, 1), (1, 0, 0), (2, 1, 3), (2, 0, 0), (3, 2, 0)], a.preview)
