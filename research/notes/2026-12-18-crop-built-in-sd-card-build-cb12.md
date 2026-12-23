---
date: 2026-12-18
status: camera-tested
areas: [crop, start-up]
branch: feature/crop-built-in
issues: [204]
---

## Crop modes built-in on the SD card build (cb12 SD): start-up tables flashed, camera-tested
- **Owner, 2026-12-18:** "Start the SD build" (earlier: "I want it to be apart of the small flash with the hooks.
  everything else will live on the card"), then "Yes, do that" to the plan below. Camera: "sd card loaded. test
  worked!"
- **What a plain SD build does with a crop saved** (emulator, `build_sd.py --body v41.s` of the crop branch): the start
  runs on stock code until the card code is in (~1.7 s on the camera, the first half-press in om-emu). The AF init
  finds no rows for ratios 5..7 in its point grids (0x60a3cd1e / 0x60a3cd4a, rows at +0x14 / +0x14 of each, 0 in the
  stock) and logs 0x0f804001 at 0x60903f16 (om-emu stops there, H-TAKEFOCUS; on the camera it would log and take
  4:3's grid). After the load, the label, AF target and frame lines are right.
- **Why not more in the flash:** crop.apply writes 147 runs into the stock image; 101 are plain data (1,045 B), the rest
  hold or reach our code (validators, the 9 live view / playback ratio jump tables -> stubs in `.ext12`, the 16
  GV_SITES calls, UI lists). Our code sits in section 6's extension, which a stock start does not load, so those can
  only come with the card code. Flashing all 101 plain runs gave the same screen before the load as the 24 bytes of
  grid rows alone.
- **Done (4f08bcf5):** `build_sd.py` flashes `crop.SD_TABLES` next to the loader when the release build has `cr_sdr`:
  the AF grids' and the live view display set-up's (0x602ed132 / 166 / 19a) rows for 5..7, 5 runs, 60 bytes, plain
  values (listed in build.json `crop_tables`; the loader's diff, so sd.json's loader_runs, include them). `crop.s`
  `cr_sdr` (from gx_map and lg_pr): after a start without our code (`cr_afn` still 0: at a full firmware start
  cr_afi has counted the AF module's reads), with a crop set, in a photo mode, once: Image Aspect to the base, then the
  crop, through `ar_setv` (the old cr_rst's way), each call behind its own SEC_READY gate.
- **Tests:** `sdcard41_test.py` `crop-saved-set-again-after-the-load` (XPan saved: start clean, set again once, AF
  ratio mapped, XPan kept; fails on the AF error without the flashed tables), `emu_test.py`
  `crop-full-start-not-set-again`. sdcard41_test 11 pass, the 33 crop and Border-preview tests pass, static 11.
  `hooks.json`: 0x61551108:1 back (the switch entry's pointer moved with `.ext12`'s code; its low byte differs again).
- **Camera (cb12 SD, loader E1479999 5949de96…):** XPan 5184 x 1920, 21:9 5184 x 2224, 5:4 4864 x 3888 photos, each
  tagged; 4:3 untagged; the owner's check of live view, frame lines and focus passed. The debug log of the last power-on
  (Image Aspect 4:3 at the end) shows "set again after a start without our code 0", AF ratio given the base 2130,
  display 6: that power-on's log does not show cr_sdr acting, and the logs cannot tell whether it was needed in the crop
  starts. `.hook_csf`'s cache-line straddle (step 1's note) gave no visible trouble on the SD build.
