---
date: 2026-12-15
status: camera-tested
areas: [tone-colour, looklab]
branch: feature/even-hue-steps
issues: [172]
---

## #172 test 1 on the camera: the old flat hue steps were already 23..46 degrees at +-5; test 2 from the photos
- Owner's answers (2026-12-15): +-5 = 30 degrees ("30 is good"); convert the films' Hue numbers ("yes we would need to
  convert the film looks").
- Test 1 (fb4b998d, SD card build) on the owner's camera: 27 JPEGs of `hue_target.py`'s screen target (24 hues 15
  degrees apart, full / half / darker rows), plain, all colours +5 and -5, then each colour +5 / -5; the settings of
  each photo read from its XMP (#115). `research/hue-steps/measure.py` finds the patches and gives each one's turn
  against the plain shot (LookLab degrees: the JPEG's Cb / Cr angle; noise about +-1).
- The camera's turn per 1000 raw at a colour's own hue (largest over the full and darker rows): Yellow 8.2 / 6.5
  (Hue - / +), Orange 7.9 / 7.7, Orange-red 7.1 / 9.0, Red 5.4 / 5.5, Magenta 6.9 / 6.6, Violet 7.3 / 7.3, Blue
  8.4 / 7.6, Blue-cyan 7.3 / 4.6, Cyan 8.8 / 9.2, Green-cyan 6.2 / 5.8, Green 6.7 / 6.7, Yellow-green 7.6 / 6.7. Linear
  as far as one raw per colour shows (Green at 5000 and 10350 gave the same per 1000). So the old flat 1000 a step gave
  **23..46 degrees at +-5** (most 27..42). Violet and Red do move (no earlier data: no chart patch).
- **LookLab's OM3_CAL hueDown / hueUp (0..21 a step) are the preview model's sector settings, not a colour's turn**:
  its normalised overlapping windows share each patch between sectors, so Yellow's 19 shows as about 8 on a colour.
  Test 1's table, built on them, came out uneven (Yellow +-12, Cyan 9..14, Green +69, Yellow-green -63). Whether
  LookLab's preview itself is off for hue is a separate check (its fit was made on chart patches).
- Where each colour acts (full row, 15-degree target hues): Yellow 45..60, Orange 0..45, Orange-red 345..15, Red 330
  only, Magenta 300..330, Violet 270..315, Blue 225..270, Blue-cyan 210..240, Cyan 165..210, Green-cyan 150..180, Green
  90..150, Yellow-green 60..135. Narrow ones (Red, Blue-cyan, Cyan) may peak between two patches: test 2's target
  (`hue_target.py --fine`, 48 hues 7.5 degrees apart) samples twice as finely. All colours at +-5 turn 13..73 degrees
  depending on the hue: overlapping colours add up.
- Test 2 (4d6c31e9): raw per step = 6000 / the measured turn per 1000 (`hue_table.py` MEASURED), 660..1300. Film Hue
  settings would change by 1.3 degrees on average, 3 at most; converting the numbers would change 3 of 204 settings.
- SDLOAD.TXT after the copy: "the start before: step 12 ... heartbeats 0 ... locked 30969 us" (a 31 ms lock at a
  start before this one); asked the owner whether the camera restarted once.
