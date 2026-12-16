---
date: 2026-12-15
status: emulator
areas: [tone-colour]
branch: feature/even-hue-steps
issues: [172]
---

## #172 even hue steps, test 1: a hue table per colour and direction (emulator only, camera test pending)
- The problem: hl_pp wrote raw -1000 x step into every colour's hue field (hl_lut), and the camera turns that by 0..21
  degrees a step depending on the colour (LookLab's OM3_CAL hueDown / hueUp, fitted 2026-11-11 on camera chart shots at
  Hue +-2 and +-3, `2026-11-11-control-panel-preview-fitted-to-the-camera.md`): Yellow and Cyan about 17..21, Orange,
  Blue, Blue-cyan 6..8, Yellow-green 4..6, Green 0 / 3, Violet 0 / 0.1. At the camera's +-5 Yellow and Cyan turn about
  90..100 degrees, Green almost nothing.
- Test 1: `hue_tab` in .ext12 (section 6), 12 rows of 16 halfwords (raw at column step + 7, column 15 padding); hl_pp
  reads it by the record's UI colour w (row 16 w). hl_lut keeps lightness and the record order (perm now at +30). The
  table's address comes from `ht_get` (section 6) behind a SEC_READY gate right before the call: hl_pp already runs
  only after its section-6 check, but static_check's section order wants the gate before each reach into section 6.
  ext1 stays 1724 B (36 free).
- Target 6 degrees a step (30 at +-5; LookLab's Lightroom import treats Lightroom's Hue +-100 as 30 degrees). Raw per
  step = 1000 x 6 / fitted degrees, at most 2100 a step. Red (no chart patch), Violet and Green's Hue - (fits about 0)
  keep 1000 a step until measured. `research/hue-steps/hue_table.py` makes the rows (`--asm`) and lists each film's Hue
  settings before and after (`--films`): 204 settings in 60 of 68 films, 19 of the camera's FILM 1-20; at the same
  numbers the mean change is 2.3 degrees, Yellow / Cyan ones up to 15 (e.g. Yellow -1: 19 -> 6); every film's old turn
  is reachable within +-5 (Yellow -1 -> -3, Cyan +1 -> +4).
- `research/hue-steps/hue_target.py`: a screen target (24 hues 15 degrees apart at three strengths, greys), for the
  colours the chart lacks (Red, Violet, Green-cyan). Test 1's camera shots: each colour at Hue +5 / -5 on it, plus 0.
- om-emu: `hue-lightness-follows-the-look` checks the table per colour (passes; caught on main's build). The colours
  themselves are camera-only. Open for the owner: the range (+-30 proposed), converting the films' Hue numbers, LookLab's
  preview following the firmware version.
