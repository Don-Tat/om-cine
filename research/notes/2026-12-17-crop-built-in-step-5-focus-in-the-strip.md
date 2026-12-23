---
date: 2026-12-17
status: camera-tested
areas: [crop]
branch: feature/crop-built-in
issues: [204]
---

## Crop modes built-in, step 5 (cb5): the AF area and target kept to the crop's strip (camera-tested, cb8)
- **Owner, 2026-12-17:** "focus should only cover visible strip just like every other crop mode".
- **Before (cb4, om-emu):** the AF target screen at XPan / 21:9 showed 16:9's area outline and the Single target moved
  to 16:9's top row (rear y 63), into the bar; at 5:4 4:3's outline, the target to x 51 (the strip starts at 75).
- **How the camera keeps a target in its area** (all on the 39 x 27 AF point grid, index = row x 39 + column, centre
  526): an area table **0x615ee5c0**, 15 x {u8 key, column min, max, row min, max} (key 1 = 4:3 0..38 / 0..26, 2 =
  3:2 rows 2..24, 3 = 16:9 rows 4..22, 4 = 1:1 columns 5..33, 5 = 3:4 columns 9..29, 6.. combined / smaller areas),
  read in three places, each by a key of its own:
  - **0x6129212b** (8 callers: the screens' outline and drawing, the move's reset 0x6119dbf5): the key from the GUI
    screen spec, which cr_spec (crop round 3) gives the crop's base: 3 / 1.
  - **0x61291330**, the target's move (the arrow keys, from 0x6119d769): the same spec key at 0x6129136d (or
    0x612925b1's), an inline search at 0x612913a2.
  - **0x612926b2** (from 0x6119c350): its key from **0x612925b1**, Image Aspect read as it is: 1, 2, 3, 4, 9 -> 1..5
    (other cases for settings 34 / 3265 / 822), **anything else -> 0, found nowhere**: the caller then clamps with
    stale stack bytes.
  - Then the setting check of the position (1338) **0x603f42e5**: limits from the centre per Image Aspect, x at
    **0x6035f79c**, y at **0x6035f7c8**, 4 B {i8 max, min}, then {max, min} with the Digital
    Tele-converter on (corrected 2026-12-22: not the larger targets; [focus points](2026-12-22-crop-built-in-focus-points-and-area.md)) (4:3 x
    +-19 / +-9, y +-13 / +-6; 16:9 y +-9 / +-4). Ids 5..8: +-19 everywhere (no limit).
  - And the AF module's own grid windows by id (0x60a3cd1e fine, 0x60a3cd4a coarse; crop round 2 gave the crops their
    base's).
- **Dead ends:** limits alone (try 1): the screen still stepped to 16:9's row 4, the check refused it, and the screen
  reset the target to the far side (looked like a wrap). A note of the spec's true ratio taken in cr_spec was stale:
  the screen caches its area when it opens (0x611850ad), before a new spec is built. The per-ratio lists at
  0x615050e4 / 0x615051d4 / 0x615052f4 (trans_cycle_index, 0x6119c928) are the edge cells of an 11 x 11 grid for the
  "All" cycling, not the target's area.
- **Fix cb5** (each crop: the window of points inside its strip, centred, as the camera's own 1:1 / 3:4 rows are: a
  row 144 px of 3888, a column 133 px of 5184): XPan rows 7..19 (39 x 13), 21:9 rows 6..20 (39 x 15), 5:4 columns
  2..36 (35 x 27).
  - crop.py: `cr_akt` (.ext12) = the 15 stock rows + 16 XPan, 17 21:9, 18 5:4; the three lookups read it (patch sites
    0x61292130 via the hook, 0x612926f5:4, 0x612913a4:4) with count 18 (0x61292157, 0x6129272a, 0x612913cb). The AF
    grids: XPan 39 x 13 / 19 x 7, 21:9 39 x 15 / 19 x 7, 5:4 35 x 27 / 17 x 13. The limits: XPan y +-6 / +-3, 21:9
    y +-7 / +-3, 5:4 x +-17 / +-8, the other axis as the base's.
  - crop.s: `cr_akr` (hook 0x6129212f, 6 B, stock `fcdec0e55e61`) and `cr_akm` (hook 0x61291370, 6 B, stock
    `fccdbe115f61`): key 3 at Image Aspect 6 / 7 -> 16 / 17, key 1 at 5 -> 18 (macro AKMAP; Image Aspect from CR_A1,
    only with the switch at photo, UI_PSW 2). `cr_akq` (hook 0x612926ad, 5 B, stock `8814dfe020`, the key function's
    own return): key 0 at 5 / 6 / 7 in photo -> 18 / 16 / 17. The debug log line counts the lookups given a crop's
    area ("; AF area kept to the crop N").
- **om-emu, cb5:** the Single target stops at the strip's edge at XPan (rows 138..410 on the rear), 21:9 (113..410),
  5:4 (columns 110..725), as at 16:9 / 4:3 (no wrap); the outline is the crop's; "All" covers the strip only. Small /
  Cross / Middle / Large stay in the strip; at an edge part of a zone can be cut off by the outline, as the camera
  does at 16:9's bottom-left. Video with XPan saved: the same area as video with 4:3 saved.
- **Tests:** `crop-af-target-kept-to-the-strip` (cb5 pass, `--without` cb4: caught),
  `crop-af-target-stock-ratios-unchanged`, `crop-af-target-video-keeps-its-area`.
- **Camera-only:** where the camera actually focuses (om-emu has no AF): the AF module's grid windows decide which
  points it uses; touch AF; face / eye detection's area; the viewfinder; video on the camera.
- **Camera, cb5 (owner, 2026-12-18):** "it mostly worked. in 21:9 and xpan the further away from the center the more
  offset the focus becomes". The target stayed in the strip, but the camera focused further out than the point, the
  more so the further from the centre. The AF module spreads its grid over the base ratio's frame (16:9 at XPan /
  21:9, 4:3 at 5:4, as cr_gv maps the ratio), not over the crop's strip, so cb5's smaller grids made each row a bigger
  step (wrong, see [focus points](2026-12-22-crop-built-in-focus-points-and-area.md): the grid is a window of fixed points) (XPan 19 / 13 = 1.46 times, 21:9 19 / 15 = 1.27 times; 5:4's columns 39 / 35 = 1.11 times). The camera's own
  1:1 / 3:4 windows work because those ratios crop the AF frame itself.
- **Fix cb6:** the AF grids back to the base's (round 2's: XPan / 21:9 39 x 19 / 19 x 9, 5:4 39 x 27 / 19 x 13). The
  strip is kept by the limits and the target screens' area, unchanged. `crop-xpan-display-area-and-af-grid` checks all
  three crops' fine and coarse grids (`--without` cb5: caught). Emulator only until the camera test of cb6.
- **Camera, cb6 (owner, 2026-12-18):** "still not lined up": the focus lands closer to the centre than the target,
  both up / down and left / right, in the green box and in the photo. So the grids were not the cause (left / right
  never changed: 39 columns throughout).
- **The cause:** the AF module (CPU 0, section 4) keeps its own copy of Image Aspect in its settings block
  (**0xa33f2c9c**, the getter 0x609b3481; the ratio at +20 = **0xa33f2cb0**, read at (20,a0) by 34 sites in its code:
  the grid sizes 0x60903e55 / 0x60903e88, areas, points). It is written at 0x609b38e9 / 0x609b3b2b from **0x609b3c1f**:
  `mov 12417,d0; mov 0,a0; clr d1; call 0x60063380` (Image Aspect), then `cmp 10; mov 3`: the camera's own 17:9 is
  given as 16:9 there. The crops reached it as 5 / 6 / 7. (Setting 1338 in that code is a log line number, not the
  setting: a dead end.)
- **Fix cb7 (`cr_afi`, `.hook_cai` 0x609b3c2c, 6 B, stock `81 15 a5 0a c9 04`, -> .ext4, section 4 to section 4, no
  gate):** after the read, 5 -> 1, 6 / 7 -> 3, 10 -> 3 as before; back at 0x609b3c34 (`extbu d0; ret [],4`). .ext4
  1768 / 1776. Log: "; AF ratio given the base N". om-emu runs this code: 0xa33f2cb0 = 3 at XPan / 21:9, 1 at 5:4
  (`crop-af-module-takes-the-base-ratio`; `--without` cb6: caught), 3 / 1 at 16:9 / 4:3
  (`crop-af-module-stock-ratios-as-they-are`). The AF grids for 5 / 6 / 7 are no longer read. Emulator only until
  the camera test of cb7.
- **Camera, cb7 (owner, 2026-12-18):** "still offset"; at 16:9 the focus is on the target. Log: "AF ratio given the
  base 1467" (cr_afi ran). The owner's video (XPan, Single at the strip's left edge, then its top-left corner): the
  green AF box at **0.89 of the target's distance from the centre, both ways** (corner: 297 / 335 across, 106 / 117
  up, video px): 8/9, 4:3's screen scale over 16:9's.
- **om-emu, cb7 (memory dumps at the same keys, 16:9 and XPan):** the AF module's point is the same at both (0xa33ca5e4
  / e8: {x, y} in the detection's 640 x 480 picture, a column 640/39, a row 480/27; at XPan the top row is 7, y 133;
  at 16:9 row 4, y 80). So the point handed over is right.
- **The cause:** 0x60046a03 picks the row of the per-screen frame -> screen tables (0x6036de7c; rear rows {900, 600,
  x / y scale, x0, y0, clip}: 4:3 10/8, x0 50; 16:9 45/32, y0 -37) by ratio: 1, 3, 2, 4, 9, 10 -> 0..5, anything else
  0, 4:3's. Its callers: 0x60046dda (a section 1 box -> screen helper) and the CPU 3 drawing (0x6104254e, 0x6104278c =
  the subject frames, which cr_sf already gives 3, 0x61042847, 0x610428d8, 0x61042ce5). At XPan / 21:9 the AF boxes
  got 4:3's row on a picture drawn as 16:9's: 8/9 toward the centre. 5:4 gets 4:3's row, right for it (the owner saw
  no offset there).
- **Fix cb8 (`cr_rowp`, `.hook_crp` 0x60046a19, 6 B, stock `a0 0a c8 14 ca 14`, -> .ext1, section 1 to section 1):**
  the picker's last compares: 10 -> 5 as before, 6 / 7 -> 1 (16:9's row); 5 and the rest -> 0. Log "; boxes on 16:9's
  row N". Test `crop-box-row-as-the-base` (the picker called for 1, 3, 2, 4, 9, 10, 5, 6, 7, 8; `--without` cb7:
  caught, 6 / 7 row 0). Open: the owner also saw the photo's sharp spot at the green box; if cb8's box is on the
  target and the photo is not, the focus itself has a second cause. cb5 / cb6 / cb7's changes stay (the target kept
  in the strip; the AF module given the base ratio, as the camera's 17:9).
- **Camera, cb8 (owner, 2026-12-18): passed** ("test worked!"): the green AF box on the target at XPan. Log: "AF
  ratio given the base 2051; boxes on 16:9's row 61". Step 5 is cb5's area and limits + cb7's AF module ratio + cb8's
  box row (cb6's grids are cb4's again).
