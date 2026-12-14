---
date: 2026-12-13
status: emulator
areas: [tone-colour, grain]
branch: feature/color-processing
---

## Black and white test 3: grey Film Grain (emulator; camera test pending)

Test 2's grain photo (`2026-12-13-black-and-white-halation-and-grain-on-the-camera.md`) had colour speckle: Cb std 8,
Cr std 4.5, not correlated with the Y grain: the two independent chroma planes of our colour tile (g6: Cb sigma 16,
Cr 9), so the camera route (the texture) made it. The CPU route (`xb_grain`, `xb_p2s`) changes Y only and was already
grey. Owner: "Yes, make it grey".

- **The grey tile:** the code block's `xb_tex` asks RZ_EFF (`rz_effx`, bit 2 = black and white) for the COLOR's slot
  and sets `xb_tz` = size + 8. The texture cache key's 4th byte is `0x80 | xb_tz`, so a black and white film gets its
  own cached texture (0x89..0x8b), never the colour one; `tg_own` = size + 8 while TXGET runs.
- **`tg_fill`:** size = tg_own & 7 (clamped 1..3, `tg_w` as before); with bit 3 its parameter rows are `tg_g4bw`
  (`.ext16`, swaprow.s; `.ext13` where `tg_g4p` lives had 64 B free) instead of `tg_g4p`: the same rows with Cb / Cr
  K = 0 and add = (128 << 16) + 32768, so every Cb / Cr byte is 128 and the Y bytes are those of the colour tile (the
  random rings are drawn the same). The table's address is kept in tg_fill's free local (12).
- **Tests:** `grain-tile-bw-has-no-colour` (tg_fill at Medium + 8: all Cb / Cr 128, Y equal to tile_model's g6 tile,
  tg_w 2); `grain-tile-matches-the-model` still passes. The texture request in `xb_tex` itself runs on a still only:
  camera test. LookLab's preview leaves out the grain's Cb / Cr on a black and white film.
