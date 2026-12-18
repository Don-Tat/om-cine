---
date: 2026-12-17
status: camera-tested
areas: [tone-colour, menus, films, bugs]
branch: feature/reset-curves-record
issues: [201]
---

## #201: the COLOR's '*' and Reset count the curves record, and one reset covers Tone, Red, Green and Blue (camera-tested)
- **Report:** on a COLOR without a film, a change to only Color Mix gave the COLOR no '*' and no "Reset [OK Hold]" guide.
- **Cause (analysis, then om-emu):** without a film `fl_pmod` goes to `ed_pmod`, which compared the 18 camera settings and
  the slot in P. It never read the curves record (`cv_ram`). So Color Mix, the RGB curves, Channel Swap with its black and
  white filter, Film Grain strength, Grain Size and Halation Radius were all missed. `fl_sw` stores the COLOR's "own
  settings changed" flag (record byte +63) through the same check, so the COLOR's cell missed them with a film on too.
- **Fix, '*' and guide:** after the 18 settings and the slot, `ed_pmod` calls `ck_k0` (curvesfile.inc): COLOR k's live
  record against `ck_zero`. It does not use the film's built-in (`ck_bik`), because `fl_sw` asks with the next film already
  selected. `ed_pmod` is entered only from section 6, so it needs no SEC_READY gate.
- **Fix, the COLOR's reset:** it cleared the curves, the mix and G already. With no CURVES.BIN in the camera, `ck_zp`
  returned before the flags byte, so Channel Swap stayed on. Its G part now clears the swap bits (+24) and the filter (+1).
- **One reset for the four curve pages:** OK held on Tone, Red, Green or Blue resets the five tone points and the three
  curves together (`cv_zx`, `cv_sv`, `b5_df`). The guide shows on all four when any of them differs (`cv_dflt`). On a film
  they go back to the film's values. Color Mix keeps its own reset.
- **The black and white filter is not a curve:** it sits in the curves' bytes, at +1. `ck_star` and the curves part of
  `ck_zp` skip it, so a curve reset keeps it and it gives the Tone Curve row no '*'.
- **Caught while testing (om-emu):** after a reset on Red, Green or Blue, a dial turn with OK still held wrote the camera's
  own Shadows (978). `cv_ev` now ends the reset state at a dial event.
- **No new hook or patch site.**
- **Tests:** 18 new ones in `emu_test.py`. `--without` main 76af19c: 16 caught. The other two guard what main already does
  right: `color-own-star-off-while-a-film-is-on` and `curves-reset-then-a-dial-with-ok-held-leaves-tone`.
- **Camera (SD card build, CADUCEUS.BIN, CORE.BIN, SDFULL.BIN, GUIDES.BIN and CODE.BIN):** all six steps passed, no issues
  seen. They covered the '*' and the guide, the COLOR's reset and the shared curve reset. The dial turn with OK held and the
  flashed build ran in om-emu only.
- **Left as it was:** a COLOR whose own settings were stored before this fix, with a film on it, shows its '*' only after
  the next switch away from its own settings. The Color Mix page's Reset guide compares with zero, not with the film's
  built-in mix.
