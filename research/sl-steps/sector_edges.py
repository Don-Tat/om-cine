#!/usr/bin/env python3
"""The camera's 12 stock colour areas: the constants, and a check of them against the decoded firmware.

Per UI colour (slot 0 Yellow .. 11 Yellow-green): START and LENGTH of its hue area (full circle = 32768), and what one
Saturation step is worth: SAT_STEP (Saturation +, Saturation -) x SAT_GAIN / 256 / 5. All from the 12 records at
0x606ba608 (28 bytes) and the pointer table at 0x606d413c, as the colour builder 0x60518381 reads them.
usage: sector_edges.py [DECODED_MAIN_BLOCK]   (prints the areas; with the decoded block, compares every constant)"""
import math, struct, sys

CIRCLE = 32768
NAMES = ['Yellow', 'Orange', 'Orange-red', 'Red', 'Magenta', 'Violet', 'Blue', 'Blue-cyan', 'Cyan', 'Green-cyan',
         'Green', 'Yellow-green']
START = [12197, 9466, 8192, 6736, 3095, 30401, 28945, 27489, 24212, 20753, 16111, 15019]
LENGTH = [3823, 5461, 3959, 2685, 5006, 9057, 6872, 2867, 4642, 6690, 8055, 5643]
SAT_STEP = [(240, 385), (240, 385), (240, 395), (256, 493), (369, 513), (328, 395),
            (382, 385), (382, 385), (300, 395), (615, 395), (400, 395), (656, 395)]
SAT_GAIN = [240, 240, 240, 240, 156, 156, 156, 156, 240, 156, 156, 156]
RECORD_SLOT = [0, 2, 4, 6, 8, 10, 1, 3, 5, 7, 9, 11]      # record r is this UI colour
MAIN_BASE, RECORDS, RECORD_SIZE, STEP_POINTERS = 0x60021020, 0x606ba608, 28, 0x606d413c


def deg(v):
    return v * 360 / CIRCLE


def angle(rgb):
    """Hue as the angle in the JPEG's Cb / Cr plane, degrees."""
    r, g, b = rgb
    return math.degrees(math.atan2(.5 * r - .4187 * g - .0813 * b, -.1687 * r - .3313 * g + .5 * b)) % 360


def place(slot, a):
    """Where angle a sits in the slot's area: 0 at its start, 1 at its end, None outside."""
    t = ((a - deg(START[slot])) % 360) / deg(LENGTH[slot])
    return t if t <= 1 else None


def stock(path):
    """(START, LENGTH, SAT_STEP, SAT_GAIN) read from the decoded main block."""
    block = open(path, 'rb').read()
    get = lambda fmt, at: struct.unpack_from(fmt, block, at - MAIN_BASE)
    out = [[None] * 12 for _ in range(4)]
    for r, s in enumerate(RECORD_SLOT):
        rec = RECORDS + RECORD_SIZE * r
        out[0][s], out[1][s] = get('<2H', rec)
        out[2][s] = get('<2H', get('<I', STEP_POINTERS + 4 * r)[0])
        out[3][s] = get('<H', rec + 14)[0]
    return out


def main():
    for ring in (0, 1):
        for s in sorted(range(ring, 12, 2), key=lambda s: START[s]):
            print(f'ring {ring}  {NAMES[s]:13} {deg(START[s]):6.1f} to {deg(START[s] + LENGTH[s]) % 360:6.1f}')
    if len(sys.argv) > 1:
        same = stock(sys.argv[1]) == [START, LENGTH, SAT_STEP, SAT_GAIN]
        print('firmware:', 'all constants match' if same else f'DIFFERENT {stock(sys.argv[1])}')
        sys.exit(not same)


if __name__ == '__main__':
    main()
