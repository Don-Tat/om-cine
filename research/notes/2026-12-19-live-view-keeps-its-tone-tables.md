---
date: 2026-12-19
status: camera-tested
areas: [tone-colour, video, performance]
branch: feature/imaging-perf
issues: [216]
---

## Live view keeps its finished tone tables, and shows Clarity (camera-tested, SD card build)
- **Cost of one development pass** (`research/perf/emu_perf.py`, instructions, of them ours in brackets):

  | Pass | Before | Now |
  |---|---|---|
  | No settings, nothing changed | 3,399 (841) | 3,025 (414) |
  | All settings, nothing changed | 5,377 (2,326) | 3,745 (747) |
  | Three different curves, the camera asks for the tables again | 71,239 | 13,819 |
  | All settings, the camera asks for the tables again | 98,155 | 15,762 |

  Instructions, not time. A camera has not timed it.
- **How:** the stock gamma stage (0x60516ad9) takes three curve pointers, copies them itself (0x605169a4) and skips the
  copy when they are the last pass's. `gs_c` (`.hook_gs` 0x60516c89, `.ext15`, behind a SEC_READY gate in `.ext1`)
  gives it our finished curves, kept per CPU by camera curve and look. `tw_go` keeps the Blacks / Whites table the
  same way.
- **The copier also takes words of the curve object's header** (to O+188, +192, +452). A kept curve carries the
  header of the curve it came from.
- **Curves outside 0x60000000..0x60a00000 are not kept:** they are in RAM and can change under the same pointer. They
  take the old path (`tone`).
- **Bugs found and fixed:**
  - The same curve on red, green and blue was bent again on each pass.
  - A change of COLOR was missed when both COLORs use the same camera curve. The fingerprint now starts from the
    COLOR's number, in bits the settings do not reach.
  - The fifth live view output and on lost their state, and a change there was missed.
  - Blacks / Whites changed in video showed only at the camera's next rebuild.
- **A look is good for one pass:** `gs_c` clears `lv_ref`'s record when it takes it. Before that, a pass in which
  `lv_ref` did not run could have found the look of an earlier one. No such pass is known on the camera. The test makes
  one.
- **SD card build:** its breadcrumbs are at 0x6103ef00, 64 bytes past `GS_END`. `build.py` now stops a build whose
  scratch RAM reaches them.
- **Checks:** `research/perf/sweep.py` compares each pass with the old build's fresh tables: 10,783 passes, 783 of them
  one setting at one value, 0 wrong. The old build against itself: 211 of 1,083 wrong, the bugs above.
- **Ruled out:** `cv_pb` / `cv_pp` shared between CPUs no longer matters for a kept curve, each CPU has its own set.

## Clarity in live view
- **The earlier entries say Clarity is invisible on combiner 12, which takes no gain over 1024. That came from the E-P7
  project, with no test on this camera recorded.** The set-ups say otherwise (analysis):
  - Combiner 11 (stills, 0x60504ecd): +96 = w, the sharp input. +148 = 1024 - w, the blurred one.
  - Combiner 12 (live view, 0x60504f15): +96 = 1024 - w, +148 = w. The same config words, both gains signed pairs.
- So w 1100..1420 (Clarity 1..5) is set up in live view as on stills: `xb_wt` no longer clamps it and `xb_lv` sets the
  Soft Focus flag (request +12, 0x80) for Clarity too. The flag is the one the stock code sets for Soft Focus.
- **Cost:** no CPU work. One Soft Focus pass a frame on the image processor, as Glow has.
- Video and S&Q stay without it, as without Glow.
- The "* not shown live" note is gone from the Clarity / Glow page.
- om-emu does not run the image processor. Only a camera shows whether live view draws a negative gain as the photo does.
  If it does not: put the clamp back in `xb_wt` and the flag test back to 0x80 in `xb_lv`, and the note on the page.
- **Camera (`out-perf-21`, SD card build):** Clarity and Glow in the photo look as live view shows them. Film and tone
  changes show at once. Autofocus and bursts work as normal. Video seemed fine, with no close look.
- **Not tested on a camera:** the flashed build, Blacks / Whites changed in video, and the time a pass takes.
