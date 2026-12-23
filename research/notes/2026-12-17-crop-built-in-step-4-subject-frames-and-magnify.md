---
date: 2026-12-17
status: camera-tested
areas: [crop, bugs]
branch: feature/crop-built-in
issues: [204, 197]
---

## Crop modes built-in, step 4 (cb2, cb3): subject frames inside the strip, magnify limits (camera-tested)
- **Subject frames, cb2:** @feffef's #197 fix (`cr_sf`, `.hook_crf`) as they wrote it: the detection hands its frames
  over as 4:3 at a ratio it does not know, and the drawing now takes 4:3's row at 5:4 and 16:9's at XPan / 21:9. A
  "built-in" version (the detection itself knowing 5 / 6 / 7) would need two patches in the detection's code on CPU 3
  (0x6087197d's pair table and 0x6087256d's label) for the same frames: kept as their hook. Camera (cb2): the frames
  show at the crops, but "the subject frame lines still went beyond the crop" at XPan and 21:9.
- **Why they ran over the bands:** each screen row of the frame hand-over (24 B, pointers at 0x6036de7c, one table per
  screen: rear 0x612db1e4, viewfinder 0x612db274, then HDMI / phone outputs) is {w, h, x num, x den, y num, y den, x off,
  y off, clip x0, y0, x1, y1}. 0x60046a8f scales a frame with it, then 0x60046a35 cuts it to the clip: past an edge the
  frame is shortened to it, wholly past it gets size 0. 16:9's clip is the 16:9 area (rear rows 47..553, viewfinder
  30..317), 4:3's the 4:3 area (rear columns 50..850): the bands of a crop are inside it.
- **Fix cb3 (`cr_sfr`, `.hook_csf` 0x6104279f, 6 B, stock `e1 46 0c f8 bf 10`, .ext12):** after the hand-over's row
  pick (0x6104274d), at Image Aspect 5 / 6 / 7 the row is copied (cr_sfw) and its clip narrowed, centred, to the crop's
  share: XPan the height x (24/65)/(9/16), 21:9 x (3/7)/(9/16), 5:4 the width x 15/16. Rear: XPan rows 134..466, 21:9
  107..492, 5:4 columns 75..825 (the crop frame lines' places). Same for every screen's row. Log: "subject frames kept
  to the crop N". The hook straddles a 16-byte cache line (0x61042790 / 0x610427a0): to look at for the SD card build,
  which empties CPU 0's instruction cache only.
- **Camera (cb3, 2026-12-17):** passed ("test worked!"). Log: Image Aspect 6, "subject frames kept to the crop 2111".
- **Magnify (cb2, `cr_zl`, `.hook_czl` 0x60c140a6, stock `f8 c0 04 f1 60`):** adjustZoomFrameLimitPos picks a 16 B
  rectangle row {x0, y0, x1, y0, x0, y1, x1, y1} (screen px) by ratio; at a crop it got the base's. cr_zl narrows the
  row to the strip (XPan / 21:9 the height from the width, 5:4 the width from the height; cr_zb). om-emu probes: XPan
  0, 134, 900, 466; 21:9 0, 107, 900, 492; 5:4 75, 0, 825, 600; 4:3 untouched; limits logged at XPan top / bottom 88
  (cb1: 15). Camera (cb3, 2026-12-17): passed ("I just tried it. it works"). Its log reads "magnify kept to the crop
  0", but it was written at shutter event 4 of that power-on, before magnify was used (the cb2 test did not try
  magnify): the log counts only what happened before its last write.
- **Tests:** `crop-subject-frames-drawn` adds a face near the top left corner: at XPan / 21:9 / 5:4 its frame is cut at
  the strip's edge, rear and viewfinder (pass on cb3; `--without` cb2: caught, rear XPan frame at row 85, the strip
  from 134). `crop-magnify-kept-in-the-crop`: the magnify area at XPan / 21:9 / 5:4 and 4:3 untouched.
