---
date: 2026-12-17
status: camera-tested
areas: [buttons-dials, screen-info]
branch: feature/dial-marks-viewfinder-styles-1-2
issues: [198]
---

## Lowest S/S and ISO-A Upper Limit on a dial: not lit at viewfinder Styles 1 / 2; the second updater (camera-tested)
- **Report (a user's OM-3, SD card build):** with the two on the dials (lever position 2, Dial Swap), the rear screen and
  the viewfinder at EVF Style 3 show the shutter speed / ISO lit with the dial's mark; at Styles 1 and 2 they stay white.
- **Cause (analysis, then shown in om-emu):**
  - `ls_upd` (minss.s) marks the items in the first shooting-screen updater 0x6122fb93 (`.hook_si`), which sends them.
  - That updater then calls the second one, 0x611d307b (at 0x612309b7). It goes on only when the output is the viewfinder
    (0x611d30e2: 5) and its state's +64 is 1 or 2, the EVF Style: 47 of 47 runs at Styles 1 and 2, 0 of 48 at Style 3. It
    fills the items again through its own handlers (ISO 0x611d35d9: clears variable 38 +407 / +64, marks them for 1701 /
    1702 only) and sends them. So variables 33 / 38 went out with the mark, then without it, at every update.
  - The window of Styles 1 / 2 (`GCWnd_EVF_OM`, OnUpdateDB 0x61195074) draws from the same variables and knows the marks:
    shutter speed 0x6119625b (variable 33 +20 = 1 / 2: symbol and lit), ISO 0x61198015 (variable 38 +407, +64 = 2).
- **Fix:** the marking is now a function, `ls_mk` (a0 the shutter speed's buffer, a1 the ISO's). `ls_upd` calls it as
  before; `hz_h2` (level.s, `.hook_lv2` 0x611d33d8, after the second updater's fills and before its sends) calls it on
  that updater's buffers, (28,sp) and (36,sp). No new hook. The 2 s view of the set value comes with it. The debug log's
  "shown" / "marked" count both updaters, so they run about twice as fast at Styles 1 / 2.
- **Corrects** `2026-12-14-level-gauge-lv1-the-horizon-line.md` ("om-emu never runs it"): om-emu runs the second updater
  with `DEVICE=evf` and EVF Style 1 or 2. `level-*` tests could cover it there.
- **Tests:** `lowest-ss-dial-marks-the-speed-at-viewfinder-style-1`, `-style-2`,
  `iso-limit-dial-marks-the-iso-at-viewfinder-style-1`: pass; `--without` main f281e75: caught (26 sends without the mark
  in each). `iso-limit-dial-leaves-the-speed-at-viewfinder-style-1`: the item without a dial gets no mark.
  `lowest-ss-value-shown-at-viewfinder-style-1`, `iso-limit-value-shown-at-viewfinder-style-1`: the number drawn is the
  set one after a step (1/400, ISO 51200), then the camera's own; pass, and caught without the fix. The same numbers at
  Styles 1, 2 and 3. om-emu has no exposure (always 1/250, ISO 200), so it cannot show that the camera holds the minimum.
- **Related tests only:** 44 (dials, Dial Swap, level gauge, start-up; the six new ones among them), all pass. The full suite
  was not run on this fix: it has to pass before a PR.
- **Camera test (2026-12-17, the reporter's OM-3, an SD card build with this fix): passed, a brief test.** EVF Styles 1 and
  2 now behave the same as Style 3 and the rear screen.
  The speed goes below the minimum only once Auto ISO is at its upper limit; the viewfinder at Style 1 then blinks the
  Auto ISO number (the camera's own sign; the ISO's +55 = 3 in 0x61198015).
  Works together with Dial Swap (the reporter's way to reach the second dial set, the lever kept for focus / drive).
- **Camera test (2026-12-17, the owner's OM-3, SD card build "0.42-beta c1", this fix combined with three other fixes of
  that day, none sharing its code or hooks): passed.** Owner: "the evf fix for the dials works great!" The camera's debug
  log: Lowest S/S marked 48, ISO upper limit marked 49; the level gauge 1406 updates, 65 of them from the second updater
  (so `hz_h2`, and `ls_mk` after it, ran on the camera at Styles 1 / 2).
- **Not said in the report / not tried:** the flashed build. The second updater has two more
  callers (0x61287cce, 0x6128814f, pages over live view such as the Highlight & Shadow curve): whether the marks fit there
  was not looked at.
