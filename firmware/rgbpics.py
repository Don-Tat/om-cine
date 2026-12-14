#!/usr/bin/env python3
"""Pictures for the RGB curves page (feature/rgb-curves), drawn from scratch (DejaVu Sans Condensed, a free font) in
the camera's OSD text style; no camera graphics are copied.

The page is the camera's Highlight & Shadow page in a mode of ours; its header labels, guide and our row's left cell
are on layers whose palettes have true colours (7 dark edge, 10 white, 11 / 12 soft, 122 red, 40 green, 53 blue: an
om-emu stripe test of the left column showed 105 and 125 not blue, as the owner saw on the camera in test 1);
the curves themselves are drawn by the firmware at run time (cv_draw) on the curve layer.
- 38 x 30 header label (the size of the camera's "Sh" / "Hi"): "Pt".
- a 2 x 2 clear picture (the camera's curve halves while our page shows).
- colour menu test 7 (spec section 4): white "Sat", "Hue", "Level" header labels, the colour's name ("Red", "Green",
  "Blue") for the header's middle; the "Mix" row cell; clear pictures for the header's middle and RGB's right sign.
  menu-order: the pages' titled guides, the curve pages' graph, the Mix page's wheel; and mixtables(): the Mix page's
  direction tables (editor's colourmix.inc).
usage: rgbpics.py [--preview PNG]     (build.py imports streams())"""
import argparse, os, sys
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mkicons
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'card'))
import mkguides

RED, GREEN, BLUE, WHITE, EDGE = 122, 40, 53, 10, 7   # test 2: blue 53 (105 / 125 do not show blue: camera, om-emu)


def letters(parts, w, h, cap, base, gap=1, maxw=None, sx=1.0):
    """parts = [(text, fill index)] side by side, centred: fill where coverage >= 0.45, a dark edge round the ink"""
    covs = [(mkicons.word(t, cap, maxw or w, sx)[0], mkicons.word(t, cap, maxw or w, sx)[1], f) for t, f in parts]
    total = sum(c.shape[1] for c, _, _ in covs) + gap * (len(covs) - 1)
    x = (w - total) // 2
    px = np.zeros((h, w), dtype=np.uint8)
    ink = np.zeros((h, w), dtype=bool)
    for c, b, f in covs:
        y0 = int(round(base - b))
        for yy in range(c.shape[0]):
            for xx in range(c.shape[1]):
                Y, X = y0 + yy, x + xx
                if 0 <= Y < h and 0 <= X < w and c[yy, xx] >= 0.45:
                    px[Y, X] = f; ink[Y, X] = True
        x += c.shape[1] + gap
    from scipy import ndimage
    e = ndimage.distance_transform_edt(~ink)
    px[(e > 0) & (e <= 2.0)] = EDGE
    return px


def label(parts):
    return letters(parts, 38, 30, 23, 26)


def info_key():
    """five-point curve test 8 (owner, camera c7: "the text on all the Info icons looks different"): the [INFO] key
    measured on the camera's own "Mid [INFO]" guide in om-emu (not copied: drawn here from the measures). White key
    60 x 36 (mkguides' was 62 x 36) in a 2 px dark line; "INFO" in the regular face (mkguides' is bold), 26 px tall,
    the letters 3 / 15 / 12 / 15 px wide with 2 / 2 / 3 px between. -> (50 x 64 palette array, its width)"""
    from scipy import ndimage
    H, KW = 50, 64
    S = 4
    im = Image.new('L', (KW * S, 40 * S), 0)
    from PIL import ImageDraw
    ImageDraw.Draw(im).rounded_rectangle((0, 0, KW * S - 1, 40 * S - 1), radius=3 * S, fill=255)
    full = np.zeros((H, KW + 2), dtype=bool); full[5:45, 1:KW + 1] = np.array(im.resize((KW, 40), Image.LANCZOS)) > 128
    img = np.zeros((H, KW + 2), dtype=np.uint8)
    e = ndimage.distance_transform_edt(~full)
    img[(e > 0) & (e <= 1.0)] = 9
    inner = ndimage.binary_erosion(full, iterations=2)
    img[full] = 7; img[inner] = 10
    for fs in range(14, 50):
        r = np.nonzero((mkguides.raster('H', fs, 1.0) > 128).any(axis=1))[0]
        if r.max() - r.min() + 1 >= 26: break
    x = 1 + 2 + 4                                 # the key's line, then 4 px of white
    for ch, w, gap in (('I', 3, 2), ('N', 15, 2), ('F', 12, 3), ('O', 15, 0)):
        a = mkguides.raster(ch, fs, 1.0)
        cols = np.nonzero((a > 128).any(axis=0))[0]; a = a[:, cols.min():cols.max() + 1]
        rows = np.nonzero((mkguides.raster('H', fs, 1.0) > 128).any(axis=1))[0]
        a = a[rows.min() - 1:rows.max() + 2]      # the O's overshoot, a row each way
        a = np.array(Image.fromarray(a.astype(np.uint8)).resize((w, a.shape[0]), Image.LANCZOS)).astype(int)
        y0 = 25 - a.shape[0] // 2
        reg = img[y0:y0 + a.shape[0], x:x + w]
        reg[a > 110] = 7
        reg[(a > 40) & (a <= 110) & (reg == 10)] = 11
        x += w + gap
    return img


def guide5(word):
    """the H&S row's own guides ("Sh/Hi [INFO]", "B/W [INFO]") drawn to the camera's "Mid [INFO]": the word a little
    heavier than mkguides' (the camera's stems are 4 px), then info_key 5 px after it"""
    a, fs, sq = mkguides.fit(word)
    a0 = mkguides.raster(word[0], fs, sq); base = np.nonzero((a0 > 128).any(axis=1))[0].max()
    a = np.maximum(a, np.pad(a, ((0, 0), (1, 0)))[:, :-1])   # every stem 1 px wider (3 -> 4, the camera's)
    fill = a > 128; soft = (a > 40) & ~fill
    h, w = fill.shape
    key = info_key()
    lay = np.zeros((50, 2 + w + 3 + key.shape[1]), dtype=np.uint8)
    shift = 40 - base
    for y in range(h):
        yy = y + shift
        if 0 <= yy < 50:
            lay[yy, 2:2 + w][fill[y]] = 10
            lay[yy, 2:2 + w][soft[y]] = 11
    g = mkguides.edge(lay == 10, lay == 11)
    g[:, 2 + w + 3:] = key
    assert g.shape[1] <= 160, g.shape
    return g


TITLE_H, GUIDE_H = 70, 50      # menu-order: the curve pages' guide with "Curves" over it (rgbcurves.inc CV_GD*)
TITLE_BASE = 35                # the title's baseline in its TITLE_H rows (screen y 493)


def titled(word, g):
    """menu-order: guide g (50 rows) under a title in the camera's title style (card/mkrowpage.py: regular weight, 34
    rows with its ascenders, its baseline 35 rows below the top, screen y 493 as the camera's "Sharpness"), both
    centred: the guide's object is grown TITLE_H rows up on the curve pages, its frame (another object) left as is"""
    import mkrowpage
    t = np.zeros((TITLE_H, 300), dtype=np.uint8)
    if mkrowpage.CAMERA_TITLE:        # #159: the title drawn by the camera (rowtitle.s), its rows left clear
        t = np.zeros((TITLE_H, 2), dtype=np.uint8)
    else:
        mkrowpage.put_text(t, word, mkrowpage.TITLE_CAP, 10, TITLE_BASE)
        cols = np.nonzero(t.any(axis=0))[0]
        t = t[:, cols.min():cols.max() + 1]
    w = max(g.shape[1], t.shape[1])
    w += (w - g.shape[1]) % 2                     # the guide keeps its place: both margins equal
    out = np.zeros((TITLE_H + GUIDE_H, w), dtype=np.uint8)
    x = (w - t.shape[1]) // 2
    out[:TITLE_H, x:x + t.shape[1]] = t
    x = (w - g.shape[1]) // 2
    out[TITLE_H:, x:x + g.shape[1]] = g
    return out


ORANGE = 34                   # colour menu (test 7): the cells' red-orange (the left column's 34, as the page's red dot)


def _disc(px, cx, cy, r, c):
    for y in range(int(cy - r - 1), int(cy + r + 2)):
        for x in range(int(cx - r - 1), int(cx + r + 2)):
            if 0 <= y < px.shape[0] and 0 <= x < px.shape[1] and (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 <= r * r:
                px[y, x] = c


def _line(px, pts, c, wd):
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = int(max(abs(x1 - x0), abs(y1 - y0)) * 3) + 1
        for i in range(n + 1):
            _disc(px, x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n, wd / 2, c)


def small_label(t, fill, cap=17, maxw=30):
    """colour mix test 2 (owner: "the words sat and hue get cut off"): the camera shows a header label in a 38 px box
    (a wider picture is cut there too, om-emu), so "Sat" / "Hue" are drawn smaller to fit it whole: ink inside 2..35"""
    a = letters([(t, fill)], 38, 30, cap, 26, maxw=maxw, sx=0.92)
    cols = np.nonzero(a.any(axis=0))[0]
    assert cols.min() >= 2 and cols.max() <= 35, (t, cols.min(), cols.max())
    return a


def name_label(t, fill, cap=20):
    """colour menu (test 7, spec section 4): the colour in its colour in the header's middle slot (the camera's "Mid"
    label place, a 50 px box), ink inside 2..47. v0.30 (owner: "lets make it just say R, G, B in the same colors but
    slightly bigger text"): the letter at cap 20 (the words "Red" / "Green" / "Blue" were cap 16, squeezed).
    Test 11 (owner: "center the r,g,b ... its off center"): the box (the layout record's, the same on the camera) sits
    at x 655..704 and the page's middle (the panel 542..845, the midpoint of the two values too) at 693.5 (om-emu), so
    the letter is centred at the box's column MID_CX, not its middle (it was 14 px left); ink inside the box's 50."""
    a = letters([(t, fill)], round(2 * MID_CX) + 1, 30, cap, 26, maxw=42)[:, :50]   # + 1: its centring floors
    cols = np.nonzero(a.any(axis=0))[0]
    assert cols.min() >= 2 and cols.max() <= 49, (t, cols.min(), cols.max())
    return a


MID_CX = 38.5                 # test 11: the header's middle (x 693.5) less the middle label box's left edge (x 655)


def mixcell():
    """the Mix row's cell (colour menu, test 7): a small picture of its page, a thin grey ring with spokes to three
    dots, red-orange (top, larger), green (lower right), blue (lower left)"""
    import math
    px = np.zeros((76, 100), dtype=np.uint8)
    cx, cy, R = 50, 38, 19
    for y in range(76):
        for x in range(100):
            if abs(math.hypot(x + 0.5 - cx, y + 0.5 - cy) - R) <= 1.0:
                px[y, x] = 97
    for ang, c, r in ((-90, ORANGE, 6.0), (30, GREEN, 4.6), (150, BLUE, 4.6)):
        ex, ey = cx + R * math.cos(math.radians(ang)), cy + R * math.sin(math.radians(ang))
        _line(px, [(cx, cy), (ex, ey)], c, 2.0)
        _disc(px, ex, ey, r + 1.3, 7)
        _disc(px, ex, ey, r, c)
    return px


TINT0 = 32                    # menu-order: the RGB pages' tints, palette entries TINT0 (above the diagonal) and TINT0 + 1,
                              # set for the page's colour at run time (rgbcurves.inc cv_tset); build.py writes red's
TINTS = ((0xff3030, 0x30ffff), (0x30ff30, 0xff30ff), (0x3c78ff, 0xffff30))   # R, G, B: toward the colour, its complement
GRAPH_ARGB = 0x99282828       # the camera graph's grey (curve layer entry GREY), the tints' base and alpha
TALPHA = 0x50                 # each tint the camera's graph grey moved this far (of 255) toward its colour
GRAPH_W, GRAPH_IN = 304, 2    # the camera's graph: 304 x 304 at (542, 148), a 2 px outline round the 300 x 300 inside
GRID, GREY = 20, 19           # its outline and grid lines' entry, its inside's (om-emu: luma 102 and 29)


def tint_argb():
    """the graph's tints (ARGB), above / below the diagonal, for R, G, B (the graph's grey moved TALPHA toward each
    colour, its alpha kept) and the Tone page (the grey itself)"""
    g = GRAPH_ARGB
    return [(g & 0xff000000) | sum(((g >> k & 255) + (((rgb >> k) & 255) - (g >> k & 255)) * TALPHA // 255) << k
                                   for k in (0, 8, 16)) for pair in TINTS for rgb in pair] + [g, g]


def rgb_graph():
    """menu-order: the curve pages' graph, shown in place of the camera's grey one (picture 4145, rgbcurves.inc): the
    camera graph's outline and grid lines every 75 px; inside, above the diagonal entry TINT0, below TINT0 + 1, set for
    the page (cv_tset): the colour's tints, the Tone page's grey. One picture for the four pages. The curve picture
    draws the diagonal and the curve over it."""
    px = np.full((GRAPH_W, GRAPH_W), GRID, dtype=np.uint8)
    y, x = np.mgrid[0:300, 0:300]
    inner = np.where(x + y < 299, TINT0, TINT0 + 1).astype(np.uint8)
    inner[[75, 150, 225], :] = GRID
    inner[:, [75, 150, 225]] = GRID
    px[GRAPH_IN:GRAPH_IN + 300, GRAPH_IN:GRAPH_IN + 300] = inner
    return px


def pictures():
    """(name, palette index array) in the order of the firmware's cv_pic table. Colour menu (test 7, spec section 4):
    entries 7..12 are the header's white "Sat", "Hue", "Level" and the middle slot's "R", "G", "B" (v0.30). Entries
    1..3, 5 and 6 (the old "R" / "G" / "B" labels, "Color [INFO]" guide and RGB row cell) are retired.
    """
    gone = ('retired', np.zeros((2, 2), dtype=np.uint8))   # menu-order: an entry nothing asks for, kept for the numbering
    return [('blank', np.zeros((2, 2), dtype=np.uint8)),
            gone, gone, gone, ('Pt', label([('Pt', WHITE)])), gone, gone] + \
           [('Sat', small_label('Sat', WHITE)), ('Hue', small_label('Hue', WHITE)),
            ('Level', small_label('Level', WHITE, cap=14, maxw=30))] + \
           [(n + ' mid', name_label(n, c)) for n, c in (('R', RED), ('G', GREEN), ('B', BLUE))] + \
           [('Mix cell', mixcell())] + \
           [('clear 50 x 34', np.zeros((34, 50), dtype=np.uint8))] + \
           [('clear 14 x 30', np.zeros((30, 14), dtype=np.uint8))] + \
           [('guide Tone', titled('Curves', guide5('Tone')))] + \
           [('graph', rgb_graph())] + \
           [('guide ' + n, titled('Curves', guide5(n))) for n in ('Red', 'Green', 'Blue')] + \
           [('Mix guide ' + n, titled('Color Mix', guide5(n))) for n in ('Red', 'Green', 'Blue')] + \
           [('Mix wheel', mix_wheel())]
    # 16 the Tone page's guide, 17 the curve pages' graph, 18..20 the RGB pages' guides, 21..23 the Mix
    # page's (menu-order: each names its page's colour, as "Tone"), 24 the Mix page's wheel


def streams():
    out = []
    for name, a in pictures():
        h, w = a.shape
        out.append((name, w, h, mkicons.encode11(bytes(a.flatten().tolist()), w, h)))   # no run past a row's end
    return out


MX_ANG = (-90, 30, 150)      # the Mix page: red at the top; clockwise yellow, green, cyan, blue, purple (screen y down)
MX_DEG = 5                    # degrees a hue step
MXR = 98                      # the ring's radius (editor's MXR); centre 150, 150 (menu-order: was 90)
MX_RS = 5                     # the radius a strength step (editor's MXR + MXRS s; menu-order: was 4, the wheel
                              # as tall as the curve graph: the +7 ring at 133, the chosen dot (16) to the box's edge)
MX_RINGS = (MXR - 7 * MX_RS, MXR, MXR + 7 * MX_RS)   # menu-order: strength -7, 0, +7


WHEEL0 = 34                   # menu-order: the Mix wheel's thirds, curve layer entries WHEEL0 + R / G / B (build.py)
WHEEL_ALPHA = 0x55            # the thirds' alpha: more see-through than the graph's 0x99, so the dim dots stand out


def wheel_argb():
    """the Mix wheel's thirds (ARGB), R, G, B: the RGB graph's tint toward each colour, at WHEEL_ALPHA"""
    return [WHEEL_ALPHA << 24 | t & 0xffffff for t in tint_argb()[0:6:2]]


def mix_wheel():
    """menu-order: the Mix page's wheel, shown in the graph's place (picture 4145, rgbcurves.inc): on the graph's 304 x
    304, centre (152, 152), each colour's third (MX_ANG +- 60) out to the outer ring in its tint (as the RGB graph's
    toward it), three 1 px grey rings as the curve grid (strength -7, 0, +7), the splits between the colours to the outer ring, each colour's
    start mark and the centre. The spokes and dots are drawn live over it (colourmix.inc mx_line)."""
    import math
    c0 = GRAPH_IN + 150
    y, x = np.mgrid[0:GRAPH_W, 0:GRAPH_W] + 0.5 - c0
    d, a = np.hypot(x, y), np.degrees(np.arctan2(y, x))
    third = np.argmin([np.abs((a - m + 180) % 360 - 180) for m in MX_ANG], axis=0)
    px = np.where(d <= MX_RINGS[-1] + 1.5, WHEEL0 + third, 0).astype(np.uint8)
    for r in MX_RINGS:
        px[np.abs(d - r) <= 0.5] = GRID
    pt = lambda ang, r: (c0 + r * math.cos(math.radians(ang)), c0 + r * math.sin(math.radians(ang)))
    for m in MX_ANG:
        _line(px, [pt(m + 60, 0), pt(m + 60, MX_RINGS[-1])], GRID, 1.2)   # the split after colour m: 1 to 2 px, the centre on a pixel corner
        _line(px, [pt(m, MXR - 9), pt(m, MXR + 9)], GRID, 1.2)            # its start mark
    px[c0 - 1:c0 + 2, c0 - 1:c0 + 2] = GRID
    return px


def mixtables():
    import math
    ux = [round(1024 * math.cos(math.radians(MX_ANG[j] + MX_DEG * h))) for j in range(3) for h in range(-7, 8)]
    uy = [round(1024 * math.sin(math.radians(MX_ANG[j] + MX_DEG * h))) for j in range(3) for h in range(-7, 8)]
    assert len(ux) == 45 and MX_RINGS[-1] + 2 < 150
    return [' .balign 4', 'mx_ux:', ' .short ' + ', '.join(map(str, ux)), 'mx_uy:', ' .short ' + ', '.join(map(str, uy)),
            ' .balign 4']


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--preview')
    a = ap.parse_args()
    COL = {0: (40, 40, 40), 7: (0, 0, 0), 9: (30, 30, 30), 10: (254, 254, 254), 11: (170, 170, 170), 12: (85, 85, 85),
           RED: (255, 1, 1), GREEN: (0, 255, 0), BLUE: (40, 44, 205), 125: (0, 0, 254), 34: (253, 104, 0), 97: (147, 147, 147)}
    for name, w, h, s in streams():
        print(name, w, h, len(s))
    if a.preview:
        pics = pictures(); W = sum(p.shape[1] + 10 for _, p in pics); H = max(p.shape[0] for _, p in pics)
        im = Image.new('RGB', (W, H), (40, 40, 40)); x = 0
        for _, p in pics:
            rgb = np.array([[COL.get(int(v), (255, 0, 255)) for v in row] for row in p], dtype=np.uint8)
            im.paste(Image.fromarray(rgb), (x, 0)); x += p.shape[1] + 10
        im.resize((W * 3, H * 3), Image.NEAREST).save(a.preview)
