#!/usr/bin/env python3
"""The 12-colour chart behind data/chart.json and data/lightroom.json: one bar per camera colour in wheel order from
Yellow, then a grey and a white one, with black gaps. Photograph it full screen, or edit the PNG in Lightroom.
collect_patches.py reads both. For the camera's colour areas use research/hue-steps/hue_target.py --fine instead.
--levels: one row of bars for each saturation in LEVELS, weakest at the top, to see how a film's saturation changes
with a colour's own (compare.py reads it by area, not by bar).

usage: sl_target.py [--levels] OUT.png [WIDTH HEIGHT]   (default 2560 x 1600)"""
import colorsys, sys
from PIL import Image, ImageDraw

HUES = [60, 35, 15, 355, 320, 280, 235, 205, 180, 155, 120, 85]
SATURATION, VALUE, GREY, WHITE = .75, .85, .5, 1
LEVELS = [.25, .5, .75, 1]
CELLS = len(HUES) + 2
MARGIN, GAP = .04, .1         # around the bars, of the width; on each side of a bar, of its cell


def main(out, width=2560, height=1600, levels=(SATURATION,)):
    img = Image.new('RGB', (width, height))
    draw = ImageDraw.Draw(img)
    m = int(width * MARGIN)
    cw, ch = (width - 2 * m) / CELLS, (height - 2 * m) / len(levels)
    for row, s in enumerate(levels):
        colours = [colorsys.hsv_to_rgb(h / 360, s, VALUE) for h in HUES] + [(GREY,) * 3, (WHITE,) * 3]
        y = m + row * ch
        for i, colour in enumerate(colours):
            x = m + i * cw
            draw.rectangle([x + cw * GAP, y + ch * GAP, x + cw * (1 - GAP), y + ch * (1 - GAP)], tuple(round(255 * v) for v in colour))
    img.save(out)


if __name__ == '__main__':
    args = sys.argv[1:]
    levels = LEVELS if args[:1] == ['--levels'] else (SATURATION,)
    args = args[1:] if args[:1] == ['--levels'] else args
    if len(args) not in (1, 3):
        sys.exit(__doc__)
    main(args[0], *map(int, args[1:]), levels=levels)
