---
date: 2026-12-15
status: camera-tested
areas: [menus, split-tone, tone-colour]
branch: feature/hsl-bars
issues: [166, 175]
---

## "Reset [OK Hold]" was hidden by the band on H/S/L and Split Tone; the gradients' places at viewfinder Styles 1 and 2
- **Report (camera):** after a value change on H/S/L or Split Tone the `*` showed and holding OK reset the page, but no
  "Reset [OK Hold]", on the rear screen and in the viewfinder.
- **Cause (om-emu, WATCH on the picture object's draw 0x610daba8):** on a changed page the camera draws the hint's frame
  (picture 10172) and word (10159), then the wheel screen's frame, which build.py made the band (10957, 900 x 90), then
  our bar picture. The band covers the hint. main 45bd7fb draws the same sequence, so this is older than the gradient bars.
  It does not explain the v0.42-t1 photos of #175, where the hint was over the bars. Not understood.
- **Not the cause (camera, test builds):** the swatch writes (`hv_sw`, `hv_top`) and the gradient painting (both drawing
  hooks at their stock bytes). The hint stayed hidden with each off.
- **Fix (rowtitle.s `rt_reset`):** after the bar's picture and its INFO hint, the frame and the word are drawn again at the
  camera's place, when the wheel record (screen + 4756) says so: +9 the word, +10 the frame. The word's picture id and x
  are noted from the camera's own draw (`rt_rid`), the screen from the rows' update cases (`rt_scr`). Not done on the row
  pages (Corrections, Glow / Clarity, Halation, Film Grain): their sliders use that place.
- **Viewfinder Styles 1 and 2 (camera photo, Style 2):** the gradients' spacing matched their windows, all about 50 px
  left. There the windows are at the rear screen's places on the view, not the Style 3 ones 50 px further left. `hv_pub`
  (CPU 0) notes the style in `hv_style` (`bz_evq`), and `hv_view` (CPU 1) takes the rear's tables for it. Scaling the
  places by the guide layer's 1.275 was tried first and was wrong.
- **A test build froze the camera** on opening H/S/L (battery out). An experiment's comment was left unclosed, the
  assembler dropped `hv_c13`'s frame swap and return, and CPU 1 ran into `hv_view`'s return. Disassemble a changed hook
  before a build goes on the card: om-emu does not run CPU 1's renderer.
- **Camera-tested (CADUCEUS.BIN 7ba7d66d):** the hint shows on the rear screen and at all viewfinder styles, and the
  gradients are aligned.
- **Tests:** `reset-hint-over-the-band`, `reset-hint-over-the-band-in-the-viewfinder`,
  `bar-gradients-note-the-viewfinder-style`, and `bar-gradients-follow-the-viewfinder` extended with Styles 1 / 2. All four
  are caught on d54a63b.
