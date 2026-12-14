---
date: 2026-12-13
status: emulator
areas: [tone-colour]
branch: feature/color-processing
---

## Black and white films: B&W and B&W Red on the Channel Swap row (emulator; camera test pending)

The owner asked how big a step it would be to make a film black and white. The colour mix hook (`colourmix.inc`
`mx_go`) already puts a 3 x 3 of ours into the camera's colour matrix (ours x the matrix so far, then the camera's
row scaling to 128). When every row of ours is the same, every output channel is the same: R = G = B, a grey photo.

- **Where:** two new values on the Channel Swap row, 6 **B&W** and 7 **B&W Red** (the flags byte's bits 3..5 hold
  0..7, so no new storage). The strip shows `B&W` and `BW-R` (`B&W Red` and `B&W R` were cut off in the 110 px cell,
  emulator screenshots); the title line says `Channel Swap: B&W Red`.
- **Maths (`swaprow.s` `sw_bw`):** after the mix (and in place of a swap), each row of ours = w x ours,
  `(sum + 128) >> 8`, with w out of 256: B&W 54, 183, 19 (Rec. 709 luminance; the matrix acts on linear light, before
  the gamma stage), B&W Red 192, 64, 0. Each row still sums to about 256, so greys keep their brightness. The mix runs
  first, so it works as a colour filter on the greys.
- **Range limits raised from 6 to 8 choices:** the row table's counts, the row's step range (`mov 8,d0` / `mov 8,d1`,
  class 18), `sw_of` (no longer clears 6, 7), `sw_row`, `st_get`'s string range (`ST_SWS` moved to 0x7f89),
  CURVES.BIN byte 19 check (`curvesfile.inc`: above 7 not valid).
- **What should still act on a black-and-white film (analysis, from the order of the camera's stages):** the curves,
  Blacks / Whites, Tone Balance and split toning work on the tables after the matrix, so split toning should tint the
  greys (sepia, cool). WB and the film's WB shift come before the matrix, so they change which colours turn light or
  dark but add no colour. The colour wheel (hue / saturation per colour) has no colour left to work on. Halation
  (`hl_run`) adds its Cb / Cr after the matrix, so a film with Halation will keep a red glow (the owner's call).
- **LookLab:** the two choices on the Channel Swap select, `withSwap` returns w x Mix rows for 6 / 7, CURVES.BIN v2
  byte 19 takes 6 / 7, help text; `webapp/tests/channel-swap.test.ts` (vitest 214 pass).
- **Emulator tests (`tools/test/emu_test.py`):** `channel-swap-bw-row-kept` (the row reaches B&W and B&W Red, kept
  over a power cycle, back to Off), `channel-swap-bw-follows-the-film` (CURVES.BIN byte 19 = 7), and
  `channel-swap-bw-makes-every-row-the-same` (`sw_bw` called directly on an identity and a mixed matrix: every row
  w x ours, registers kept). `CURVES_SWAP_BAD` now uses 8. The photo itself is camera-only: om-emu has no photo
  pipeline.
- **Open, camera:** that photos and live view come out grey with no colour cast; how B&W Red looks; that split
  toning tints them.
