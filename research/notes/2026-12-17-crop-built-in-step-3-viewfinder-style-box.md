---
date: 2026-12-17
status: camera-tested
areas: [crop, screen-info]
branch: feature/crop-built-in
issues: [204]
---

## Crop modes built-in, step 3 (cb4): the shooting screen at the crops; viewfinder Style 1 / 2's picture box (camera-tested)
- **Emulator check first (cb3):** rear screen, every om-emu info screen (basic, level, image only), and viewfinder
  Style 3, at XPan / 21:9 / 5:4 against 16:9 / 4:3: the grid thirds, the crop's edge lines, the level and the AF
  target all sit in the strip. Nothing to change there (most of it through cr_gv's remaps; making those built-in is
  clean-up, step 7).
- **Viewfinder Style 1 / 2 (camera, cb3):** "it shows the correct ratio, but the outside gridlines are the 4:3 (for
  5:4) and 16:9 for the other two". In these styles 0x6123853c's other branch (0x61238837..) writes styles 2..7
  (4:3 2, 3:2 3, 16:9 4, 1:1 5, 3:4 6), which the frame-line lookup 0x61176b7a has no entry for: no frame lines at
  any ratio. A second lookup, **0x6117d010**, draws a box round the picture from **table 0x60378140**, 6 x {u16 style,
  i16 x0, y0, x1, y1} in the viewfinder's 1024 x 768 (drawn one px up / left of its numbers): 4:3 (52, 2, 972, 691),
  16:9 (2, 60, 1022, 633). Its only reader: `add 0x60378140,a1` at 0x6117d036. Bisect (each of the 16 cr_gv sites
  pointed back at the getter by a runtime poke): site 0x61238839 alone decides the box.
- **A style of our own does not work:** styles 33..35 with the crops' boxes (table relocated, count 6 -> 9) were found by
  the lookup (om-emu: the match at 0x6117d041 with 33) but nothing was drawn; a runtime poke of style 4's own box drew
  it at once. The box drawing knows only the camera's styles.
- **Fix cb4:** the table is read from a copy, `cr_ebt` (.ext12, patch site 0x6117d038, 4 B: the lookup's address
  word); `cr_ebx` holds the camera's 4:3 / 16:9 boxes and the crops' (16:9's narrowed, centred, to XPan's height
  (24/65)/(9/16): (2, 158, 1022, 534); 21:9's (3/7)/(9/16): (2, 128, 1022, 564); 4:3's narrowed to 5:4's width 15/16:
  (81, 2, 943, 691)). cr_gvf (each pass of 0x6123853c) writes the camera's boxes back, cr_fst at a crop the crop's
  box into the 16:9 (4) / 4:3 (2) entry; the style stays the camera's. XPan -> 21:9 directly (style 4 both) redraws.
- **Tests:** `crop-frame-box-in-viewfinder-style-1` (XPan rows 157 / 533, none at 59; 21:9 127 / 563; 5:4 columns
  80 / 942, none at 51; 16:9 back at 59 / 632) and `-style-2` (XPan). cb4: pass; `--without` cb3: caught. 67
  crop-related tests pass.
- **Camera (cb4, 2026-12-17):** passed ("test worked!"). Log: Image Aspect 5, "frame lines set to the crop 166".
- **Not looked at:** focus stacking's frame (0x61238902, setting 1356, its own writer at +2960), HDMI output.
