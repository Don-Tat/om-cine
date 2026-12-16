#!/usr/bin/env python3
"""#172: a hue test picture to show full screen and photograph (the colour chart has no Red, Violet or Green-cyan).
24 hues 15 degrees apart (HSV hue of sRGB) in three rows (full colour, half saturation, darker), a grey row, and white
corner marks. --fine: 48 hues 7.5 degrees apart (four blocks of 12, each a full-colour and a darker row), for the
narrow colours (test 2). usage: hue_target.py [--fine] OUT.png [WIDTH HEIGHT]"""
import colorsys, sys
from PIL import Image, ImageDraw
args = sys.argv[1:]
fine = '--fine' in args
args = [a for a in args if a != '--fine']
out = args[0]
W, H = (int(args[1]), int(args[2])) if len(args) > 2 else (2560, 1600)
img = Image.new('RGB', (W, H), (0, 0, 0))
d = ImageDraw.Draw(img)
m, cols, rows = int(W * 0.06), 12, 8                       # 24 hues as two halves of 12, each in 3 rows; + greys
cw, ch = (W - 2 * m) / cols, (H - 2 * m) / rows
rowdef = [(1.0, 1.0), (0.5, 1.0), (1.0, 0.6)]              # (saturation, value)
if fine:
    rowdef = [(1.0, 1.0), (1.0, 0.6)]
for half in range(0 if fine else 2):
    for r, (s, v) in enumerate(rowdef):
        for c in range(cols):
            h = (half * 12 + c) * 15 / 360
            rgb = tuple(round(255 * x) for x in colorsys.hsv_to_rgb(h, s, v))
            y = m + (half * 4 + r) * ch
            x = m + c * cw
            d.rectangle([x + cw * 0.12, y + ch * 0.12, x + cw * 0.88, y + ch * 0.88], fill=rgb)
for blk in range(4 if fine else 0):
    for r, (s, v) in enumerate(rowdef):
        for c in range(cols):
            rgb = tuple(round(255 * x) for x in colorsys.hsv_to_rgb((blk * 12 + c) * 7.5 / 360, s, v))
            y, x = m + (blk * 2 + r) * ch, m + c * cw
            d.rectangle([x + cw * 0.12, y + ch * 0.12, x + cw * 0.88, y + ch * 0.88], fill=rgb)
for half in range(0 if fine else 2):
    y = m + (half * 4 + 3) * ch
    for c in range(cols):
        g = round(255 * (c + half * 12) / 23)
        x = m + c * cw
        d.rectangle([x + cw * 0.12, y + ch * 0.12, x + cw * 0.88, y + ch * 0.88], fill=(g, g, g))
cx, cy, r = W // 2, H // 2, 14                             # a small white cross in the middle (in the gap), to focus on
d.rectangle([cx - r, cy - 1, cx + r, cy + 1], fill=(255, 255, 255))
d.rectangle([cx - 1, cy - r, cx + 1, cy + r], fill=(255, 255, 255))
k = m // 2
for x, y in ((0, 0), (W - k, 0), (0, H - k), (W - k, H - k)):
    d.rectangle([x, y, x + k - 1, y + k - 1], fill=(255, 255, 255))
img.save(out)
