---
date: 2026-12-20
status: camera-tested
areas: [crop, start-up]
branch: feature/crop-built-in
issues: [204]
---

## Crop modes built-in: crombach's second review of PR #210 (playback label, start-up log, stock index), camera-tested
- **Owner, 2026-12-20 (through cad):** "have the crop session go ahead with those three": main merged in (#219,
  #224) with the stock-reuse index filled in, a log line for the stretched start (scs1 replaces the "wait for the
  screen to settle" step), the playback label of the photo before.
- **Playback label (crombach, camera):** stepping from an XPan photo to a 21:9 one showed XPan's label (and the
  same for a 16:9 photo after a crop, a 5:4 one after 4:3, and back). The label widget's choice is the photo info's
  ratio code - 1 (0x611509bc reads info +78); XPan / 21:9 have 16:9's code and 5:4 has 4:3's (cr_pbk1, crop round
  9c). The choice setter 0x6128abe0 (`scw_set`) calls 0x610dae5b for the widget's choice and returns when it is
  the same, so the widget was not drawn again and `cr_ic` was not asked for the new photo's picture (it answers by
  `cr_pbk` at each draw). Since crop round 9c, not new in #210.
- **Fix:** `.hook_crl` at 0x611509c2 (the stock `call 0x6128abe0,[d2,a2],12`, 7 bytes, section 7) -> `call
  cr_lbs,[d2,a2],12` (.ext12, section 6's extension, loaded before section 7, as `.hook_crk`). `cr_lbs`: when
  `cr_pbk` differs from the one last set there (`cr_lbp`), another choice first (1 for 0, else 0), then the
  photo's, the way `fl_scw` makes the Picture Mode cell draw again after a film change (camera-tested there since
  v0.27). No stock value is changed (crop round 9 / 9b changed values and rebooted). `cr_lbn` counts the redraws
  for the debug log.
- **Start-up log (crombach: XPan stretched at most SD card starts, one restart):** `cr_sdr` notes when its check ran
  with a crop set, in ms after switch-on (`cr_sdt`: the firmware's clock, 0x7fffffff minus the down-counter
  0x98900284, as the 2026-11-14 start-up timing; `lg_ums`), logged after the decision. Tried first and dropped: the
  live view display set-up's id and area at the check (0xa32dd210): the camera logs show it empty on most starts
  (scs1: "display 0, 0 x 0" in three of four logs), and om-emu leaves it 0 at the SD card start.
- **Stock index (#219):** `research/notes/areas/stock-reuse.md` gets a "Crop modes" section (the settings, size
  tables, ratio switches, live view and focus tables, labels) and the ten crop hooks' rows (`hook_crs` / `hook_crb`,
  removed by step 1, taken out); `check_stock_hooks.py`: 0 of 105 missing.
- **Tests (emulator only):** `crop-playback-label-drawn-again` (new): the label's call at 0x611509c2 with no widget,
  the setter's entries counted: 2 when the photo's shape changed (XPan then 21:9, 21:9 then 16:9, 4:3 then 5:4),
  1 when not; `--without` the build of 2bf45462: **caught** (1 each time). `crop-sd-set-again-nothing-before-all-sections`
  now also reads `cr_sdt`: 0 before all sections are in, 6342 ms in om-emu with them in. The related crop tests
  (playback label and quality, full start not set again): pass. SD card build: the flashed loader is byte for byte
  scs1's (4a92c2f4…); sdcard41_test 14 pass. static_check 11 pass. Space: .ext12 130536 / 131072.
- **Camera (owner, 2026-12-20, test build cb14 SD = 34e41541 + its name; the flashed loader scs1's, only the card
  files changed):** photos at XPan 5184 x 1920, 21:9 5184 x 2224, 5:4 4864 x 3888, 16:9 5184 x 2920, 4:3 5184 x 3888;
  stepping through them in playback (XPan <-> 21:9, 21:9 -> 16:9, 4:3 <-> 5:4), "Yes, all matched": each label is
  its photo's. Loaded fully on all three starts. The last start, with XPan saved: decision 3 (SD card: set again),
  set again 1, checked at 2917 ms after switch-on (the load done at 1292 ms; the debug log keeps only the last
  power-on, so the label count there is 0: no playback in it).
