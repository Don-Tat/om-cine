---
date: 2026-12-19
status: camera-tested
areas: [crop, start-up]
branch: feature/crop-built-in
issues: [204, 220]
---

## Crop modes built-in: crombach's review of PR #210 (cb13 SD), camera-tested
- **Owner, 2026-12-19:** "Yes, go ahead" to fixing review groups 1 and 2 and cad's picks for group 3 (17 comments by
  crombach, written with a Claude review; the claims checked in the code held). Commit 57492116.
- **Cache line (#1, #14):** `.hook_csf` at 0x6104279f put its jump across the line at 0x610427a0; the SD card build
  writes hooks while CPU 3 runs and empties only CPU 0's instruction cache, so CPU 3 could run half a jump (step 1 /
  step 4's open point). Moved to 0x610427a0 (`46 0c f8 bf 10`, no branch into it); `build.py` `CPU3_HOOKS` now stops
  a build whose CPU 3 hook jump crosses a line. Kept the code clip (#2: copies of the 9 row tables would do it from
  the camera's own data; a later choice).
- **SD start sign (#3, #15):** cb12 SD's log ("set again 0", AF reads 2130) fits the review's point: `cr_afn` counts
  on the SD build too once the card code is in, so it cannot tell the starts apart. Now `cr_sdl`, 0 in the build, set
  to 1 only by an extra word in CADUCEUS.BIN's word table (`sdcard.caduceus(marks=)`, sd.json `caduceus_marks`;
  `patch.py` makes the same file, checked). The log line gives the decision (1 no crop, 2 full firmware, 3 SD card: set
  again) and Image Aspect then. `cr_sdr` also waits for all ten sections (#4, #124's rule); #124's test ported as
  `crop-sd-set-again-nothing-before-all-sections` (the setter stubbed: in om-emu's direct call it does not return).
- **Half-size focus area (#5):** with setting 34 on (read at 0x612925c0) the stock key gives 4:3 8 / 16:9 10; a crop
  got its full strip (18 / 16 / 17). Now its base's half-size key (5:4 8, XPan / 21:9 10):
  `crop-af-target-half-size-area`.
- **No card code (#16):** `loader.s` `sl_crx`, after the card was looked at: Image Aspect 5..7 and our crop hook not
  in (0x60455cfa not 0xdc) -> 4:3 through `ar_setv`, photo modes only. Covers no card, no CORE.BIN / CADUCEUS.BIN, a
  refused load. Not a load without SDFULL.BIN: its task stays as a memory test and never returns to the loader.
  Tests `crop-saved-no-card-files-goes-to-4-3` (caught on cb12 SD), `crop-saved-no-caduceus-bin-goes-to-4-3`. New:
  the loader calls the setter from its own task (SLOAD), not from the GUI / shutter tasks: camera-only to judge.
- **Docs (#10, #11, #12, #17):** DEVELOPER_NOTES sizes and SD card build, ROADMAP, TESTING rows; the flash-back steps
  in `KEEP_README` and INSTALL.md set a stock ratio first. #13 (126 stock reads of 269 / 12417) -> issue #220, before
  the full release.
- **Results:** full suite 481 pass, 0 known, 0 FAIL; SD tests 13 pass; static 11. Package cb13 SD
  (`E1479999` a2a8a5f1…); camera retest per the review: a start with each crop saved, rear screen and viewfinder,
  Subject Detection on, the debug log after each; a start without the card.
- **Camera (cb13 SD, 2026-12-19):** a start with 5:4 saved and one with XPan saved each log "start-up check 3" (SD card:
  set again) at Image Aspect 5 / 6, set again 1 (cb12 SD's log had said 0); the XPan power-on: subject frames kept to
  the crop 638, boxes on 16:9's row 103, 4 photos tagged. Photos XPan 5184 x 1920, 21:9 5184 x 2224, 5:4 4864 x 3888,
  each tagged. The 21:9 start at the viewfinder: no log kept (one per power-on), no problem reported. Card out, XPan
  set: owner: "Yes, went to 4:3" (`sl_crx` from the loader's own task works on the camera).
- **Stock firmware 1.1 with XPan saved (review #17, camera 2026-12-19):** the photo is 4544 x 3888, maker note
  AspectRatio 6: the stock firmware shoots id 6 as its own hidden 7:6 ratio. Owner: the ratio label blank, autofocus
  working; after picking 4:3 in Shooting Menu 1 the label back and autofocus working ("yes everything worked").
  USING.md says so; the flash-back steps set 4:3 first.
