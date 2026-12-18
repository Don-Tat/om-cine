#!/usr/bin/env python3
"""The Split toning bar, test w7 (feature/split-tone-row): the colour wheel's H / S / L bar (mkhbar.py, p3,
camera-tested) made for the Split toning row: Shadows, Balance, Highlights.

Owner (2026-11-23), after w4..w6 (moving the camera's widgets at run time did not work on the camera): "lets build
something that looks very identical to the new HSL wheel ... but instead of HSL as the bottom bars, we would have
Shadow, balance and highlight."

The same 400 x 64 place under the camera's wheel, the same parts as the H / S / L bar (mkhbar's swatch column, slider
frames, carets, letter style): left to right a swatch of the page's tint colour, then S (Shadows: strength 0..10), B
(Balance: Tone Balance -5..+5), H (Highlights: strength 0..10); the page's field white-boxed, carets above and below at
the value. A tint with strength 0 has no colour: grey.

Colours (hsl-swatches, split_colours): the swatch is palette entry mkhbar.SW, the sliders are windows onto Picture
Mode's full-colour view where hvbars.s paints gradients, as Lightroom's split toning sliders: S grey to the Shadows tint,
B the Shadows tint to the Highlights tint, H grey to the Highlights tint.

usage: mkstwheel.py OUT.inc [--preview PNG]"""
import argparse
import mkhbar
import numpy as np
from PIL import Image, ImageDraw
from mkguides import raster, edge
from mkhbar import (hsv, BG, W, H, TW, CAP, MID2, SW, GRAD,
                    row_tokens, pack, mark_part, swatch_rows, sw_fill, sl_fill, _fit, SWF0, SWF1, SLF0, SLF1)

LETTERS = 'SBH'                           # the fields left to right: Shadows, Balance, Highlights
FIELD_OF_MODE = {0: 0, 2: 1, 1: 2}        # the page (0 Shadows, 1 Highlights, 2 Balance) -> its field
NONE = 12                                 # "no tint" (strength 0): grey
HINT = 'Split Tone'                       # v0.41-a4 / a5 (owner, a3 on the camera: "a title like the added to H/S/L
                                          # wheel to the Split Tone ... something like Split Tone Info"; on a4's "S/B/H":
                                          # "it should say split tone", then "yes to split tone" with st_ctab moved to
                                          # .ext13 for the room): "Split Tone [INFO]"


GREY = (128, 128, 128)                    # no tint
TINT_HUE = [60, 35, 18, 0, 309, 270, 235, 205, 180, 155, 120, 85]   # the tints' own hues (editor.s st_k), tints 0..11
TENTH = 6554                              # 1 / 10 x 65536 (hvbars.s hv_mix)


def tint(c):
    return GREY if c == NONE else hsv(TINT_HUE[c])


def mix(a, b, n):
    """RGB a to b, step n of 10 (hvbars.s hv_mix): RGBA"""
    v = [x + (((y - x) * n * TENTH + 32768) >> 16) for x, y in zip(a, b)]
    return v[0] << 24 | v[1] << 16 | v[2] << 8 | 0xff


def split_colours(sc, ss, hc, hs, b, mode, cur=None):
    """the bar's 34 colours (hvbars.s hv_split), as Lightroom's split toning sliders show them (owner: the toned
    greys looked "very muted, and it is hard to tell what color is being modified"): the swatch (the colour the
    dials are on, cur, by default the page's tint; Balance: grey), then S grey to the Shadows tint, B the Shadows tint to the Highlights tint, H grey to the Highlights
    tint, 11 steps each. A tint without strength (the camera's: no colour) is grey."""
    st = tint(sc if ss else NONE); ht = tint(hc if hs else NONE)
    r, g, b_ = GREY if mode == 2 else tint((hc if mode else sc) if cur is None else cur)
    return ([r << 24 | g << 16 | b_ << 8 | 0xff] + [mix(GREY, st, n) for n in range(11)] +
            [mix(st, ht, n) for n in range(11)] + [mix(GREY, ht, n) for n in range(11)])


def word_of(f, v):
    """field f, value index v (0..10) -> its text: S / H the strength 0..10 ("S+6", "S±0", as the camera's own Tint
    readout; w8, owner: "the is no + next to the numbers"), B the Balance -5..+5."""
    n = v - 5 if f == 1 else v
    return LETTERS[f] + ('+' if n > 0 else '−' if n < 0 else '±') + str(abs(n))


def text_part(f, v, active, fs):
    """TW x H: as mkhbar.text_part, with this bar's words."""
    word = word_of(f, v)
    a = raster(word, fs, 0.8)
    base = np.nonzero((raster('H', fs, 0.8) > 128).any(axis=1))[0].max()
    top = base - CAP + 1
    a = a[top - 2:base + 3]
    cols = np.nonzero((a > 40).any(axis=0))[0]; a = a[:, cols.min():cols.max() + 1]
    hh, ww = a.shape
    if ww > TW - 6:                                 # "S+10" / "H+10": a little narrower
        a = np.array(Image.fromarray(a.astype(np.uint8)).resize((TW - 6, hh), Image.LANCZOS)).astype(int)
        hh, ww = a.shape
    y0 = (MID2 + 1 - CAP) // 2 - 2; x0 = (TW - ww) // 2
    out = np.full((H, TW), BG, dtype=np.uint8)
    if active:
        S = 4
        im = Image.new('L', (TW * S, H * S), 0)
        ImageDraw.Draw(im).rounded_rectangle((1 * S, 14 * S, (TW - 1) * S - 1, (MID2 - 13) * S - 1), radius=5 * S, fill=255)
        box = np.array(im.resize((TW, H), Image.LANCZOS))
        out[box > 128] = 10; out[(box > 40) & (box <= 128)] = 11
        reg = out[y0:y0 + hh, x0:x0 + ww]
        reg[a > 128] = 7; reg[(a > 40) & (a <= 128) & (reg == 10)] = 12
    else:
        m = np.zeros((H, TW), dtype=bool); s = np.zeros((H, TW), dtype=bool)
        m[y0:y0 + hh, x0:x0 + ww] = a > 128; s[y0:y0 + hh, x0:x0 + ww] = (a > 40) & (a <= 128)
        e = edge(m, s & ~m)
        out[e != 0] = e[e != 0]
    return out


def pieces():
    fs = _fit(CAP)
    return dict(text=[[[text_part(f, v, a, fs) for v in range(11)] for a in (0, 1)] for f in range(3)],
                mark=[mark_part(v) for v in range(-5, 6)], swatch=swatch_rows())


def values(ss, b, hs):
    return (max(0, min(10, ss)), max(-5, min(5, b)) + 5, max(0, min(10, hs)))


def row_parts(ss, hs, b, mode, y, P):
    parts = [sw_fill(SW) if SWF0 <= y <= SWF1 else P['swatch'][y]]
    boxed = FIELD_OF_MODE[mode]
    for f, v in enumerate(values(ss, b, hs)):
        parts.append(P['text'][f][int(boxed == f)][v][y])
        parts.append(sl_fill(GRAD) if SLF0 <= y <= SLF1 else P['mark'][v][y])
    return parts


def render(sc, ss, hc, hs, b, mode, P=None):
    """the bar for Shadows colour sc / strength ss, Highlights hc / hs (0..11 / 0..10), Tone Balance b (-5..5), the
    page mode (0 Shadows, 1 Highlights, 2 Balance). (The colours are in the palette entries, not the picture.)"""
    P = P or pieces()
    rows = [np.concatenate(row_parts(ss, hs, b, mode, y, P)) for y in range(H)]
    assert all(len(r) == W for r in rows)
    return np.array(rows, dtype=np.uint8)


def stream(sc, ss, hc, hs, b, mode, P=None):
    P = P or pieces()
    toks = mkhbar.hint_tokens(HINT)     # v0.41-a4: its own hint where the H / S / L bar has "H/S/L [INFO]"
    for y in range(H):
        toks += mkhbar.padl_tokens()
        for p in row_parts(ss, hs, b, mode, y, P): toks += row_tokens(p)
        toks += mkhbar.pad_tokens()
    return pack(toks + mkhbar.bottom_tokens())


def inc(P=None):
    """stwheel.inc for stwheel.s (.ext15), as mkhbar.inc: st_rows / st_tok (each distinct row part), st_swr (the swatch
    column's rows), st_tx (66 text parts: f * 22 + boxed * 11 + v, x H rows), st_mk (11 slider parts, x H rows),
    st_gid (the swatch's colour row, the three gradient rows)."""
    P = P or pieces()
    rows = {}; toks = []
    def rid(a):
        t = tuple(row_tokens(a))
        if t not in rows: rows[t] = len(rows); toks.append(t)
        return rows[t]
    swr = [rid(P['swatch'][y]) for y in range(H)]
    tx = [rid(P['text'][f][a][v][y]) for f in range(3) for a in (0, 1) for v in range(11) for y in range(H)]
    mk = [rid(P['mark'][v][y]) for v in range(11) for y in range(H)]
    gid = [rid(sw_fill(SW))] + [rid(sl_fill(GRAD))] * 3
    at = 0; rec = []
    for t in toks:
        rec.append(at << 8 | len(t)); at += len(t)
    assert max(len(t) for t in toks) < 256 and at < 1 << 24 and len(rows) < 65536
    L = lambda a: len(row_tokens(a))
    gmax = [len(toks[g]) for g in gid]
    n = 0
    for y in range(H):
        n += gmax[0] if SWF0 <= y <= SWF1 else L(P['swatch'][y])
        for f in range(3):
            n += max(L(P['text'][f][a][v][y]) for a in (0, 1) for v in range(11))
            n += gmax[1 + f] if SLF0 <= y <= SLF1 else max(L(P['mark'][v][y]) for v in range(11))
        n += len(mkhbar.pad_tokens()) + len(mkhbar.padl_tokens())
    worst = len(pack([0] * (n + len(mkhbar.hint_tokens(HINT)))))
    hw = lambda xs: ''.join(' .short ' + ','.join(str(x) for x in xs[i:i + 16]) + '\n' for i in range(0, len(xs), 16))
    return (f'.set ST_WORST, {worst}\n.set ST_NONE, {NONE}\n'
            '.balign 4\nst_rows:\n' + ''.join(f' .long {r}\n' for r in rec) +
            '.balign 2\nst_gid:\n' + hw(gid) + 'st_swr:\n' + hw(swr) + 'st_tx:\n' + hw(tx) + 'st_mk:\n' + hw(mk) +
            'st_tok:\n' + hw([x for t in toks for x in t]) + '.balign 4\n')


def preview(bars, path, scale=3):
    """bars: [(sc, ss, hc, hs, b, mode)]."""
    P = pieces()
    sheet = Image.new('RGB', (W * scale, (H + 6) * scale * len(bars)), (40, 40, 40))
    for k, st in enumerate(bars):
        im = mkhbar.show(render(*st, P=P), split_colours(*st))
        sheet.paste(im.resize((W * scale, H * scale), Image.NEAREST), (0, k * (H + 6) * scale))
    sheet.save(path)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--preview')
    a = ap.parse_args()
    P = pieces()
    s = inc(P)
    assert int(s.split('.set ST_WORST, ')[1].split()[0]) <= 16384
    open(a.out, 'w').write(s)
    if a.preview:
        preview([(6, 6, 1, 4, -2, 0), (6, 6, 1, 4, -2, 2), (6, 6, 1, 4, -2, 1), (0, 0, 0, 10, 5, 1)], a.preview)
