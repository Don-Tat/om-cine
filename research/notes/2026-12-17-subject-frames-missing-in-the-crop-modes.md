---
date: 2026-12-17
status: emulator
areas: [crop, bugs]
branch: fix/subject-frames-in-crop
---

## Subject frames missing at 5:4 / XPan / 21:9: the drawing's ratio compare, fix sf1 (emulator; camera test pending)
- **Report (a user's OM-3, v0.41.1 SD card build):** with Subject Detection on, live view shows no white face / eye
  frames at 5:4, XPan and 21:9. The detection works there: with the "On2" focus display the AF indicators find the face
  and the eye. Seen with people; by the code below it is the same for every subject. No GitHub issue.
- **Cause (analysis, then shown in om-emu):**
  - The detection takes Image Aspect into a w : h pair (0x6087197d, from 0xa33a80a2: 1 -> 4:3, 2 -> 3:2, 3 -> 16:9,
    4 -> 6:6, 9 -> 3:4, 10 -> 17:9; anything else logs 0x31060011 and takes 4:3), pair at 0xa33a4a01 / 02.
  - `mdet_laf_dl_get_subject_detect_frame` (0x6087256d) hands the frames over with a ratio byte made from that pair: 1 at
    5 / 6 / 7.
  - The frame drawing (0x6104274d, called from 0x61042b74; a CPU 3 task, 0x6104207c) compares that byte with Image Aspect
    as the store has it (0x61042465 -> +0x31ed): `cmp d3,d1; bne` at 0x61042766. Different: 0 frames. 1 never equals
    5 / 6 / 7.
- **Place:** the frames are in one 640 x 480 picture at every ratio; the ratio only trims the area (0x60a0bed4: 4:3 y
  0..479, 16:9 y 59..419, 1:1 x 79..559 ...). The drawing scales them with a 24 B row per screen (pointers 0x6036de7c) and
  ratio (0x60046a03: 1, 3, 2, 4, 9, 10 -> 0..5, else 0): {w, h, x scale, y scale, x0, y0, clip}. 16:9's row is the full
  width, centred, as the XPan / 21:9 strips; 4:3's has 5:4's height and centre.
- **Fix sf1 (`cr_sf`, `.hook_crf` 0x61042760, 7 B, .ext12):** at the compare, 5 -> 1; 6 / 7 -> 3, and the byte 1 counts as
  3 there. Nothing else changed: not the detection, not the AF, not the other marks of that task (they read +0x31ed
  themselves). Registers only, no cr_on: Image Aspect is never 5 / 6 / 7 before cr_rst. The hook is inside one 16-byte
  cache line.
- **Names:** the detection module's functions log an index into a name table at 0x609f9054 (688 x 36 B, name at +0 and +16):
  `func_trace_count` 0x6083a8ed's d0. A quick way to name code in 0x60838000..0x608b0000.
- **Test `crop-subject-frames-drawn`:** calls 0x6104274d with one subject in the detection's memory, rear and viewfinder.
  Passes on sf1; `--without` main f281e75: caught (0 frames at 5:4, XPan, 21:9 on both).
- **Camera-only, open:**
  - The frames on the real live view, rear and viewfinder, and their place.
  - SD card build: it empties CPU 0's instruction cache only, so CPU 3 may run the stock compare until its line is
    replaced. Frames that start late or only after a while would point there.
  - At XPan / 21:9 a subject outside the strip may get a frame on the black bars (clip = 16:9's, rows 47..553).
