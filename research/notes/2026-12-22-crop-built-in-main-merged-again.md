---
date: 2026-12-22
status: camera-tested
areas: [crop, code-space]
branch: feature/crop-built-in
issues: [204]
---

## Crop modes built-in: main with #215, #218, #222 and #225 merged in, the photo tag's code moved to .ext12, camera-tested
- **Conflicts:** six files, tests and notes only (`research/TESTING.md`, `notes/INDEX.md`, `areas/stock-reuse.md`,
  `areas/video.md`, `emu_test.py`, `sdcard41_test.py`). Both sides kept: main's new tests (`live-view-tone-tables-stay-
  right-over-passes`, `curve-pages-stay-ours-during-the-half-press`, the arrows') and the branch's crop tests. The old
  restore's tests stay removed (step 1), Film Rolls' too (#225). `sdcard41_test.py` `boot()` takes `more_env` and `watch`.
- **The firmware merged without a conflict but did not fit:** .ext15 135360 / 135168, 192 B over. Main's `livetone.s`
  (#222) and the branch's RAW Data Edit labels and `cr_xmp` are both there. `cr_xmp` (the `cad:Crop` tag, code and
  buffer, 512 B) moved to .ext12: section 6 like .ext15, loaded together, called from `s_xmp`. No other change.
- **Space:** .ext1 1572 / 1744, .ext4 1356 / 1776, .ext11 64848 / 65536, .ext12 127928 / 131072, .ext13 79296 / 81920,
  .ext14 15800 / 16384, .ext15 134848 / 135168. .ext15 has 320 B left.
- **Build (58eaab0):** package 52f513b07e4cec39d2bd647ebfa0cfc6db46371d7c32110015a20a51f0b5aa03. The same machine rebuilt
  34e41541 byte for byte (a527746a...). The SD card build's flashed loader is byte for byte scs1's (4a92c2f4...), which
  is camera-tested; only the card files differ.
- **Hooks:** `hooks.json` is main's changes plus the branch's, no address changed by both.
- **Tests on 58eaab0:** all 469 emulator tests pass, 0 known, 0 FAIL (run in groups with `--only`, so no pass is recorded
  for `pr_gate.py`); `sdcard41_test.py` 18 pass.
- **Camera (cb15, flashed, 2026-12-22; b3957d7 + only the VERSION name): passed.** Owner: no restart, the live view colours
  follow a film and a tone change, the playback labels match the photos, video normal. Photos: XPan 5184 x 1920, 21:9
  5184 x 2224, 5:4 4864 x 3888, each with its `cad:Crop`; 4:3 without one. The last start came up in XPan.
- The log's LEVEL line said "the start before: RESTARTED, level stage 0" (7 updates, 2.0 s): the owner had switched off and
  on, so memory kept whole over a quick off / on reads as a restart too. The complement check (lv20) only tells damaged memory.
- Not tested on the camera: the SD card build of this merge (its flashed loader is scs1's; its card files are new).
