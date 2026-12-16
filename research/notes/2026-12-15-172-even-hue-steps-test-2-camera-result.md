---
date: 2026-12-15
status: camera-tested
areas: [tone-colour]
branch: feature/even-hue-steps
issues: [172]
---

## #172 test 2 on the camera: most colours near 30 degrees at +-5; test 3 corrects five
- Test 2 (4d6c31e9, table from test 1's photos) on the owner's camera, `hue_target.py --fine` (48 hues 7.5 degrees
  apart, a full and a darker row each), M mode: plain, each colour at Hue +5 / -5, plain, Hue +-2 on Yellow, Red,
  Green-cyan and Yellow-green, plain (3 of 36 blurred or moved; `measure.py` skips them and compares each shot with the
  nearest plain one).
- At +-5 (target 30; mean of the full and the darker row's largest turn, LookLab degrees): Yellow 32 / 28 (Hue + / -),
  Orange 35 / 35, Orange-red 26 / 24, Red 32 / 31, Magenta 33 / 33, Violet 28 / 30, Blue 29 / 30, Blue-cyan 53 / 28,
  Cyan 26 / 22, Green-cyan 29 / 28, Green 39 / 28, Yellow-green 31 / 27. Hue +-2 gave 2/5 of +-5 within about 2
  degrees: linear in raw. The display's greens drifted up to about 10 degrees between plain shots, so a few degrees is
  noise.
- The finer target found the narrow colours' peaks the 15-degree target missed: Blue-cyan Hue + turns 8.2 per 1000
  raw, not 4.6, so test 2 (1300 a step) overshot. With the old flat 1000 a step, by test 2's numbers, +-5 turned 28..46
  degrees.
- Test 3 (d99f5377): MEASURED = test 2's numbers (per 1000 raw; test 1's kept as MEASURED_T1), raw 650..1080 a step.
  Films' Hue settings, same numbers: mean change 1.5 degrees, at most 6.
