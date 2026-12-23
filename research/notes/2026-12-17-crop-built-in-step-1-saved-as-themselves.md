---
date: 2026-12-17
status: emulator
areas: [crop, start-up]
branch: feature/crop-built-in
issues: [204, 197, 105, 83]
---

## Crop modes built-in, step 1 (cb1): 5:4 / XPan / 21:9 saved as themselves
- **Why (#204):** the crops were half built in. Sizes, RAW frame, live view, menus and panels had table rows
  (`firmware/crop.py`), but the camera never saved 5 / 6 / 7. We saved a stock ratio plus a 'CR' tag at M + 0x39FF0 and
  put the crop back after start-up (cr_sin / cr_sinr / cr_sbuf / cr_el / cr_hp / cr_rst / cr_chk / cr_sv, the store
  hooks at 0x60061183 / 0x6006120e). That restore raced the camera's start-up: #83, #105, and the held half-press at
  switch-on that dropped XPan to 16:9 again (v0.42-beta). It was the 2026-11-13 choice "start-up untouched", not a
  technical limit.
- **Inventory (analysis):** 143 candidate sites for setting 269 / key 0x3081 in stock 1.1, about 93 real reads; about
  60 real ratio-keyed lists in 24 groups (crop.py extends 8). No crash or freeze path: a lookup without a crop row
  keeps an old value, draws nothing, or falls back to 4:3 / a default. Our build already starts fine with 5 / 6 / 7
  saved (every reader at start-up has rows).
- **cb1:** the whole save / restore and both store hooks removed (`hooks.json` entries hook_crb / hook_crs removed by
  hand: a hook removal, those stock bytes are back to stock); cr_on and its seven gates gone; the log line is now
  "CROP MODES (built-in 1): Image Aspect now N; ...". A crop saved the old way (16:9 + tag) comes up once as 16:9
  (owner's choice). .ext12 128504 / 131072 (2.5 KB free, was 488 B).
- **Tests:** the crop start-up tests rewritten to check the saved store (M + 0x2c2 and + 0x32458 = 6 / 7 / 5, no tag):
  crop-xpan-saved-as-itself, kept over power cycles, a half-press at start-up, a custom mode keeps a crop (C1), a
  saved crop through video, a user pick after start-up, a stock ratio left alone. 63 related tests pass; `--without`
  v0.42-beta: 3 caught ("saved M + 0x2c2: 03, not 06"); crop-custom-mode-keeps-a-crop missed (custom modes already
  kept crops: a guard). static_check 8 pass. Full suite not run yet (before the PR).
- **Flashing back with a crop saved (om-emu):** stock 1.1 with 5 / 6 / 7 saved starts to the shooting screen, the
  value kept. One error note at start-up: the AF grid tables 0x60a3cd1e / 0x60a3cd4a have 0 x 0 rows for ids 5..8;
  the code at 0x60903f0f logs 0x0f804001 and takes the 4:3 row. om-emu's H-TAKEFOCUS check throws on that note
  (a copy that only reports it was used). No ratio label, the panel's ratio cell empty. Shooting Menu 1 > Image
  Aspect works: the row shows no value, its screen opens on 4:3; 4:3 or 16:9 picked is saved (1 / 3) and after a
  restart the label, the panel cell and the focus frame are back, no error note. The SD build (loader + v0.42-beta
  card files) with each crop saved: both starts fine, v0.42-beta files the crop the old way. The update start (OK
  held) has no model in om-emu; on the camera it worked through earlier boot loops (v0.20 test 1, crop round 7).
- **Owner's choices for the next steps:** SD build: what the crops need while the camera starts goes into the flashed
  part next to the loader's hooks, the rest stays on the card; AF area at the crops: only the visible strip; RAW Data
  Edit: offer the crops.
- **Version page:** shows only VERSION's first word, so cb1 ("v0.42-beta cb1 ...") read "0.42-beta" on the camera.
  Put the step in the first word next time.
