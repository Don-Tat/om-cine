---
date: 2026-12-15
status: analysis
areas: [films, looklab]
branch: feature/even-hue-steps
issues: [172]
---

## #172: the films' Hue numbers converted for the even hue steps (LookLab test, not live)
- Owner, 2026-12-15: "Yes, convert all", after a side by side of Kodachrome 64 (today's firmware / even steps, same
  numbers / even steps, converted) rendered with the camera-measured preview (`research/hue-steps/side_by_side.ts`).
- `webapp/scripts/films.py` converts each film's hue at output (as `preview.ts` `hueToEven`: round(|v| x the flat
  firmware's turn / 6), at least 1, within -5..5) and keeps the flat-firmware numbers as `hue_flat` in
  `om3films.json`; GRADED / OWNER stay as made. 8 of 212 settings change: Portra 400 Orange / Blue -2 -> -3, Gold 200
  Magenta +3 -> +4, Kodachrome 64 Orange -4 -> -5, Superia 1600 Orange -4 -> -5, Aerochrome Magenta -4 -> -5, Blue and
  Yellow-green +4 -> +5. Four settings already at +-5 lose some turn (the new range is +-30): CineStill 800T Magenta -5
  (38 -> 30 degrees), Velvia 50 Yellow-green -5 (35 -> 30), Aerochrome Orange +5 (44 -> 30) and Orange-red +5 (39 -> 30).
- LookLab's Export > Firmware has "v0.42 or later (even hue steps)" (Fw 44, the default; owner: "yes, add it"); the
  old top choice is now "v0.41 - v0.41.1". The choice sets the preview's hue steps and which numbers a film gets when
  added or Reset (`hue_flat` before v0.42). Looks already in a list keep their numbers. Still to do: the release's
  FILMS.BIN from these numbers; LookLab not checked in a browser yet (vitest only).
- Preview fix (same day): the first test LookLab set each sector to the camera's single-colour turn divided by the
  model's largest sector weight (2..4x OM3_CAL for Orange, Red, Blue, Green, Violet). Films that set neighbouring
  colours (Portra 160: Orange and Orange-red +1) then turned skin far too much: owner, "these look awful. Like really
  really bad". Now the flat firmware's preview is OM3_CAL unchanged (the preview the films were graded on), and v0.42's
  scales each sector by 6 / its flat turn (the firmware's raw change; the camera's turn follows the raw linearly). With
  the converted numbers, Kodachrome 64, Portra 160 / 400 and Gold 200 render within 1..4 of 255 of today's LookLab.
  The Kodachrome 64 side by side sent before the fix used the wrong preview. Open: OM3_CAL shows a single colour alone
  2..4x weaker than the camera; matching that needs a sector shape fitted to combined settings, not done.
