---
date: 2026-12-14
status: emulator
areas: [split-tone, menus, tone-colour]
branch: feature/hsl-gradient-bars
---

## Split toning: the dials after INFO, the swatch beside "Color", the bars centred (emulator only, camera test pending)
- **Bug (also in v0.41.1's code):** with Highlights on one colour and Shadows on another, INFO to Shadows and one rear
  dial step wrote the Highlights colour over the Shadows tint. INFO writes the cursor setting 2197 + k back to the
  tint's colour (st_kc), but the wheel editor keeps two copies: its cursor child's position (editor + 124 -> + 94,
  u16, of + 92 = 13; stepped by the front dial 0x6122471c / 0x61224c1c; refresh 0x611b20ea on it breaks the dial) and its current slice (editor + 122, u16, the child the rear dial 0x61223ef7 sets; 0 =
  all colours). st_kf (stwheel.s) now sets both after the setting. The older cursor test read only the setting.
- **The swatch beside "Color":** 6 camera pictures, 30 x 30, for 12 colours: descriptors 0xa4cf6ac4 + 284 i, each
  stream in the 260 bytes before its descriptor, entry 90 etc. of the same palette 62 as the bars. hv_top (hvbars.s)
  lends all 6 a picture in the bar swatch's entry (108), so the two always match; hb_gsel gives the camera's back.
- **Split toning's swatch** is now the colour the dials are on (was the page's tint, grey without one): the front dial
  would otherwise change nothing in the swatch until the rear dial sets the tint.
- **Bars centred in the band:** mkhbar.PAD 14 / BOT 13 (was 5 / 22): the bar's middle at y 554.5, the band's. The
  gradients follow (hv_xy is made from PAD).
- Tests: `split-tone-dials-work-on-the-colour-info-went-back-to`, `color-swatch-matches-the-bar-swatch`,
  `bars-centred-in-the-band`.
