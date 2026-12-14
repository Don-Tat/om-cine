---
date: 2026-12-13
status: emulator
areas: [tone-colour, menus]
branch: feature/color-processing
---

## Black and white on the new Picture Mode (#152) and the design language (#162): its own left cells (emulator)

Owner: "take a look at the test pr session #152 and the new design language. Re build this pr based on that". Main
now has PR #152 (Picture Mode reordered, row pages; Channel Swap's left column shows a picture over the word,
`mkicons.swap_cell`) and PR #162 (`docs/DESIGN.md`). `main` was merged into `feature/color-processing` (no rebase).

- **Conflicts:** `swaprow.s` (our 11 choices against #152's picture cells), `editor.s` (the row table: #152 dropped
  the Halation Radius and RGB rows; Channel Swap keeps 11 choices), LookLab's `preview.ts` (#152 runs Bloom as
  Medium; ours passes black and white to the glow), `docs/USING.md`, the notes index.
- **The five black and white cells:** `mkicons.bw_cell`, 82 x 62 as `swap_cell`'s: the filter's disc in its colour
  (palette yellow 123, orange 34, red 122, green 40; B&W: an empty white ring) over three grey squares showing how
  red, green and blue come out through that filter (weight / 256 on linear light, gamma 2.2, at least grey 45), with
  the 2 px dark edge, over the filter's word (B&W, Yellow, Orange, Red, Green; cap 19, baseline 54). They go in
  pictures 5..9, ids `IC_V1`, `IC_N0`..`IC_N3`: #152 left them as 8 x 2 blanks (Vignette On, the Noise Filter row's
  cells, that row out of the Picture Mode list, `editor.s` line "111, 5398, 5397 ..."). Their bytes go in `ic_pay`
  (`.ext13`), which had ~9.6 KB of its 18,024 B free: no section grows.
- **Design language:** the row follows part A as #152's Channel Swap does: the strip keeps the short forms (`B&W`,
  `BWY`, `BWO`, `BWR`, `BWG`) and, past 7 cells, the camera's own "<" / ">"; the title adds the full name after a
  change ("Channel Swap: B&W Red", A3 / A15); the cursor frame and current-choice olive are the camera's (A6, A7).
  No departure from part B, so nothing added to part C.
- **Tests:** new `channel-swap-bw-cell-pictures-as-drawn` (the picture lookup `ar_ic` answers ids `IC_V1`,
  `IC_N0`..+3 with ic_ent 5..9, descriptors 82 x 62 and mkicons' bytes; shares `pics_as_drawn` with
  `halation-radius-pictures-as-drawn`). The black and white tests, the picture test and the static checks pass on
  the merged build. Emulator screenshots (not in the repo): the cells at Off / B&W / B&W Red, the strip with "<" ">".
- **Python:** since #152 `tools/test/emu_test.py` needs Python 3.12 (an f-string with nested quotes); 3.9 stops with
  a SyntaxError.

Camera: not yet tested on this merge (the black and white photos, Halation and grain were camera-tested before it,
`2026-12-13-black-and-white-grey-grain-camera-result.md`).
