---
date: 2026-12-15
status: camera-tested
areas: [tone-colour, menus]
branch: fix/hsl-start-on-hue
---

## The H/S/L row opens on Hue (camera-tested)
- **Owner, 2026-12-15:** "it always defaults to the S when in reality it should default to H."
- **Why it opened on Saturation:** the camera makes the wheel's editor anew at each arrival on the colour wheel row,
  and `ei_page` (editor.s) puts it on Saturation (P+AXIS 0), the camera's own first page. Film test 10 (v0.24, 2026-11-08)
  opened it on Hue (`W_HSL`), film test 12 turned that off the same day ("work with the firmware, not against it"),
  and since then every arrival opened on Saturation: the first one, coming back from another row, from the Split
  toning row below, and after leaving Picture Mode. Nothing remembered the last page. h4
  (`2026-11-22-the-h-s-l-bar-h4-delete-in-the-bar-s-order.md`) put INFO in the bar's order H -> S -> L but left the
  start on Saturation, so INFO went S -> L -> H. No pull request (#152, #169, #180) chose Saturation as the start.
- **Fix (splitrow.s `sp_sync`):** on the screen update that follows the editor's init (`sp_ed` set) on the colour
  wheel row (item 5397), the page goes to Hue (2) and the editor's 12 values are re-read, the same path the Split
  toning row has taken since 2026-11-22 to open on Shadows. No new hook, no stock byte changed (static checks pass).
  `ei_page`, the half-press (`ed_trig`: Saturation for the other screens), the held-OK reset and the compare (both
  run on Saturation and go back to the page) are unchanged. Without the films (no P) it stays the camera's.
- **Tests:** new `color-wheel-opens-on-hue` (opens on Hue with the Hue label and the bar's H field, the rear dial sets
  the Hue and not Saturation 928, Hue again after the row above, the Split toning row and leaving Picture Mode);
  `--without` a build of `origin/main` b184e1f6 prints `caught`. 18 colour-wheel / Split toning tests that started
  from Saturation now start from Hue (one INFO to reach Saturation, none to reach Hue). The 39 wheel and Split toning
  tests pass; `static_check.py` passes.
- **Camera, 2026-12-15 (owner):** "it works, opens on hue now". Package `hsl-start-1` (SD card build: CADUCEUS.BIN
  de4ec78c…, CODE.BIN 38e03b92…; flashed build E1479999.BIN 628244e7…, GUIDES.BIN 5aea980c…), from commit c7b9b3d2.
