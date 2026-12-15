#!/usr/bin/env python3
"""The two bars' tables in one pool (try/picture-mode-4): the colour wheel's H / S / L bar (mkhbar.py) and the Split
toning bar (mkstwheel.py) share one store of row tokens, 9 bits a token, for hbar.s / stwheel.s (.ext15).

Why: p3 + the Split toning bar w8 needed .ext15 67 KB over its size: each bar kept its own row pool as 16-bit tokens
plus a table of row records (hbar.inc 62 KB, stwheel.inc 58 KB). Here:
- one pool for both bars: a row part both use (swatch column, slider marks and frames, the words both have) is
  stored once;
- a token is 9 bits: the colour as one of the pool's 20 colours (bar_cmap) and the run (1..16); the stream the
  camera gets is the same 12-bit token (palette index << 4 | run - 1), so every picture is byte for byte the same
  (mkhbar.stream / mkstwheel.stream, which the emulator tests compare);
- no row records: a table entry is the token index of the row's first token, and bar_row reads tokens until their
  runs fill the part's width (40 swatch, 50 text, 70 slider);
- the text parts' tables hold rows BAR_TX0..BAR_TX0 + BAR_TXN - 1 only: the rows above and below are the same
  empty row in every text part (BAR_TXB).

usage: mkbars.py OUT.inc"""
import argparse
import numpy as np
import mkhbar as Hb
import mkstwheel as St
from mkhbar import row_tokens, sw_fill, sl_fill, H, SWW, TW, SLW


def inc():
    PH, PS = Hb.pieces(), St.pieces()
    assert all((PS['swatch'][y] == PH['swatch'][y]).all() for y in range(H))
    assert all((PS['mark'][v][y] == PH['mark'][v][y]).all() for v in range(11) for y in range(H))
    toks, at = [], {}

    def tid(row):
        t = tuple(row_tokens(row))
        if t not in at:
            at[t] = len(toks); toks.extend(t)
        return at[t]

    def text_rows(P):
        rows = [y for y in range(H) if any((P['text'][f][a][v][y] != Hb.BG).any()
                                           for f in range(3) for a in (0, 1) for v in range(11))]
        return min(rows), max(rows)
    lo = min(text_rows(PH)[0], text_rows(PS)[0]); hi = max(text_rows(PH)[1], text_rows(PS)[1])
    blank = np.full(TW, Hb.BG, dtype=np.uint8)
    for P in (PH, PS):
        for f in range(3):
            for a in (0, 1):
                for v in range(11):
                    for y in list(range(lo)) + list(range(hi + 1, H)):
                        assert (P['text'][f][a][v][y] == blank).all()
    txb = tid(blank)
    assert Hb.PW - Hb.BARX > Hb.W and Hb.BARX > 0        # bar_row's loop never ends on a 0 px part
    padt = tid(np.zeros(Hb.PW - Hb.W - Hb.BARX, dtype=np.uint8))   # each bar row's clear part to the picture's width
    padlt = tid(np.zeros(Hb.BARX, dtype=np.uint8))       # #159: and its clear part before the bar
    clrt = tid(np.zeros(Hb.PW, dtype=np.uint8))          # menu-order: a clear row under the bar (Hb.BOT of them)
    swr = [tid(PH['swatch'][y]) for y in range(H)]
    mk = [tid(PH['mark'][v][y]) for v in range(11) for y in range(H)]
    hgid = sgid = [tid(sw_fill(Hb.SW))] + [tid(sl_fill(Hb.GRAD))] * 3   # hsl-swatches: the swatch's entry, the gradients' windows (hvbars.s)
    # v0.41-a4: the two hints (H / S / L bar "H/S/L [INFO]", Split toning bar "Split Tone [INFO]") as parts: per bar
    # a clear left and right part (one pool entry each) and its word's rows; the INFO key's rows shared (hint_rows)
    hk = [tid(r) for r in Hb.hint_key()]
    hints = []
    for word in (Hb.HINT, St.HINT):
        left, wp, _, right = Hb.hint_layout(word)
        hints.append((left, right, wp.shape[1], tid(np.zeros(left, dtype=np.uint8)), tid(np.zeros(right, dtype=np.uint8)),
                      [tid(r) for r in wp]))
    htx = [tid(PH['text'][f][a][v][y]) for f in range(3) for a in (0, 1) for v in range(11) for y in range(lo, hi + 1)]
    stx = [tid(PS['text'][f][a][v][y]) for f in range(3) for a in (0, 1) for v in range(11) for y in range(lo, hi + 1)]
    assert len(toks) < 65536
    cols = sorted({t >> 4 for t in toks})
    assert len(cols) <= 32
    code = {c: i for i, c in enumerate(cols)}
    bits = 0; nb = 0; pool = bytearray()
    for t in toks:
        bits |= (code[t >> 4] << 4 | (t & 15)) << nb; nb += 9
        while nb >= 8:
            pool.append(bits & 255); bits >>= 8; nb -= 8
    if nb: pool.append(bits & 255)
    pool += b'\0\0'
    # the decoder, as bar_row reads it: each table entry gives back the part's own tokens
    def read(i, width):
        out = []; left = width; p = 9 * i
        while left:
            w = (pool[p >> 3] | pool[(p >> 3) + 1] << 8) >> (p & 7) & 0x1ff
            out.append(cols[w >> 4] << 4 | (w & 15)); left -= (w & 15) + 1; p += 9
            assert left >= 0
        return out
    assert read(swr[0], SWW) == row_tokens(PH['swatch'][0]) and read(htx[7], TW) == list(toks[htx[7]:htx[7] + len(read(htx[7], TW))])
    for y in range(lo, hi + 1):
        assert read(stx[(2 * 22 + 11 + 10) * (hi - lo + 1) + y - lo], TW) == row_tokens(PS['text'][2][1][10][y])
    for (left, right, ww, cl, cr, rows), word in zip(hints, (Hb.HINT, St.HINT)):
        got = [t for y in range(Hb.PAD) for t in read(cl, left) + read(rows[y], ww) + read(hk[y], Hb.KEYW) + read(cr, right)]
        assert got == Hb.hint_tokens(word), word
    hworst = int(Hb.inc(PH).split('.set HB_WORST, ')[1].split()[0])
    sworst = int(St.inc(PS).split('.set ST_WORST, ')[1].split()[0])
    hw = lambda xs: ''.join(' .short ' + ','.join(str(x) for x in xs[i:i + 16]) + '\n' for i in range(0, len(xs), 16))
    bw = lambda xs: ''.join(' .byte ' + ','.join(str(x) for x in xs[i:i + 32]) + '\n' for i in range(0, len(xs), 32))
    return (f'.set HB_WORST, {hworst}\n.set ST_WORST, {sworst}\n.set ST_NONE, {St.NONE}\n'
            f'.set HB_HDR, {int.from_bytes(Hb.GHDR, "little"):#x}\n.set HB_H, {H}\n.set HB_PH, {Hb.PH}\n.set HB_PAD, {Hb.PAD}\n'
            f'.set HB_SLOT0, {Hb.SLOT0}\n.set HB_NSLOT, {Hb.NSLOT}\n.set HB_PALT, {Hb.PAL_TABLE + 4 * Hb.SLOT0:#x}\n'
            f'.set HB_SWF0, {Hb.SWF0}\n.set HB_SWF1, {Hb.SWF1}\n.set HB_SLF0, {Hb.SLF0}\n.set HB_SLF1, {Hb.SLF1}\n'
            f'.set BAR_SWW, {SWW}\n.set BAR_TW, {TW}\n.set BAR_SLW, {SLW}\n'
            f'.set BAR_PADT, {padt}\n.set BAR_PADW, {Hb.PW - Hb.W - Hb.BARX}\n.set BAR_PADLT, {padlt}\n.set BAR_PADLW, {Hb.BARX}\n.set HB_W, {Hb.PW}\n.set BAR_CLRT, {clrt}\n.set HB_BOT, {Hb.BOT}\n'
            f'.set BAR_TX0, {lo}\n.set BAR_TXN, {hi - lo + 1}\n.set BAR_TXB, {txb}\n'
            f'.set HINT_KW, {Hb.KEYW}\n' +
            # the hints' tables in .ext12 (v0.41-a4: .ext15 is full with photo code 2), read by hint_rows (hbar.s)
            '.pushsection .ext12,"ax"\n.balign 4\n' +
            ''.join(f'{n}_hdb:\n .short {l},{r},{ww},{cl},{cr},0\n .long {n}_hw\n' for n, (l, r, ww, cl, cr, _) in zip(('hb', 'st'), hints)) +
            '.balign 2\nhint_key:\n' + hw(hk) + 'hb_hw:\n' + hw(hints[0][5]) + 'st_hw:\n' + hw(hints[1][5]) +
            '.balign 4\n.popsection\n' +
            '.balign 2\nhb_gid:\n' + hw(hgid) + 'st_gid:\n' + hw(sgid) + 'hb_swr:\n' + hw(swr) + 'hb_mk:\n' + hw(mk) +
            'hb_tx:\n' + hw(htx) + 'st_tx:\n' + hw(stx) +
            hv_tables() +
            'bar_cmap:\n' + bw(cols) + 'bar_pool:\n' + bw(list(pool)) + '.balign 4\n')


def hv_tables():
    """hvbars.s's tables: hv_s (per slice, Hue, Saturation: R, G, B before the clamp, s16), hv_dy (per slice and
    Luminance: the change of all three, s16), hv_tint (Split toning's tint per colour 0..12, RGBA), hv_xy (the
    sliders' 3 rectangles on the view's surface: corners in quarter pixels, OpenVG's y up), hv_grad (per slider the
    gradient's x0, y0, x1, y1 in pixels, floats), both for the rear screen and then for the viewfinder, hv_stop (the 11 stops' offsets, floats), hv_f255 (0..255 -> 0..1, floats)."""
    hw = lambda xs: ''.join(' .short ' + ','.join(str(x) for x in xs[i:i + 16]) + '\n' for i in range(0, len(xs), 16))
    lw = lambda xs: ''.join(' .long ' + ','.join(f'{x:#x}' for x in xs[i:i + 8]) + '\n' for i in range(0, len(xs), 8))
    xy, grad = [], []
    for vx, (x, y, w, h) in ((vx, r) for vx in (Hb.VIEW_X, Hb.VIEW_XF) for r in Hb.rects()):   # rear, viewfinder
        X = vx + Hb.BARX + x; Y = Hb.VIEW_H - (Hb.VIEW_Y + Hb.PAD + y + h)
        xy += [4 * X, 4 * Y, 4 * (X + w), 4 * Y, 4 * (X + w), 4 * (Y + h), 4 * X, 4 * (Y + h)]
        grad += [Hb.f32(X), Hb.f32(Y), Hb.f32(X + w), Hb.f32(Y)]
    tint = [(r << 24 | g << 16 | b << 8 | 0xff) for r, g, b in map(St.tint, range(13))]
    return (f'.set HV_N, {len(Hb.rects())}\n.set HV_NB, {Hb.NB}\n.set HV_TENTH, {St.TENTH}\n.set HV_SMIN, {Hb.S_SHOWN_MIN + 5}\n.balign 2\n'
            'hv_s:\n' + hw([v for c in Hb.HV_S for h in c for s in h for v in s]) +
            'hv_dy:\n' + hw([v for c in Hb.HV_DY for v in c]) +
            'hv_xy:\n' + hw(xy) + '.balign 4\nhv_tint:\n' + lw(tint) + 'hv_grad:\n' + lw(grad) + 'hv_stop:\n' + lw([Hb.f32(t) for t in Hb.STOPS]) +
            'hv_f255:\n' + lw(Hb.F255))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('out'); a = ap.parse_args()
    open(a.out, 'w').write(inc())
