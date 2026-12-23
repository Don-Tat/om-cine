---
date: 2026-12-20
status: emulator
areas: [crop, start-up]
branch: feature/sd-crop-start
issues: [204]
---

## SD card build: XPan / 21:9 at the first live view frame (the start-up kit in the flashed loader image, scs1)

**Why (camera-tested, 2026-12-19/20, session "SD load wait"):**
- With cb13 SD and XPan saved, live view came up stretched (owner, 8 starts; crombach on #210). The camera's timeline:
  live view starts 0.2 s after power-on and is up at 0.41-0.49 s; the card code is in at 1.21-1.29 s. The stock start
  takes id 6 as its hidden 7:6 (the w : h switches) and shows it in the crop's display area (the 60 B of rows cb12 SD
  flashed). `cr_sdr` then sets the base and the crop back to back; the debug log showed the set-again (decision 3,
  set again 1) and the layout did not change.
- Holding the camera's start until the card code is in (hook at the start-up task's live view call 0x60215b60, builds
  sdw1-sdw3, branch `feature/sd-load-wait`) showed XPan right at every start, **but broke video**: black screen in
  movie mode, a recording stuck at "saving", a battery pull; also after a held photo start, and also with no card code
  at all (CORE.BIN off the card). The hold itself does it. Dead end: do not hold or reorder the camera's start.
- Loading at the first half-press is no way either: a switch-over during a shutter event boot-looped (2026-12-12).

**The fix (owner, 2026-12-20: "Yes, build it"):** the flashed loader image carries what the stock code needs to start
live view at the crop, all of it confined to ids 6 / 7, which the stock menus cannot pick:
- `crop.py` `sd_start_runs`: the ids 6 / 7 rows of the size tables `apply()` rewrites (photo sizes W / H, the 20
  recorded-size lists, {w, h, code}, {id, 0, w, h}, the c3 tables, the rec-view arrays) and their entries of two jump
  tables that `apply()` points at other stock cases (RAW AspectFrame 0x606e5fbc -> the width-limited case, the wide /
  tall split 0x60e90610 -> wide). 89 runs, 800 B (425 differ from stock), copied from the release image, so the card
  code has no record for them.
- `crop.py` `SD_START_CODE`: the live view's ratio without code of ours. The three stock switches that give w : h by
  id hold the hidden ratios as immediates: ratioToConvertSize (cases at 0x60c0d338 / 0x60c0d33f), getOutputAspect
  (0x60c14b6b / 0x60c14b73), the histogram's (0x60bf2d01 / 0x60bf2d09). Id 6: `mov 7,d0 .. mov 6,d0` ->
  `mov 65,d0 .. mov 24,d0` (2 bytes). Id 7: `mov 6,d0; bra +4` (into the 7:5 case's tail) -> `mov 21,d0; bra` to the
  16:9 case's tail (`mov d0,(dest); mov 9,d0; bra join`: 0x60c0d32a, 0x60c14b89, 0x60bf2d1f) (2 bytes). 12 bytes
  differ. The full build keeps its stubs (jump tables -> `cr_rc6` .. in `.ext12`, which a stock start does not load);
  CADUCEUS.BIN's records (made against the loader image) put the stock bytes back in the same locked pass that points
  the jump tables at the stubs. A mixed state in that pass gives another ratio, never a jump into nothing.
- Left out on purpose (not confined to ids 6 / 7, or pointing at our code): the validator and menu lists and counts,
  the six preview-size switches' entries, the GUI getter sites, the AF target limits, the frame-line styles. `cr_sdr`
  and `sl_crx` are unchanged.
- The loader's code is cb13 SD's byte for byte (.ext1, .ext4, the hook); the full firmware build is unchanged
  (package ea8a78ff…, main ce936649… as 57492116).

**Tests (emulator only):** `sdcard41_test.py` `crop-start-live-view-ratio-before-and-after-the-load`: the three
switches called directly for ids 1..9, before the load and after it: 6 -> 65 : 24, 7 -> 21 : 9, the others as the
stock (1:1 is 6 : 6 there, 7:5 kept), the cases' bytes as flashed before and stock after. It fails on cb13 SD's image.
sdcard41_test 14 pass; static_check 11 pass. The full suite on 2bf45462: 481 pass, 0 known, 0 FAIL.

**Not known (camera-only):** whether the two ratio switches and the rows are all the stock start needs for an XPan
picture from the first frame (om-emu shows no live picture); what a photo taken before the card code is in looks
like; crombach's one restart on cb13 SD (no log).
