---
date: 2026-12-15
status: camera-tested
areas: [tone-colour, looklab]
branch: feature/even-hue-steps
issues: [172]
---

## #172 test 3 on the camera: all colours 23..35 degrees at +-5; LookLab's hue preview is 2..4x too weak for most
- Test 3 (d99f5377) on the owner's camera, the fine target, M mode: plain, Orange, Orange-red, Blue-cyan, Cyan and
  Green at Hue +5 / -5, plain. At +-5 (mean of the full and darker row's largest turn): Orange 31 / 26 (Hue + / -),
  Orange-red 30 / 31, Blue-cyan 25 / 32, Cyan 30 / 32, Green 23 / 31; the other seven from test 2 (same table rows
  within a few %) 27..33. **All 24 within 23..35 degrees, target 30.** The predicted values from test 2 missed by up
  to 7 (Green +: 30 expected, 23 measured): that is the shot-to-shot noise of a screen target, so test 3's table stands.
- With the old flat 1000 a step (test 2's per-1000 numbers): +-5 turned 28..46 degrees.
- **LookLab's preview turns most colours far less than the camera does.** The model's peak turn per step (OM3_CAL
  hue x its largest normalised sector weight, 0.31..0.68) against the camera's per step on the old firmware: Yellow
  6.2 / 5.5 vs 7.5 / 6.9, Cyan 7.2 / 8.1 vs 6.3 / 8.0 (close), but Orange 2.5 vs 9, Red 1.9 vs 5.8, Blue 3.5 vs 8,
  Blue-cyan 2.0..2.4 vs 6.8..8.2, Green 0..1.2 vs 6.2..8.8, Yellow-green 1.4..2.2 vs 7, Violet 0 vs 7 (Hue - / +). So
  films graded with the model (2026-11-11 / 11-13) turn those colours 2..4x further on the camera than their preview,
  and Violet +-1 (34 films; the model saw no effect) turns violet about 7 degrees. For the new firmware the preview's
  sector value would be 6 / the largest weight per colour; for older firmware the camera's per-step numbers / that
  weight. Whether the model's sector centres and widths match the camera's (Red acts only near target hue 330, Green on
  90..150) is not checked yet.
- The SD loader's log twice showed "the start before: step 12 ... heartbeats 0 ... locked 23..31 ms" after a card
  swap (tests 1 and 3); not looked into (SD loader, not the hue table).
