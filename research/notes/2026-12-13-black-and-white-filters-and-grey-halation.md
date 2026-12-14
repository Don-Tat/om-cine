---
date: 2026-12-13
status: emulator
areas: [tone-colour, halation]
branch: feature/color-processing
---

## Black and white test 2: the camera's Monochrome filters on the Channel Swap row, and a grey Halation (emulator)

After test 1 (`2026-12-13-black-and-white-camera-result-1.md`) the owner asked: "make the halation grey on black and
white films. I also want all the other color filters like the standard mono mode has", first as a row of its own, then
"lets keep B&W in the channel swap. I dont want to add new rows". (A new row would not have fit anyway: 7 of the 9
Picture Mode row switches had one free entry left, and `.ext14`, where the item table is, 24 B.)

- **The row:** Off, R-G, G-B, R-B, GBR, BRG, then 6 B&W, 7 B&W Yellow, 8 B&W Orange, 9 B&W Red, 10 B&W Green (strip
  `B&W`, `BWY`, `BWO`, `BWR`, `BWG`; `BW-O` was cut to look like `BW-C` in the left cell). Test 1's B&W Red (7 in the
  flags) now reads as Off.
- **Storage:** the flags byte's bits 3..5 hold 0..7 only, so they say 6 for black and white and the filter 0..4 goes in
  the curves slot's byte +1 (red's value 1, unused since rgb-curves test 4). `cv_load` keeps +1 when 0..4 (it cleared
  all three value-1 bytes before) and still clears +7 / +13. The filter goes with the mix part: `ck_fix` keeps +1 when
  only the curves follow the film and sets it with the mix; `ck_load` puts a CURVES.BIN byte 19 of 6..10 into the
  built-in as 6 at +25 and the filter at +1 (so the curves' compare matches); `ck_jset` and `sw_def` count another
  filter. `sw_eff` gives the row value 0..10 (`sw_flt` checks the filter).
- **Weights (`sw_bww`, linear light, sum 256):** none 54, 183, 19; Yellow 77, 179, 0; Orange 128, 128, 0; Red 192, 64,
  0; Green 26, 218, 12. Our own guesses at the filters' effect, not measured from the camera's Monochrome mode.
- **Grey Halation:** the code block's Halation set-up calls `rz_effx` (build.py's RZ_EFF) in place of `rz_eff`: the
  radius | 4 when the COLOR is black and white, so hl_sel's strength word has bit 10. hl_sel sets `hl_cp` to `hl_c0`
  (512 zero bytes in `.ext16`) or `hl_cb`; hl_run's copy into hl_row's context and hl_sp (both Bloom and Tight / Medium
  / Wide) read the table through `hl_cp`, so the glow adds brightness and no Cb / Cr. LookLab's preview does the same.
- **Not done: grain.** The grain tile (`tg_fill`) has colour noise (Cb sigma 16, Cr 9); on a black-and-white film it
  will show as faint blue-yellow speckle. The camera keeps the tile once made, so a grey tile for these films needs its
  own texture; left for the owner to decide.
- **Tests:** `channel-swap-bw-row-kept` (B&W, B&W Green kept over power cycles, back to Off), `-bw-follows-the-film`
  (byte 19 = 9), `-bw-makes-every-row-the-same` (`sw_bw` for each filter, and after a mix), `-bw-halation-grey`
  (`rz_effx` 4 / 0, `hl_cp` hl_c0 / hl_cb); `halation-matches-the-model` still passes. LookLab: vitest (filters, byte
  19 up to 10, the grey glow).
