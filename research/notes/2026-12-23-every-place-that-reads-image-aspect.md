---
date: 2026-12-23
status: emulator
areas: [crop]
branch: claude/project-thread-bwrc20
issues: [220]
stock-index: none
---

## Every place in the stock firmware that reads Image Aspect, checked for 5:4, XPan and 21:9 (#220)
- **The list:** `tools/test/aspect_reads.tsv`, 166 places that carry 269 (the setting) or 12417 (its key): 100 safe, 38
  handled, 8 to fix, 20 not settled (`check`). The issue counted 126, `mov` to d0 only; this scan also takes the other
  registers, `cmp` and `add`. `static:aspect-reads` fails on a place that is not listed (shown with two entries removed).
- **Not scanned:** setting numbers held in data tables, code that gets the number through a variable, and direct reads of
  the saved byte. Nothing here says those are safe.
- **To fix, seen in the emulator:** the AF position guide on the rear panel (0x611e4221, reads at 0x611e429e), drawn while
  0x6037e5c0 (the position + 1) is set. It picks the area key for 1, 2, 3, 4, 9 only, so 5..7 keep key 0. With the full
  Super Control Panel on the rear screen and the word set by hand, 4:3 and 16:9 draw the area and the target; XPan and
  5:4 draw a dot in the top left corner. Not seen on a camera, and what sets the word there was not traced.
- **To fix, analysis only, the same choice of a key:** 0x611eabe5 (the second panel layout), 0x611d5187, and the
  sequential shooting screen 0x6122bc2d / 0x6122c2ba / 0x6122c348 (`Rec_Continuous_Shooting_Viewer`).
- **To fix, analysis only, `finishedAfUpdate` 0x60c0dfa0:** it hands the AF frame's centre to `setModeCoordinates`
  (0x60c16495). In viewfinder Style 1 / 2 (453 = 1, 2) table 0x60e905e4 scales it to the smaller picture; rows 5..7 skip
  that (0x60c0e2c2). Rows 5 -> 0x60c0e22a and 6 / 7 -> 0x60c0e283 would give the base ratio's. For output types 16 / 17
  (probably HDMI) 0x60c0e18e takes only 3 and 10 as wide, so XPan / 21:9 miss it.
- **Looks right in the emulator:** XPan beside 16:9 on the shooting screen, both panels, the AF target screen (4:3 and 5:4
  too), Keystone, viewfinder Style 1 with spot metering (also after a restart), the Image Aspect menu and Bulb.
- **Not settled:** the `check` entries. Most pass the value on to code that was not read to the end, or belong to a screen
  the emulator did not reach. Real HDMI output and focus stacking's frame are still not looked at.
