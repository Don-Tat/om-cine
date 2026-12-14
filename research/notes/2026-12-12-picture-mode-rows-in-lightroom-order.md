---
date: 2026-12-12
status: record
areas: [menus]
branch: feature/menu-order
---

## Picture Mode rows in Lightroom's panel order: the plan

The rows were in an order that was hard to search. They now follow Lightroom's and Camera Raw's panels: Basic, Tone
Curve, colour, Detail, Lens, Effects. LookLab's editor follows the same order. Three steps, all on
`feature/menu-order`, done only after a camera test.

1. **Reorder:** `pm_list` in `firmware/src/editor.s`, LookLab's panels, `docs/USING.md`. The same 19 rows, so no
   code moves. The emulator tests reach rows through `PM_ROWS` in `tools/test/emu_test.py`.
   Pages of five:
   - Picture Mode · WB Compensation · Contrast · Highlight & Shadow · RGB
   - Color wheel · Split toning · Channel Swap · Color Mix · Sharpness
   - Noise Filter · Vignette Correction · Shading · Glow / Clarity · Halation
   - Halation Radius · Film Grain · Grain Size · Border
2. **Halation + Halation Radius and Film Grain + Grain Size, one row each.** INFO steps the row's pages, as on Split
   toning and the curves: Halation: Strength -> Radius; Film Grain: Strength -> Size. The dials set the page's value,
   and the guide names the page. At strength 0 the row reads Off. Unknown: whether INFO reaches our code on a slider
   row (Split toning gets it through `cv_inf` on the wheel's screen). An emulator probe answers that first. If it
   does not, the row needs its own screen.
   Probe (emulator, 2026-12-12, build of d3137ac): INFO on the Halation and on the Film Grain row reaches `cv_inf`
   (the stock hook 0x611c29c2), once a press, so the rows can take INFO. The camera builds the row list from `pm_list`
   once, when Picture Mode opens (`pm_color` hit on the OK only, not on up / down / INFO / dials): its copy is a
   malloc'd u16 array at (column + 100), count at column + 92. Two ways to show the second page:
   A. INFO swaps the row's entry in that array (HL_IT <-> RZ_IT, GS_IT <-> SZ_IT) and redraws the row: both
      camera-tested screens stay as they are. Tried (emulator): Picture Mode open, the array's Halation entry poked
      to RZ_IT, then down to that row: hb_item is still HL_IT and the screen shows Halation. The camera does not read
      the array again after it builds the column, so A is out.
   B. The slider row gets a second mode: its value read, write, ends and labels (editor.s classes 12 / 15) go to the
      radius or size on that page. More code, in four of the column's switches.
   Tried INFO pages on the stock slider (emulator): INFO toggles the mode and the dial writes the radius, but the
   slider panel does not redraw on a write through `manager` (same or changed value). It redraws only from its own
   dial handling, so its first click counts from the stale value. INFO pages on the stock slider are out.
   **Design chosen (2026-12-12, from mock-ups):** each row opens a picture of our own, as Split toning's bar
   (`mkhbar`, `st_place`): a title, the grey note "Photos only: not shown in live view" (neither shows in live view),
   then two stacked bars, wide and centred. Halation: Strength (rear dial) over Radius (front dial). Film Grain:
   Strength (rear dial) over Size (front dial). No INFO. A dial sign beside each bar, the camera's dial labels
   hidden. Values are plain numbers, 1 to the top step. Each scale runs dark on the left to white on the right:
   lower always left.
   **Bloom retired:** Radius is Tight, Medium, Wide = 1, 2, 3. Bloom (v0.40's pass, every film's default) spreads
   about as far as Medium and does not fit a linear scale. Films that use Bloom get Medium, tuned to match Bloom's
   glow: close, not identical. Bloom's code stays as the fallback for a frame too big for the fine cells.
   **Built (emulator only, 2026-12-12, commits d339c4b, 680a7cf):** the moving-widget route of the mock-ups failed on
   the camera before (Split toning panel w4..w6: run-time widget moves are not seen on the camera), so the page uses
   only camera-proven parts. The guide picture widget's static rectangle grows to 680 x 114 (rear x 157, viewfinder x
   116 of its 800); the H / S / L and Split toning bars keep their 400 px at the left, clear after them (mkhbar.PW, the
   stream buffers 16 KB, as w2..w5 had on the camera). The two rows take the wheel row's panel cases (build.py) and
   the Split toning row's Balance footing (page 6 with st_bal: no camera wheel, labels or dial mark); rowpages.s reads
   and writes the values (rear dial through tn_set / sp_all, front dial through st_l / st_r, then the cursor's own step
   for the refresh) and draws card/mkrowpage.py's page (its own 9-bit pool in .ext11; scale colours in palette 62's
   108..116). The front dial steps as Contrast's (om-emu sub+1 down). The row's '*' counts both values (mo_def).
   Bloom: a radius of 0 (as built) runs Medium (hl_sel), and the debug log names it Medium. The Halation Radius and
   Grain Size rows are out of pm_list; their code (hrrow.s row parts, rz_pay icons, the Size row) is now unused.
   Tests: `halation-and-grain-pages-show-both-values`, `halation-page-leaves-the-other-rows-as-they-were`, and the
   radius / grain / dial tests rewritten for the page. Not known (camera only): the wider picture on the camera and in
   the viewfinder, and that the bars still sit where they were.
3. **Highlight & Shadow + RGB as one Tone Curve row.** INFO steps Sh / Hi, Mid, Blk / Wht, Red, Green, Blue. Both
   rows already draw our pages on the camera's H&S screen (`curve5.inc`, `rgbcurves.inc`). Unknown: whether the
   camera's own row name (item 5398) can be replaced. Check that first.
   **Built (emulator only, 2026-12-12, ff7387e):** the row name needs no change: om-emu shows none on the H&S or RGB
   screens. RG_IT is out of pm_list. `cv_inf` takes the H&S row on from Blk / Wht to the RGB page (b5_pg 1, cv_on 1,
   cv_c 0) and steps Red -> Green -> Blue itself (cv_ev5 leaves cv_c alone while b5_pg is 1), then Blue -> Sh / Hi as
   Blk / Wht did. The H&S row's '*' also counts the RGB curves (b5_star calls ck_star). Guides as before: "Color
   [INFO]" on the three colour pages. Tests: `tone-curve-info-steps-through-the-rgb-colours`,
   `tone-curve-star-counts-the-rgb-curves`; the RGB, Mix and five-point tests reach the RGB page by INFO now.
4. **RGB curve pages drawn as Lightroom's.** The graph's area above the diagonal fades toward the channel's colour
   and below it toward the opposite one: red / cyan, green / magenta, blue / yellow. LookLab: an SVG gradient. Camera:
   the curve picture is a paletted OSD stream (`cv_draw`), so a gradient needs palette entries of its own (as the
   Split toning bar's, `mkhbar.PAL_TABLE`) and makes the stream bigger. The curve layer has 32 colours, none a true
   red or blue, and two spare ones already turned blue (`cv_col`). Fallback if a gradient does not fit: one
   semitransparent colour on each side of the diagonal, no gradient: two palette entries, repainted for the selected
   channel. Unknown: whether two entries are free, and whether the layer shows their alpha.
   With the backgrounds, the selected channel's curve and its points are white (camera and LookLab). The other two
   channels' curves are hidden, as in Lightroom.
   **Built (emulator only, 2026-12-12, 5d1ae13):** a 5-step gradient, 64 px a step away from the diagonal, in the
   curve layer's fillers 32..61 (and their copies 160..189): R / G / B x above / below x 5. The entries are opaque,
   mixed in build.py over the graph's grey (29): our picture replaces the graph's pixels on the same plane (om-emu: a
   translucent entry hid the grid and showed the plane's back), so a translucent one would let live view through on
   the camera. cv_draw draws the grid lines (75 / 150 / 225, grey 20) over the tint. om-emu: the 30 entries made
   magenta change none of 34 stock screens (shooting screen and its info views, the super control panel, all 17
   Picture Mode rows, the H&S and wheel pages, 7 menu screens); the worst stream (a zig-zag) is 13.2 KB of the 20 KB
   work area. Mix and the five-point pages pixel-identical to the build before. Test:
   `tone-curve-rgb-pages-tinted-toward-the-colour` (luma at two corners). Not known: that the camera's curve plane
   takes indices past 31 (the palette has 256 entries and the stream 8-bit indices, but the layer's own colours stop
   at 26). If it does not, the RGB pages show wrong colours there: the fallback is two entries (27, 28) rewritten per
   channel.
   The drawn curve already is the applied one (analysis, 2026-12-12): the camera draws each column with `cv_d`, the
   function `st_run` applies, and LookLab plots `curveDelta`, its exact copy (`research/rgbcurves/model.py`). It is a
   smooth monotone cubic (Fritsch-Butland). Unlike Lightroom's spline it never overshoots a point, so a peak is flat
   on top.
5. **RGB curves as smooth as Lightroom's (chosen 2026-12-12).** The tangents change from Fritsch-Butland (monotone,
   flat at a peak) to Catmull-Rom, which overshoots a point as Lightroom's spline does: `cv_prm` / `cv_d` on the camera,
   `webapp/src/curves.ts` and `research/rgbcurves/model.py` together, so the drawing still is the processing. The 20
   built-in films' RGB curves shift slightly; Highlight & Shadow's curves are untouched.
   **Built (emulator only, 2026-12-12, 9a5b6f3):** m[i] = (dQ[i-1] + dQ[i]) >> 1 (the knots are evenly spaced, so
   this is Catmull-Rom), the ends as before. `look-tables-match-the-model` passes on it and catches the build before.
   It overshoots past a lone point by about 7 % of that point's offset (model: black at +7, 336, dips to -23 at
   37 %). The five-point pages' picture uses the same tangents (cv_draw); the camera's own Sh / Mid / Hi processing is
   its own.

**Camera test 1 (cam1, E1479999.BIN 943ff7e5…, 2026-12-12), feedback:** the Halation and Film Grain pages' text too
small; widen the area to the screen's width except the left column; Halation's scales in oranges, not greys; Channel
Swap's left cell needs an icon ("Off" alone does not say what the row is). Done in cam2 (emulator only):
- Width: not possible. The viewfinder already shows the box from x 116 to 796 of its 800, and the one picture serves
  both screens. Height: not either. A taller box needs top padding in the H / S / L and Split toning bars' streams
  (43 tokens a row at 680 px; their worst is 15.6 KB of the 16 KB buffers, the most malloc gives). No spare scratch RAM
  is left for bigger buffers (about 4.7 KB to EXT_END; HR_WRK / dg_b0 are in use at a still).
- Bigger letters in the same 680 x 114: title cap 21 -> 26, note 13 -> 17, names and values 16 -> 21; rows 38 / 38 /
  38. The letters' outline is 2 px dark only (mkguides.edge's outer rings dropped): with them the worst stream was
  18.5 KB, now 15.8 KB.
- Halation's scales dark to bright orange (pg_pal holds both pages' 9 colours; pg_spal picks by pg_key's page).
  Test: `halation-page-scales-orange-film-grain-grey`.
- Channel Swap's left cell: a two-way arrow over red, green and blue squares in the order the swap gives, the word
  below (mkicons swap_cell), in the Halation Radius row's six picture slots (IC_RZ0..+3, IC_RZS, +1).

After steps 2 and 3, 16 rows:
- Picture Mode · WB Compensation · Contrast · Tone Curve · Color wheel
- Split toning · Channel Swap · Color Mix · Sharpness · Noise Filter
- Vignette Correction · Shading · Glow / Clarity · Halation · Film Grain
- Border

## After camera test 1 (emulator only)

- Contrast moved to just above Sharpness (camera rows and LookLab):
  - Picture Mode · WB Compensation · Tone Curve · Color wheel · Split toning
  - Channel Swap · Color Mix · Contrast · Sharpness · Noise Filter
  - Vignette Correction · Shading · Glow / Clarity · Halation · Film Grain
  - Border
- RGB page draw: tint filled by runs, spans for the selected curve only. 10.5M to 9.7M emulated instructions a click,
  pixel-identical.
- Blacks / Whites stay the curve's end points, drawn through the tone step's own remap (b5_map). At ±7: Blacks + lifts
  the floor 5.5 %, Whites - lowers the top 6.8 %, Blacks - / Whites + crush / push the ends' shades (about 3.4 % at
  25 % / 75 %). They act like Lightroom's draggable curve end points, not its Basic Blacks / Whites, so no row of
  their own. Sh / Mid / Hi are still drawn from an estimate (2 CV_STEP a step), not measured.
- Kept as is: curve strength and clicks (RGB ±7 × 1.2 %, Blacks / Whites as built). Changing either changes saved
  looks and presets.
- Sh / Mid / Hi measured in om-emu? No (2026-12-12). The development function 0x605196b4 on a fake live-view job
  (as `live-view-tone-tables-follow-a-change`) builds the gamma tables (O+1252..) and picks the luminance LUT
  (0x605186f4 returns a fixed table, identity for this job), but neither changes with Sh +7 set on the camera's page
  (setting 978) nor with any one request byte R+8..R+2063 set to 3 (bytes R+0..7 and R+1552..1807 crash om-emu's
  heap). So the camera applies Highlight & Shadow somewhere om-emu does not show (a request field set only with
  others, or the image processor). Next way to measure: one RAW developed in the camera at Sh / Mid / Hi values,
  each JPEG compared pixel by pixel with the 0 one.
- Color Mix moved above Channel Swap (pm_list, PM_ROWS, USING.md, LookLab).
- Tone page (emulator only, 2026-12-12, build out-mo-w19): the H&S row opens on our five-point curve as one page,
  driven as the RGB pages. Front dial picks the point (b5_p 0..4: Blacks, Sh, Mid, Hi, Whites), rear dial moves it
  (Blacks / Whites through b5_bw, Sh / Mid / Hi written with SetValue to 978 / 977 / 976 + 3k, flagged by b5_own so
  cv_sv lets them through). Header Level / Pt as the RGB pages. INFO: Tone -> Red -> Green -> Blue -> Tone (cv_on 3
  for Tone). Guide "Tone [INFO]", LookLab's name. Reset (OK held) puts the film's five values back (t5_chg checks Sh /
  Mid / Hi against the film record too). The camera's own Sh / Hi and Mid pages are no longer reached on COLOR 1..4.
  The old Blk / Wht page code (b5_t / b5_sel path in cv_inf) is now unreached, left for a cleanup.
  Tests rewritten for the flow: `tone-page-front-dial-picks-the-point-rear-moves-it`, `tone-page-back-on-returning-to-the-row`,
  `tone-page-header-in-the-cameras-places`, `tone-page-guide-reads-tone`, `tone-page-draws-whites-at-the-curve-end`,
  and the five-point star / reset / guide-key tests on point picks.
- Cleanup and speed (emulator only, 2026-12-12, build out-mo-w22): the camera's own Sh / Hi and Mid pages are not
  reached on a film any more, so their code is out: the five-value header (b5_lk and its 75 pictures, b5_cmp), the
  Blk / Wht page's INFO steps and panel selectors (b5_sel, b5_t), the guide swap (b5_mid, cv_ic8), our curve on the
  camera's pages (b5_c0), b5_ev0. ext15 138272 -> 68056 B. On a film's H&S row INFO from the camera's page (before the
  row's update puts ours on) goes to the Tone page.
- RGB page draw: the tint filled a word at a time, no row clear first, and 16 pixels of one colour packed as one token
  without the byte scan. Pixels identical on Tone, R, G, B and Mix. A rear-dial click: 1.43M -> 1.04M emulated
  instructions over idle (Tone page 0.67M, a stock Contrast click about 0.55M).
- RGB page tints as translucent as the camera's own graph grey (palette entry 19, 0x99282828): the grey moved toward
  the colour, alpha 0x99. Was opaque, mixed over that grey. How live view shows through is camera only.
- End points drawn whole over the graph's edge (emulator only, build out-mo-w26): the curve picture is 316 x 316, 8 px
  of margin round the 300 graph (CV_PM), and the curve object's box (id 3991, class 0x6135993c, x 544, y 150, 300 x 300
  as stock) grows to 536, 142, 316 x 316. The page takes the object's clip from its box before the object's own draw,
  so the box grows one lookup earlier, at the draw of picture 4145 (the object 0x1a0 below ours, om-emu; class and id
  checked before any write). The camera's own H&S page gets the stock box back (cv_ic8). Past a curve end that the
  camera clips (Blacks < 0: output 0 up to about 6 %; Whites > 0: 4095 near the top; the same on R, G, B), the black
  point sits where the curve leaves 0, along the bottom, and the white point where it reaches 4095, along the top.
  Tests: `tone-page-end-dot-drawn-whole-over-the-edge`, `tone-page-black-dot-slides-along-the-bottom`,
  `tone-page-white-dot-slides-along-the-top`, `rgb-page-black-dot-slides-along-the-bottom` (each caught on out-mo-w23).
- RGB pages' background as pictures of their own (emulator only, build out-mo-w27): picture 4145 is the camera's
  graph (304 x 304 at 542, 148: a 2 px outline, entry 20, its grey inside, entry 19, the middle grid lines). On the RGB
  pages cv_ic returns ours in its place (rgbpics.rgb_graph, cv_ent 17..19): the same outline, a 4 x 4 grid, above the
  diagonal one solid tint toward the colour, below one toward its complement (palette 32..37, the graph grey moved
  0x50 / 255 toward the colour, alpha 0x99; was 5 bands each side, 32..61). The curve picture is then cleared every
  row as on the Tone page. A rear-dial click on Red: 1.04M -> 0.47M emulated instructions over idle. The three
  pictures: 37 KB of .ext15 (68240 -> 105504 B). LookLab's RGB panel draws the same solid halves.
- Halation and Film Grain pages as sliders (emulator only, build out-mo-w28): each value a slider drawn in the style
  of the camera's own (our drawing, card/mkrowpage.py scale): - and + at the ends, a grey line (entry 11) with a dot
  at each step, a white dot above the value as built (Strength 0, Radius / Size Medium), a lime knob (palette 62
  entry 108, 0xffd4ec00, on both pages; was Halation's orange and Film Grain's grey cells with carets). The steps span
  scale columns 40..368 on both bars; each step's part keeps rowpages.s's uniform widths (408 / n), the knob inside
  its own part. .ext11 53328 -> 55072 B.
- Tone Curve points 1 px bigger (build out-mo-w29): radius 6, the selected 9 (CV_R, CV_RS; were 5 / 8). The picture's
  margin 12 (CV_PM, 324 x 324) and its row at CW_ROW 3612, so the row's margin stays clear of hi[2] (ends at 3600).
- Halation and Film Grain titles as the camera's own (build out-mo-w31): regular weight (was bold), letter height 32
  (34 rows with the ascenders, as the camera's "Sharpness", om-emu: rows 460..493), centred on screen x 450 as the
  camera's titles. The note shortened to "not shown in live view" (cap 17) and set at the picture's right end: the full
  note no longer fit beside "Film Grain".
- WB Compensation moved after Channel Swap: the tone and colour rows first (pm_list: Picture Mode, H&S, Color wheel,
  Split toning, Color Mix, Channel Swap, WB Compensation, Contrast, ...).
- "Curves" title on the curve pages (emulator only, build out-mo-w33): the H&S page's guide is two objects at x 360,
  y 528, 180 x 50: its frame (object 966, picture 10172) and its picture (object 967, 0x1a0 above). At the frame's
  draw (before the picture's clip is taken) the picture's object grows 70 rows up on the Tone and RGB pages, stock
  elsewhere (Mix, the camera's own page); its pictures (rgbpics.titled: cv_ent 16 Tone, 20 Color) carry "Curves" in
  the camera's title style over the guide, which stays where it was.
- One grid on all curve pages: the Tone page shows our grey graph too (cv_ent 21: the camera graph's outline and grey,
  lines every 75 px, as the RGB pages'); the RGB pages' points not selected grey (entry 20) as the Tone page's. .ext15
  125776 B of 139264.
- Color Mix page without a graph (build out-mo-w34): picture 4145 is the blank picture on the Mix page (the camera's
  grey square and its middle lines gone, the ring over the live view), and three grey lines from the centre to the
  picture's edge split it in thirds between the colours (-30, 90, 210 degrees: mx_tk entries 3..5, drawn with the start
  marks). LookLab's Mix panel draws the same.
- Retired rows' plumbing removed (build out-mo-w35): Blacks / Whites (BK_IT, WH_IT), G-M (GM_IT), Tone Balance
  (TB_IT), Grain Size (SZ_IT), Halation Radius (RZ_IT) and the separate RGB row (RG_IT) lose their item-table entries,
  row-switch entries, titles, option lists, strings and left-cell cases. it_tab is now the stock 17 + our 10 (count
  byte 27 at 0x611d0422 / 0x611d0859). Kept: the values and their pages, the bar ids the pages ask fl_isdef with (BWB,
  SZB, RZB), the bar-id classes in sl_slot and sl_set0, the WB grid scene, and the ic_list slots (positional).
  Changed bytes: only row-switch table entries, plus three pointer words that now match stock in one byte by chance.
  .ext14 15776 B, .ext15 125480 B.
- Bug fixed (build out-mo-w36): the "Curves" title code put the guide picture's object back to stock (y 528, 50 rows)
  on every page whose guide frame is picture 10172, so the colour wheel's "H/S/L [INFO]" and Split toning's "Split
  Tone [INFO]" hints (their guide grown to 114 rows at y 464) were cut off since out-mo-w33. It now goes back to stock
  only from the curve pages' own box (y 458). color-wheel-bar-has-an-info-hint, color-wheel-hsl-bar-sets-its-own-colours
  and split-tone-bar-has-an-info-hint failed on w34 / w35 and pass on w36.
- Halation / Film Grain pages on the camera's slider ground (build out-mo-w39): the two bars' ground is palette 62's
  entry 52 (0x99282828; om-emu luma 29 over black, the same as the Contrast bar's), the title band clear over the live
  view, the title left-aligned again (regular weight, cap 32) with the note after it. Rows: title band 46, bars 34 each
  (the slider line fixed at row 19), still 114 in all.
- More room for the sliders (build out-mo-w40): the guide picture widget (0x61451e50) 680 x 120 at y 464 (was 114);
  the camera centres a picture in its widget (om-emu: a 114-row bar in a 136-row widget drew 11 rows lower), so the
  colour wheel and Split toning bars carry mkhbar.BOT = 6 clear rows under them (hb_join / st_join: BAR_CLRT rows) and
  draw exactly where they did (om-emu shot identical to w39). The Halation / Film Grain page: title band 38 rows, bars
  41 each (were 34). Reaching the screen's bottom (136 rows) did not fit: the page's stream is 17,444 B there, over
  HB_BUF's 16,384 (malloc's 16,448 B cap); at 120 rows its worst is 16,268 B. Every row costs at least 43 tokens
  (680 px in runs of 16), clear or not.
- Build out-mo-w42 (emulator only):
  - Halation / Film Grain: title band 44 rows, bars 38 (the title 7 rows clear of the box).
  - Color Mix page titled "Color Mix" over its "Color [INFO]" guide (cv_ent 20; the guide object grown on all three
    curve-panel pages now, cv_on 1..3).
  - The RGB pages' guides name the colour: "Red / Green / Blue [INFO]" under "Curves" (cv_ent 22..24, by cv_c), as the
    Tone page's "Tone [INFO]". Each titled guide is ~5 KB (its own copy of the title): .ext15 overflowed by 3.3 KB, so
    the Mix guide's stream lives in .ext11 (60,912 of 65,536 B); .ext15 135,992 of 139,264.
  - Mix diagram: three rings at strength -7, 0, +7 (radius 62, 90, 118: MX_RINGS, mx_rg tables), the splits from the
    centre to the outer ring. .ext12 131,024 of 131,072 B (the ring tables): no room left there.
- Build out-mo-x46 (emulator only):
  - One graph picture for the four curve pages (Tone, Red, Green, Blue), in place of four: its two inside colours are
    curve-layer palette entries 32 / 33, set per page at run time (rgbcurves.inc cv_tset: the table at 0x614a5fe0 and
    its +128 copies, then GPISetPalette). The Tone page sets both to the camera graph's grey 0x99282828. Saves ~36 KB.
  - GPISetPalette's layer for the curve plane is **2** (emulator): layer 0 updated the table but not the screen (every
    page kept red's tints); layer 1 is the guide plane (palette 62).
  - The Mix page's guide names the colour too ("Red / Green / Blue [INFO]" under "Color Mix", by cv_c).
  - The Mix wheel is a stored picture (rgbpics.mix_wheel, 304 x 304, 12,004 B) in the graph's place: each colour's
    third in its tint (entries 34..36, the RGB graph's tint toward that colour), three rings, the splits, the start
    marks and the centre. mx_line draws only the spokes and dots: the ring tables and code left .ext12
    (130,144 of 131,072 B). cv_ent: 16 Tone guide, 17 graph, 18..20 RGB guides, 21..23 Mix guides, 24 Mix wheel.
  - static:changed-bytes: the stub-pointer run 0x60e81e09:2 is now 0x60e81e08:3 (two pointers into our code moved;
    the low byte at 0x60e81e08 no longer matches the stock byte by chance).
- Build out-mo-x51 (emulator only; x46 camera-tested: looks right, the dim dots hard to see):
  - The Mix wheel's thirds at alpha 0x55 (rgbpics.wheel_argb) instead of the graph's 0x99: the dim dots stand out.
    Palette values only, no code or draw cost (a black outline would cost a disc a dot each row).
  - cv_ent 1..3, 5, 6 (the old "R" / "G" / "B" header labels, "Color [INFO]" guide, RGB row cell) retired to 2 x 2
    blanks, keeping the numbering: .ext11 49,072 B (-5.2 KB); Mix, Tone, Red, Green shots pixel-identical. 10..12 (the
    header's middle "R" / "G" / "B") are still drawn: blanking them lost the header's letter.
  - LookLab's Mix panel draws the same tinted thirds.

## PR 152 camera test (2026-12-13), feedback and fixes (emulator only)

- **Curves / Color Mix title cut off on one camera (SD card build):** only rows 35..85 of the 120-row titled guide
  showed, a little lower than in om-emu. That is the titled picture centred in the guide object's stock 50-row box: the
  growth at the frame's draw had missed the guide object. It looked for it at a fixed 0x1a0 past the frame's object;
  om-emu's dump shows each object followed by small blocks of its own (0x2c, 0xc, then 0x12c for the frame, 0x8c for
  the guide), so the gap depends on where the heap had room. Now `cv_fnd` finds the object by class, id and parent
  (+20) nearest the frame within 16 KB either side (the curve object's box too), and a guide whose box is not the grown
  one gets the guide without its title (rgbpics entries 1..3, 5), never the cut picture. Test
  `curve-pages-guide-whole-in-a-stock-box` (the search made to fail through `cv_gid`); the same failure on the PR
  build (e90b3d9b, the id compare poked) draws the camera's strip and fails the test.
- **Note:** "not in live view", letter height 21 (was 17), right-aligned with the box.
- **Vignette and Glow / Clarity as row pages:** the Shading row is out of pm_list; the Vignette row (VF_IT) opens a page
  of Shading (front dial, the camera's setting 912 + k: read with `sget`, written with SetValue from the dial's own
  event, never inside the rear dial's tn_set write) and Correction (rear dial, slot +52, Off / On words drawn as the
  camera's own Off / On row: white, the selected on its olive 0xff6e8501, palette 62 entry 109). Glow / Clarity (GL_IT)
  is a page of one slider (rear dial, slot +49, shown + Glow), "Clarity: not in live view" under its - end: Glow shows
  in live view (s_lv's flag, combiner 12), Clarity does not (combiner 12 takes no gain over 1024).
- **Page layout:** each slider step sits at the centre of its own cell, the - and + in parts before and after the
  cells, so the knob of an 11-step slider stays in its cell (cells cut per knob position made the tables 27 KB too
  big). The line runs from - to + as on the camera's own slider.
- **Space:** the pages' tables and pool (~39 KB) moved to .ext16 (section 4's gap, GX5): .ext11 had no room for them.
  Worst page stream 15,564 B of HB_BUF's 16,384.
- **Why the box costs so much:** OSD type 11 runs are at most 16 pixels, so a 680-pixel row is at least 43 tokens
  (~69 B) even all one colour, clear included: ~8.3 KB for the 120 empty rows. A bigger box or bigger letters need a
  picture type with longer runs (not looked at yet).
- Row pages on the camera's slider band (emulator only, builds out-mo-y4 .. y7): the stock slider screen draws its ground as
  its own picture, 10957 (900 x 90, rear) / 10956 (800 x 90, viewfinder), at (0, 510), from firmware (no stream
  buffer). The wheel screen's frame widget (object 966, picture 10172) is looked up twice per draw: first with MDR
  HS_HDRAW (the object at (16,sp)), then again for the picture actually drawn. On the Halation, Film Grain, Vignette
  and Glow rows (hb_item) rgbcurves.inc answers both with the band, sets the frame's box to the band's, and moves
  the guide 3 rows higher (y 461): title band 52 rows, bars 34 each, the title's baseline 12 rows over the band. Elsewhere both go back to stock (pg_fsv). The page's
  bar ground is now clear (mkrowpage GROUND 0), so the band shows through. Picture types: every large picture is
  type 11; type 10 (4 bpp, 16 colours) cannot hold our palette entries 52 / 108 / 109. Test:
  row-pages-on-the-camera-slider-band (caught on out-mo-y3).
- Band, take 2 (out-mo-y7): changing the frame's and the guide's boxes during the draw broke Picture Mode opened
  straight onto a row page (out-mo-y5: the camera's partial redraw used the old boxes, our page drawn 157 px right,
  no band). Now no box changes at run time: the frame's layout rectangle is the band's (build.py 0x61451e40: 0, 510,
  800 / 900 x 90), the guide stays at y 464 (the title's baseline at page row 34, 12 rows over the band), and the
  lookups only pick the picture: the band on the row pages, clear on the wheel and Split toning rows (in the band's
  box the 180-px frame's bottom edge showed under their bars), stock elsewhere. Curves and Color Mix pages pixel-identical.
  The Vignette row's left cell: the camera's Shading icon (16244) for both values.
- Band, take 3 (out-mo-z2, after merging camera tests 2 to 5): the camera never looks the wheel screen's frame
  picture up through cv_ic (camera test 3, "guide frame lookups 0"), so take 2's lookup swap would draw nothing there.
  Now the frame's picture is the band in its layout (build.py: the three state entries at 0x61451d60 / 70 / 80,
  10172 / 10173 / 10172 -> 10957; only the frame's record 0x6145213c points at that table), in the band's box. It
  shows under every page of the wheel screen: the row pages, the colour wheel and Split toning bars (their own dark
  box over it). In the viewfinder the 900-px picture is clipped to the 800-px box. Curves and Color Mix (the H&S
  screen) unchanged. Names and values 22 px with their outline (the label part 212 + 40 px); worst stream 16,348 B.
- Corrections (build out-mo-c4, emulator only): the Vignette page is now Corrections, Vignette Correction (rear dial,
  slot +52) with Noise Filter (front dial, Off / Low / Std / High, slot +51), on the VF_IT row in Noise Filter's old
  place; Shading (5399) is the camera's own row again, after it. Noise Filter is read as the Noise Filter row read it
  (pg_nr: sl_slot + SL_VAL; the camera's own Noise Filter when the look keeps it) and written by SetValue(NRB + k)
  from the front dial's own event (pg_nset, sl_set's class 3 path). Dead end: the stock getter sget (0x603f0111)
  knows only the camera's ids; but the om-emu fault on the row (pc 0x60070c9a, at the cursor's step onto it) was a
  0 px part: "Noise Filter" needed the name column 222 px, which left the words rows' filler part (LW - NW - DW)
  0 px wide. LW / SW 270 / 400 (filler 8); mkrowpage now asserts the filler > 0. Worst stream 16,372 B. Left cell: our
  icon (mkicons corr_icon: a grey frame, its left half vignetted and specked, its right half clean), ids IC_V0 / IC_V1.
- Camera-drawn text (analysis, for later): every object of the wheel screen (958..967, records 0x61451ed0..0x61452190,
  0x58 bytes each) is a picture object (type 0x8003, its states {0xffff, 7, 7, picture id}): the "Sat" / "Tint"
  labels are pictures 0x1075.. too. The layout's text objects are type 0x8010 (194 of them, 0x61400000..0x614a0000):
  their records hold no string; the menu code sets the text at run time. Camera text over our pages would need a
  0x8010 object added to the wheel screen's layout (static, as the band's DATA) and the call that sets its text.
- Look round (c59c8d7, camera-tested 2026-12-13): the note ("not shown live") 24 px, the slider lines black (palette
  62 entry 7) as the camera's own. A light grey note (its own palette entry 0xffcccccc, read back opaque at run time
  in om-emu) still looked partly see-through in the viewfinder: all row-page text is now white (entry 10), the
  Glow / Clarity end names too, each word's soft edge white as well to keep the runs long. The scale 386 px (11-step
  cells 32 px) for the stream room: worst stream 16,292 B. The Mix wheel is as tall as the curve graph (rings 63, 98,
  133: MXR 98, 5 px a step), its rings 1 px and its splits 1..2 px (the centre falls on a pixel corner) in the grid's
  grey, its spokes white as the curve line; the dots keep their colours. The H/S/L and Split Tone INFO hints start
  at screen x 181 with the row pages' titles (mkhbar HINT_X 22).
