---
date: 2026-12-15
status: camera-tested
areas: [tone-colour]
branch: feature/even-hue-steps
issues: [172]
---

## #172 test 3's RAW check: one RAW photo developed per setting, no noise; 21 of 24 at 28.5..31.7 degrees
- Method (owner's question: a check that is less exposed to the set-up): one RAW+JPEG photo of the fine target, then
  RAW Data Edit with Current on that RAW once per setting (the camera develops it with COLOR 1's Hue, our colour hook
  runs there; each copy's XMP carries the setting). Every copy is the same picture: patches no setting reaches moved
  0.00 degrees, against a few degrees of screen drift between separate photos.
- On test 3's table (d99f5377), at +-5 (Hue + / -): Yellow 30.2 / 30.0, Orange 29.8 / 26.5, Orange-red 30.7 / 31.5,
  Red 29.9 / 30.3, Magenta 30.6 / 30.3, Violet 31.2 / 28.5, Blue 30.6 / 30.6, Blue-cyan 26.6 / 31.1, Cyan 30.5 / 30.6,
  Green-cyan 29.7 / 29.0, Green 22.5 / 31.7, Yellow-green 29.4 / 30.8. The separate photos of test 2 / 3 agreed within
  about 4, except where the display's greens drifted (test 2's Green + 39 was drift; here 22.5, test 3's photos 23).
- Within one colour the full and the darker row can differ by up to 20 degrees (Cyan 19..42 at -5): the camera turns
  a colour's dark and bright shades differently; the table evens the mean of the two.
- Test 4 (bf1e8ede): MEASURED = these numbers per 1000 raw (test 2's kept as MEASURED_T2); Green Hue + 690 -> 920,
  Blue-cyan Hue + 730 -> 820, Orange Hue - 650 -> 740 a step, the rest within 5 %. Films' Hue settings: mean change 1.3
  degrees, at most 3.
