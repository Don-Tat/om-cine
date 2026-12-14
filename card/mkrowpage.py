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
import mkhbar
from mkhbar import SLOT0, SHOW, PW, PH, GHDR, row_tokens, pack

TH, BH = 1, 45                        # one clear row (y 509), then each bar's rows over the band (y 510..599, TH + 2 BH =
                                      # PH). #159 camera-titles-4 (owner: "noise filter/vignette dont seem equal distance
                                      # from the bottom edge"): the two rows fill the band evenly; was 52 / 34 at y 464
LW, SW = 305, PW - 309                     # a bar row's label (name, value, filler) and its scale (cells); the rest is clear
                                      # (owner, 2026-12-13: "screen edge to screen edge like all the other color profile
                                      # adjustments": rear x 161..833, as the H / S / L bars' 160..830; was 181..813)
NW, DW = 40, 12                       # the label's name part (the dial sign) and a clear value part: the name and value are
                                      # drawn by the camera over the lead (camera-titles-4); camera-titles-5: narrow, so
                                      # Glow / Clarity's Contrast-wide slider starts right after them (BIG_X0)
NAME_R, VAL_X = 249, (250, 299)       # the name's and the value's boxes (camera text)
ROW_DY = (0, 0)                       # camera-titles-5 (owner: "on corrections the word Vignette gets cut off at the bottom"):
                                      # each bar's text this many rows higher (the camera's letters reach the screen's bottom);
                                      # camera-titles-6 (owner: "the rows are way to close on halation and grain, and they
                                      # straight up overlap in corrections" at (-3, -12)): 41 rows apart, the g of Vignette (outline) to y 597
                                      # camera-titles-7 (owner: "the noise filter row is too high same with vignette",
                                      # "Halataion and Grain are also too high now"): centred on the bars again, as
                                      # camera-titles-4; the one row with a descender in the lower bar (Vignette) goes on top
TITLE_CAP, NOTE_CAP, NAME_CAP = 32, 21, 22   # letter heights (camera tests 1, 2: 21 / 13 / 16, then 17 / 21 too small; the title
                                             # 32: with its ascenders 34 rows, as the camera's "Sharpness" (om-emu))
LEGEND_CAP = 17                       # the slider's end names under it (Glow / Clarity)
TITLE_BASE, NAME_BASE = 34, 27      # the title's baseline 12 rows over the camera's band (y 510, row 46 of the page at
                                    # y 464; its descenders 5 over it), as the camera's own slider titles
CAMERA_TITLE = True                   # #159: the title drawn by the camera in its own font (rowtitle.s, the camera's
                                      # DrawText over the page), not in the picture; the note stays in the picture
TITLE_BOX = (0, -63, 0, -2)           # its rows (y1, y2) over the page's top (y 464): the camera's slider title box (y 446,
                                      # 61 rows); its x is the screen's middle (rowtitle.s). camera-titles-2 had it 6 rows
                                      # lower, inside the object, and the camera cut the letters' tops at the object's
                                      # top (owner's photo): rowtitle.s now lifts the clip's top for the text
CAMERA_NOTE = True                    # #159 (owner: "the not shown live, can we make that match camera theme more?"):
                                      # the note drawn by the camera too, right-aligned at the page's right edge
X0 = 4                                # the label part's margin (was 24)
SIGN = (X0, X0 + 34)                      # the dial sign's columns
NAME_X = X0 + 44
NOTE = 'not shown live'
NOTE_R = 4                            # the note's right margin: its outline flush with the box's right edge
GROUND = 52                           # palette 62: 0x99282828, the camera's slider band grey (as the first camera tests
                                      # of #152). The camera does not draw its own band (10957, the frame's picture in the
                                      # wheel screen's layout) under the row pages, only om-emu does (owner's camera,
                                      # 2026-12-13): the page paints it from the band's top row down
BAND_TOP = 1                          # the page's row at the camera's band top (y 510; the page at y 509)
# #159 camera-titles-4 (owner: "the slider bars do not match other slider bars like contrast"): the camera's Contrast
# slider (om-emu: a 4-row black line, no step dots, a lime knob 36 px across in a 2 px black edge, a white dot in a
# black edge over the value as built, a white - and + 40 px wide at the ends), sized to fit a 45-row bar: SMALL on
# the pages of two sliders, BIG on Glow / Clarity's (one slider)
SLIDER = {False: dict(line_y=24, line=3, knob=11, sign=24, thick=3),
          True: dict(line_y=25, line=4, knob=14, sign=30, thick=3)}
DEF_R = 2                             # the value-as-built dot's radius (its edge 1.5 more)
EDGE = 56                             # the scale's - and + parts (the sign and a gap), each side of the steps' cells
WORD_EDGE = 0                         # the words' cells from the - sign's left to the + sign's right (owner: "the two
                                      # options should be closer to the edge ... as the other sliders")
KNOB = 11                             # (old name, kept for asserts below)
# the big slider (Glow / Clarity), as the camera's Contrast on the screen (om-emu, rear): - x 56..93 y 553..556, the line
# x 138..761 y 553..556, the knob 36 across centred y 555.5, the as-built dot y 525..530, + x 806..843 y 536..573; the page
# at x 55, its rows from y 510 (row 0 of big() = y 510)
BIG_X0, BIG_CW = NW + DW + 1, 62     # its cells (knob centres 83.5 + 62 i in the page: the line's 83..706)
BIG_LINE = (43, 47, 83, 707)          # rows, columns of the line
BIG_KY, BIG_KR, BIG_DY = 45.0, 18, 17.5   # the knob's centre row, its lime radius (+2 the edge), the dot's centre row;
                                      # radius 18: 36 px of lime as the camera's knob (docs/DESIGN.md A5; was 16: C11)
SMALL_CAP = 17                        # the small words under the big slider; the notes over the pages: NOTE_CAP
SMALL_BASE = 82                       # their baseline (row of big())
BIG_VAL = (587, 667)                  # the big slider's value box on the title line (Contrast's "±0" centred at screen x 682)
NOTE_H, NOTE_BASE = 30, 24            # the note picture's rows, its baseline row
NOTE_Y = -43 - 2                      # its top row over the page (baseline at screen y ~490, as the title's 492)
LINE_Y = 24
LIME = 0xffd4ff00                     # the knob: the camera's slider knob, 212, 255, 0 (docs/DESIGN.md A0; was 0xffd4ec00, matched
                                      # by eye: C10)
OLIVE = 0xff6e8501                    # the selected word's box (the camera's own Off / On row, om-emu: 110, 133, 1)
LINE = 7                              # palette 62: 0xff000000, black as the camera's own slider line
NPAL = 2                              # entries 108 (knob), 109 (selected word's box), the same on every page
WORD_ROWS = (1, BH - 1)               # the selected word's box (the camera's Channel Swap box): its rows; its cell's
WORD_GAP = 2                          # width less this each side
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
    # camera-titles-7: Vignette (the rear dial) on top, as the other pages' rear dial: its g, the only descender in a
    # lower bar, was cut by the screen's bottom (camera-titles-4) with the text centred on its bar
    ('Corrections', None, (('Vignette', False, 'words', ('Off', 'On'), None, None, 0),
                           ('Noise Filter', True, 'words', ('Off', 'Low', 'Std', 'High'), None, None, 1))),
    # camera-titles-5 (owner: "all of the glow/clarity looks bad. It just doesnt seem to fit other in default camera
    # sliders (like contrast)"; asked: "Like Contrast + end words"): one Contrast-sized slider over both bars (kinds
    # 'bigt' / 'bigb', the top and bottom halves of big()), its value on the title line as Contrast's, its ends named
    # under it in small letters with the note between them
    ('Glow / Clarity', None, (('*bigt', False, 'bigt', 11, 5, DG_S, 0), ('*bigb', False, 'bigb', 11, 5, None, 0))),
)
NP = len(PAGES)
assert TH + 2 * BH == PH and BAND_TOP <= TH and all(s['line_y'] + s['knob'] + 2 < BH for s in SLIDER.values())


def sets():
    """the distinct cell sets: (kind, steps, the value as built) in first-use order (big halves: their own sets)"""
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
    a = np.pad(a, ((0, 0), (0, 1))); a = np.maximum(a, np.pad(a, ((0, 0), (1, 0)))[:, :-1])   # every stem 1 px heavier, as
    m = np.zeros(out.shape, dtype=bool); s = np.zeros(out.shape, dtype=bool)          # the camera's (rgbpics.guide5)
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
    """NW x BH: the dial sign (the name is drawn by the camera, rowtitle.s, #159 camera-titles-4); the big slider's halves:
    their slice of big()"""
    if name in ('*bigt', '*bigb'):
        return big(None)[half(name), :NW]
    out = np.full((BH, NW), GROUND, dtype=np.uint8)
    sign(out, front)
    return out


def half(kind):
    return slice(0, BH) if kind.endswith('t') else slice(BH, 2 * BH)


def big(knob, n=11, dflt=5):
    """2 BH x PW: Glow / Clarity's slider, the camera's Contrast slider's look and size (BIG_*), the knob on step knob
    (None: none); "Clarity *" under the line's left end, "Glow" under its right end, "* not shown live" between them"""
    out = np.full((2 * BH, PW), GROUND, dtype=np.uint8)
    r0, r1, c0, c1 = BIG_LINE
    out[r0:r1, c0:c1] = LINE
    xs = [BIG_X0 + BIG_CW * i + BIG_CW / 2 - 0.5 for i in range(n)]
    sym = np.zeros(out.shape, dtype=bool)
    sym[r0:r1, 1:39] = True                                    # -  (screen 56..93)
    sym[r0:r1, 751:789] = True                                 # +  (806..843)
    sym[int(BIG_KY) - 18:int(BIG_KY) + 20, 768:772] = True
    d = disc(out.shape, xs[dflt], BIG_DY, 2.5)
    e = edge(sym | d)
    out[e != 0] = e[e != 0]
    if knob is not None:
        out[disc(out.shape, xs[knob], BIG_KY + 0.5, BIG_KR + 2)] = 7
        out[disc(out.shape, xs[knob], BIG_KY + 0.5, BIG_KR)] = SLOT0
    a, _ = text('Clarity *', SMALL_CAP)
    put_text(out, 'Clarity *', SMALL_CAP, c0, SMALL_BASE)
    a, _ = text('Glow', SMALL_CAP)
    ink = np.nonzero((a > 40).any(axis=0))[0]
    put_text(out, 'Glow', SMALL_CAP, c1 - 1 - ink[-1], SMALL_BASE)
    note = '* ' + NOTE
    a, _ = text(note, SMALL_CAP)
    put_text(out, note, SMALL_CAP, (c0 + c1) // 2 - a.shape[1] // 2, SMALL_BASE)
    return out


def note_pic(note):
    """a page's note ("not shown live") as a small picture over the title line, the camera's small-label size (its "Sat",
    om-emu: 23 rows a capital), drawn by rowtitle.s (camera-titles-5, owner: "the not shown live ... is too big")"""
    a, base = text(note, NOTE_CAP)
    ink = np.nonzero((a > 40).any(axis=0))[0]
    w = ink[-1] - ink[0] + 1 + 8
    out = np.zeros((NOTE_H, w), dtype=np.uint8)
    put_text(out, note, NOTE_CAP, 4 - ink[0], NOTE_BASE, flat=True)
    return out


def digit_part(v):
    """DW x BH: the value's place (the value drawn by the camera, rowtitle.s)"""
    return np.full((BH, DW), GROUND, dtype=np.uint8)


def disc(shape, cx, cy, r):
    """a disc's pixels (centre and radius in pixels, 4 x supersampled)"""
    S = 4
    im = Image.new('L', (shape[1] * S, shape[0] * S), 0)
    ImageDraw.Draw(im).ellipse(((cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S), fill=255)
    return np.array(im.resize((shape[1], shape[0]), Image.LANCZOS)) > 127


def scale(n, knob, dflt):
    """the whole n-step slider (SW x BH) in the camera's Contrast style (SLIDER): - , n cells of cw with a step at each
    one's centre (so the knob stays in its own cell), + ; the knob on step knob (None: no knob), the as-built dot over
    step dflt. No step dots, as the camera's."""
    st = SLIDER[n >= 11]
    ly, lt, kr, sw, th = st['line_y'], st['line'], st['knob'], st['sign'], st['thick']
    cw = (SW - 2 * EDGE) // n
    out = np.full((BH, SW), GROUND, dtype=np.uint8)
    xs = [EDGE + cw * i + cw / 2 - 0.5 for i in range(n)]
    out[ly - lt // 2:ly - lt // 2 + lt, EDGE:EDGE + n * cw] = LINE      # the line, over the steps' cells
    sym = np.zeros(out.shape, dtype=bool)
    e2 = EDGE + n * cw + EDGE - 2 - sw                          # the + sign's first column, as far right as the - is left
    t0 = ly - th // 2
    sym[t0:t0 + th, 2:2 + sw] = True                            # -
    sym[t0:t0 + th, e2:e2 + sw] = True                          # +
    c = e2 + sw // 2 - th // 2
    sym[ly - sw // 2:ly - sw // 2 + sw, c:c + th] = True
    d = disc(out.shape, xs[dflt], ly - kr - 2 - 3 - DEF_R - 1, DEF_R)
    e = edge(sym | d)
    out[e != 0] = e[e != 0]
    if knob is not None:
        out[disc(out.shape, xs[knob], ly - 0.5, kr + 2)] = 7
        out[disc(out.shape, xs[knob], ly - 0.5, kr)] = SLOT0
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
    """cw x BH: a word's cell (Off / On, Off / Low / Std / High): the word drawn by the camera (rowtitle.s); when
    selected, the camera's own box behind it (as Channel Swap's), the cell's width and the bar's height"""
    out = np.full((BH, cw), GROUND, dtype=np.uint8)
    if sel:
        out[WORD_ROWS[0]:WORD_ROWS[1], WORD_GAP:cw - WORD_GAP] = SLOT0 + 1
    return out


def cell_w(kind, steps):
    if kind == 'slider':
        return steps, (SW - 2 * EDGE) // steps
    if kind in ('bigt', 'bigb'):
        return steps, BIG_CW
    return len(steps), (SW - 2 * WORD_EDGE) // len(steps)


def cell_part(st, k, sel):
    """set st's cell k, selected (the knob, or the word's box) or not"""
    kind, steps, dflt = st
    n, cw = cell_w(kind, steps)
    if kind == 'words':
        return word_part(steps[k], sel, cw)
    if kind in ('bigt', 'bigb'):
        return big(k if sel else None, n, dflt)[half(kind), BIG_X0 + k * cw:BIG_X0 + (k + 1) * cw]
    return scale(n, k if sel else None, dflt)[:, EDGE + k * cw:EDGE + (k + 1) * cw]


def lead_part(st):
    """the filler after the value, then the slider's - part"""
    if st[0] in ('bigt', 'bigb'):
        return big(None, st[1], st[2])[half(st[0]), NW + DW:BIG_X0]
    g = np.full((BH, LW - NW - DW), GROUND, dtype=np.uint8)
    if st[0] != 'slider':
        return g
    return np.concatenate([g, scale(st[1], None, st[2])[:, :EDGE]], axis=1)


def trail_part(st):
    """the slider's + part, then the ground to the picture's width"""
    n, cw = cell_w(st[0], st[1])
    if st[0] in ('bigt', 'bigb'):
        return big(None, st[1], st[2])[half(st[0]), BIG_X0 + n * cw:]
    x = (EDGE if st[0] == 'slider' else 0) + n * cw
    tail = scale(st[1], None, st[2])[:, x:] if st[0] == 'slider' else np.full((BH, SW - x), GROUND, dtype=np.uint8)
    return np.concatenate([tail, np.full((BH, PW - LW - SW), GROUND, dtype=np.uint8)], axis=1)


def legend_part(words):
    """PW x BH: the slider's ends named under them, drawn by the camera (rowtitle.s): the band only"""
    return np.full((BH, PW), GROUND, dtype=np.uint8)


def title_part(p):
    out = np.zeros((TH, PW), dtype=np.uint8)                   # clear: the title and note over the live view, as the camera's
    out[BAND_TOP:] = GROUND                                    # the band's top rows under the title's descenders
    title, note, _ = PAGES[p]
    w = 0 if CAMERA_TITLE else put_text(out, title, TITLE_CAP, X0, TITLE_BASE)   # regular weight, as the camera's titles
    if note and not CAMERA_NOTE:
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


BAND_TILE = (160, 16)                 # #159 edge to edge: the band's tile (GROUND), drawn by rowtitle.s round the page out to
                                      # the screen's edges and under it to the screen's bottom (y 510..599)


def pack_tile(a):
    """a small type 11 picture of a (as pack, with its own header)"""
    h, w = a.shape
    toks = [t for y in range(h) for t in row_tokens(a[y])]
    out = bytearray([(h - 1) & 255, ((h - 1) >> 8 & 3) | (((w - 1) & 15) << 4), ((w - 1) >> 4) & 63, 11])
    for k in range(0, len(toks), 5):
        word = 0
        for s_, t in enumerate(toks[k:k + 5]): word |= t << (12 * s_)
        out += word.to_bytes(8, 'little')
    return bytes(out)


TITLE_DX = {}                          # a page's title moved off the screen's middle (rear px): Glow / Clarity's, clear of
                                      # its note "* not shown live" in the camera's font
HINT_ROWS = (-52, 9)                  # the INFO hints' word box rows (its baseline at screen y 504, as before)


def notes(bw):
    """pg_nq: per page 12 bytes: .long -> its note picture's descriptor (0: none), .short x, y (its corner in the page
    object: right-aligned at PW - 1 - NOTE_R, NOTE_Y), w, h; then the pictures"""
    out, pics = '.balign 4\npg_nq:\n', ''
    for p in range(NP):
        if not PAGES[p][1]:
            out += ' .long 0\n .short 0, 0, 0, 0\n'
            continue
        a = note_pic(PAGES[p][1]); h, w = a.shape; d = pack_tile(a)
        out += ' .long pg_np%d\n .short %d, %d, %d, %d\n' % (p, PW - NOTE_R - w, NOTE_Y, w, h)
        pics += ('.balign 4\npg_np%d:\n .long pg_nd%d\npg_nd%d:\n .short 14, %d, %d, 8, 0, 0\n .long %d, pg_ns%d + 0x40000000, 0\n'
                 'pg_ns%d:\n' % (p, p, p, w, h, len(d), p, p) + bw(list(d)))
    return out + pics


def text_items(u16):
    """#159 camera-titles-4 (owner: row text in the camera's font, all pages): what rowtitle.s draws over each page,
    16 B an item: .long the UTF-16 string (0: the bar's value, DIGITS[dg + its step]), .short x1, y1, x2, y2 (the box in
    the page object), .byte align (0 left, 1 centred, 2 right), the value's dial (0 rear, 1 front), dg, steps.
    pg_txp: per page its first item, pg_txn its count; pg_dgs: DIGITS' strings; pg_tdx: per page the title's shift."""
    strs, items, first, count = {}, [], [], []

    def sid(w):
        if w not in strs: strs[w] = 'pg_s%d' % len(strs)
        return strs[w]
    for p, (_, _, bars) in enumerate(PAGES):
        first.append(len(items))
        for k, b in enumerate(bars):
            y1, y2 = TH + k * BH + ROW_DY[k], TH + (k + 1) * BH - 1 + ROW_DY[k]
            if b[2] in ('bigt', 'bigb'):                       # the big slider: its value on the title line, as Contrast's
                if b[5] is not None:                           # (om-emu: x 666..698 on the screen, the page at x 55)
                    items.append((0, BIG_VAL[0], TITLE_BOX[1], BIG_VAL[1], TITLE_BOX[3], 1, b[6], b[5], b[3]))
                continue
            if b[2] == 'legend':
                items.append((sid(b[3][0]), LW + EDGE, y1, LW + SW - 1, y2, 0, 0, 0, 0))
                items.append((sid(b[3][1]), LW, y1, LW + SW - EDGE - 1, y2, 2, 0, 0, 0))
                continue
            name, front, kind, steps, dflt, dg, vi = b
            items.append((sid(name), NAME_X, y1, NAME_R, y2, 0, 0, 0, 0))
            n, cw = cell_w(kind, steps)
            if dg is not None:
                items.append((0, VAL_X[0], y1, VAL_X[1], y2, 1, vi, dg, n))
            if kind == 'words':
                for i, w in enumerate(steps):
                    x = LW + WORD_EDGE + i * cw
                    items.append((sid(w), x, y1, x + cw - 1, y2, 1, 0, 0, 0))
        count.append(len(items) - first[-1])
    out = '.balign 4\npg_txi:\n'
    for s_, x1, y1, x2, y2, al, vi, dg, n in items:
        out += ' .long %s\n .short %d, %d, %d, %d\n .byte %d, %d, %d, %d\n' % (s_, x1, y1, x2, y2, al, vi, dg, n)
    out += 'pg_txp:\n' + ''.join(' .long pg_txi + %d\n' % (16 * f) for f in first)
    out += 'pg_dgs:\n' + ''.join(' .long pg_d%d\n' % i for i in range(len(DIGITS)))
    out += 'pg_txn:\n .byte ' + ', '.join(map(str, count)) + '\n.balign 2\npg_tdx:\n .short ' + \
        ', '.join(str(TITLE_DX.get(p, 0)) for p in range(NP)) + '\n'
    out += ''.join('%s:\n' % v + u16(w) for w, v in strs.items())
    out += ''.join('pg_d%d:\n' % i + u16(d) for i, d in enumerate(DIGITS))
    out += '.set RT_HY1, %d\n.set RT_HY2, %d\n' % HINT_ROWS
    return out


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
    u16 = lambda w: ' .short ' + ''.join(str(ord(c)) + ',' for c in w) + '0\n'
    th = BAND_TILE[1]
    tile = pack_tile(np.full((th, BAND_TILE[0]), GROUND, dtype=np.uint8))
    hl = [mkhbar.hint_layout(w) for w in (mkhbar.HINT, 'Split Tone')]
    band = ('.set RT_TW, %d\n.set RT_TH, %d\n.set RT_BTOP, %d\n.set RT_HSL_R, %d\n.set RT_ST_R, %d\n'
            % (BAND_TILE[0], th, BAND_TOP, hl[0][0] + hl[0][1].shape[1] - 3, hl[1][0] + hl[1][1].shape[1] - 3) +
            '.balign 4\nrt_bandp:\n .long rt_bandd\nrt_bandd:\n .short 14, %d, %d, 8, 0, 0\n .long %d, rt_bands + 0x40000000, 0\n'
            % (BAND_TILE[0], th, len(tile)) + 'rt_bands:\n' + bw(list(tile)))
    key = mkhbar.hint_key_top()
    kt = pack_tile(key)
    band += ('.set RT_HSL_K, %d\n.set RT_ST_K, %d\n.set RT_KH, %d\n.set RT_KW, %d\n' % (hl[0][0] + hl[0][1].shape[1], hl[1][0] + hl[1][1].shape[1], key.shape[0], key.shape[1]) +
             '.balign 4\nrt_keyp:\n .long rt_keyd\nrt_keyd:\n .short 14, %d, %d, 8, 0, 0\n .long %d, rt_keys + 0x40000000, 0\n' % (key.shape[1], key.shape[0], len(kt)) +
             'rt_keys:\n' + bw(list(kt)))
    titles = band + text_items(u16) + ('.set PG_CAMT, %d\n.balign 4\npg_tbox:\n .short %s\npg_tptr:\n' % (int(CAMERA_TITLE), ','.join(map(str, TITLE_BOX))) +
              ''.join(' .long pg_tt%d\n' % p for p in range(NP)) +
              notes(bw) + '.balign 2\n' +
              ''.join('pg_tt%d:\n' % p + u16(PAGES[p][0]) for p in range(NP)))
    return (f'.set PG_WORST, {worst}\n.set PG_TH, {TH}\n.set PG_BH, {BH}\n.set PG_LW, {LW}\n.set PG_SW, {SW}\n'
            f'.set PG_NPAL, {NPAL}\n.set PG_NW, {NW}\n.set PG_DW, {DW}\n'
            f'.set PG_NP, {NP}\n.set PG_DGB, {DG_BLANK}\n'
            '.balign 4\npg_pal:\n' + ''.join(f' .long {x:#010x}\n' for p in range(NP) for x in pal(p)) +
            '.balign 2\npg_bd:\n' + hw(bd) + 'pg_t:\n' + hw(t) + 'pg_nm:\n' + hw(nm) + 'pg_dg:\n' + hw(dg) +
            'pg_cs:\n' + hw(cs) + 'pg_lt:\n' + hw(lt) + 'pg_lg:\n' + hw(lg or [0]) +
            'pg_cmap:\n' + bw(cols) + 'pg_pool:\n' + bw(list(pool)) + titles + '.balign 4\n')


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
