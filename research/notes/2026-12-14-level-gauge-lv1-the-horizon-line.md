---
date: 2026-12-14
status: emulator
areas: [screen-info]
branch: feature/level-gauge
issues: [167]
---

## Level gauge lv1: the horizon line in place of the arc and bar (emulator only, camera test pending)
Owner (2026-12-14): a Fuji-style horizon line, on the INFO display that shows the level now, rear screen and
viewfinder alike. Code: `firmware/src/level.s` (.ext11, +1,248 B), a call at the top of `si_upd` (screeninfo.s, before
its gates: works from switch-on, with or without films), `ic_get` -> `hz_ic` -> `bz_ic`, `LV_GET` in editor.ld, two
layout records in build.py `DATA`.

### What the camera does (om-emu, stock 1.1; see 2026-12-14-level-gauge-how-the-stock-level-works.md)
- GUI variable 60, 11 bytes: [0] shown (2 landscape; 3 / 4 / 5 other orientations; 0 off), [1] / [2] past the roll
  range left / right, [3] / [4] the same for the pitch, [5] roll state (2 level, 3 not), [6] pitch state, [7] roll index
  = 9 - roll rounded to whole degrees, clamped 0..18, [8] pitch index, [9] 0, [10] 0 or 1. The updater only sends it
  when it changes, so the stock gauge is redrawn only at whole-degree steps (om-emu: 1.1 -> 1.3 -> 1.45 no redraw).
- The sub-panel is about 30 picture widgets, each with one fixed picture and shown or hidden by the variable (widget
  object: vtable 0x6135993c, id at +4, box {x, y, w, h} at +8; the element table at (136, widget), 16 B entries with the
  picture id at +12; the set path 0x6128ae14 -> 0x610db280 -> 0x610db0df -> ic_get from 0x610db121). Landscape: 1417
  dim arc, 1424 green arc (drawn through a LUT 10 -> 22, 11 -> 23, 12 -> 24), 12095 .. 12103 lit lengths left of the
  middle, 12105 .. 12113 right, 12104 / 12114 the orange end marks, 1418 bar, 12115 green bar, 12116 .. 12136 bar parts,
  12157 / 12160 / 12170; portrait 1419 .. 1423, 12145 .. 12198.
- **Each widget's box comes from layout records in flash, read when the panel is made**, 8 B {x, y, w, h}, viewfinder
  then rear (the viewfinder's GUI space is 800 x 600, its middle x 400; the rear's 900 x 600, middle 450), from
  0x61432906 (1417) on; 1424 at 0x614329b6, 12105 at 0x614329a6, 12095 at 0x614329c6. A write to the RAM copy after
  start-up changes nothing (om-emu); a patched record moves the widget (om-emu). **The camera centres a widget's
  picture in its box** (om-emu: 1417's arc in a 600 x 200 box at 150, 200 drew at 377..523, 274..326).
- Picture streams are drawn by the GUI's own bitmap path (E147 GPI_DRAW_BITMAP id 0x510d682f, run time 0x610f784f), and
  ic_get is asked again at each draw (0x610daa1f, 0x610eb160), so a picture id can answer different pictures over time.

### lv1 (level.s)
- **Angle:** hz_upd calls the camera's getter `LV_GET` 0x6007d59f (a0 = a 12-byte record; as its caller at 0x6045092a,
  `call ..,[d2,d3,a2,a3],20`) on each update while [0] = 2: +2 roll x 10, +4 valid, +10 orientation 0.
- **Picture:** hz_bld draws a type-11 stream (as mkicons.encode11): 680 wide, the line x 40..289 and 390..639 (a 100 px
  gap in the middle, the line's ends 300 px out), short light-grey marks at x 0..27 and 652..679 on the middle rows;
  2 px of colour (white 10, green 22 within 0.4 degree) with a 1 px dark edge (7); height 2 (ceil(300 |t|) + 2), 4 rows
  level, 110 at the 10 degree stop (7,868 B, the Python model `~/om3-work/level/model`). t = roll in radians (tan ~
  angle, 1 % at 10 degrees). Two 8 KiB buffers from the heap at the first use, written only through the uncached alias,
  as Film Rolls' pages (no FLUSH: om-emu takes FLUSH only from listed callers).
- **Redraw only when it moved:** a new picture when the roll has moved 0.2 degree or more; then hz_upd writes
  variable 60 so that one of the two 1-tick widgets shows ([7] 8 -> 12095 or 10 -> 12105, swapped at each new
  picture), [5] 3, [6] 2, [1..4] 0, [8] 9. The camera's compare sends it, one widget hides and the other shows, both
  repainting the line's box. Their boxes (build.py DATA, patch sites 0x614329a6 / ae / c6 / ce, 7 B each): 680 x 112 at
  viewfinder 60, 244, rear 110, 244, round the middle of the picture.
- **Hidden:** while hz_on, ic_get answers the gauge's other pictures (1417 .. 1424, 12094 .. 12198) with an empty 2 x 2
  picture. Portrait, invalid, no level display: hz_on = 0 and the camera's own gauge (portrait: its own arc, om-emu).
- **Sign (inference, camera test):** a positive roll draws the right end lower (HZ_SIGN). om-emu's input has no
  camera evidence, but its firmware writes Exif Orientation 8 at roll +52 (the camera turned anticlockwise, seen from
  behind), and that turn puts the world's horizon right-end-down on the screen.

### om-emu results (88e6502, build lv1)
- Rear, Information 2: roll 3 -> white rows 286..287 at x 200, 312..313 at x 700; roll 0 -> green rows 299..300; roll
  -15 -> stops at 10 degrees; the arc and bar gone; Image Only and the other displays no line; back to the level
  display, the line again; roll 70 (portrait) the camera's own portrait gauge, back to roll 1 the line, nothing left over.
- Viewfinder (`eye`): the same, round 512, 384 (level: rows 384..385).
- Tests `level-horizon-line`, `level-horizon-line-viewfinder` pass; `--without` the v0.42 test build: both caught.
- Static checks pass with the four reviewed layout runs added to hooks.json.
- `tools/emulator/session_ed1.mjs`: new tokens `tilt:R,P`, `vardump:ID`, `pcdump:PC:REG:LEN[:D0]`.

### Camera-only
- How steady the line is with the real sensor (0.2 degree step, about 6 updates a second in om-emu), the sign, the
  look in the viewfinder, the 2 px line over bright scenes, start-up and redraw speed (a picture at 10 degrees is about
  55,000 pixel steps), the heap buffers without FLUSH.

### lv2: no flash of the camera's gauge as the roll passes level (camera result of lv1)
- Camera (owner, lv1): "it is working, but ... when it goes through the halfway point the old level gauges briefly
  flash then disappear". That is the camera result for lv1: the line works on the camera.
- Cause (om-emu): as the roll passes level the camera sends variable 60 with byte 0 = **6** for one update (swinging
  -4 -> 4 four times: 4 sends with 6, the rest 2; `vardump:60`). hz_upd took over only on 2, so that update went to the
  camera's own arc and bar. lv2: 6 is taken as the landscape gauge too and sent as 2 (a swing: 0 sends with 6).
- Test `level-horizon-line-through-level` (new token `varbad:ID:OFF:VAL` / `expect:novarbad` in session_ed1.mjs):
  pass on lv2, caught on lv1.

### lv2 on the camera; lv3, a diagnostic build
- Camera (owner, lv2; the card's SDLOAD.TXT shows v0.42-lv2 loaded): "The old level gauges still flash, and now the
  level line doesnt show up". om-emu shows neither: lv2 draws the line on a smooth sweep through level (no byte 0 =
  6 at all then), and on the -4 -> 4 jumps.
- om-emu, lv3's log: the update with byte 0 = 6 comes with the getter's reading **not valid** (43:6/0/0/0 in the
  ring). So lv2's rewrite sent 2 and then fell to the camera's own gauge (not valid) for that update: the flash stays.
  Why the line went missing on the camera is not known.
- lv3 = lv1's behaviour (byte 0 = 2, valid, landscape; the lv2 rewrite removed) + the debug log's LEVEL line (hz_txt
  from lg_write, after CROP MODES): updates, updates by byte 0 (0 .. 7, 8 = more), pictures built, and a ring of the
  last 16 changes of (byte 0, orientation, valid, line on) with the update number. Test `level-log-line`.
  `level-horizon-line-through-level` (lv2's) fails on lv3 by design while the cause is open.

### lv3 on the camera: the camera's second shooting-screen updater; lv4
- Camera (owner, lv3): "It sometimes shows up and sometimes doesnt. it also randomly flashes when it does show up".
  Its log: `LEVEL (#167 lv3): updates 19; byte 0 seen: 0: 0, 2: 18, 6: 1; pictures 13; last changes 1:2/0/1/1
  7:6/0/0/0 8:2/0/1/1`. **Only 19 runs of .hook_si** in a test that showed the level for a long time: the camera sends
  variable 60 mostly by another path, with the camera's own bytes. Then [7] = 9 - roll picks the camera's tick widgets
  (empty pictures while hz_on), and one of the two line widgets shows only at roll -1 or +1 degree: "sometimes shows
  up"; and after a not-valid update (hz_on = 0) the camera's arc and bar draw until .hook_si's next run: the flash.
- The senders of variable 60 (calls of the GUI variable setter 0x610cd5c4 with d0 = 60, whole main block): 0x612304f4
  (the shooting-screen updater 0x6122fb93, .hook_si's), 0x611d34f4 (**a second updater, 0x611d307b**, called from the
  first at 0x612309b7 and from 0x61287cce / 0x6128814f), 0x611d2fec (zeros, its set-up). The second has the same
  shape: copies its last items (variable 60's last at 0x62cec5c8) into its buffers, fills them through 38 item
  handlers (table 0x6037aacc), then compares and sends each (from 0x611d33d8); variable 60's buffer at (48,sp).
  om-emu never runs it (count at 0x611d33d8: 0, rear and viewfinder; .hook_si 38).
- lv4: `.hook_lv2` at 0x611d33d8 (stock `mov 2664,a2; add d3,a2`, 5 B) -> hz_h2 -> hz_upd on (48,sp), then back to
  0x611d33dd (`hz_back2`). Reviewed: in the second updater only, before its compares; d0 / d1 / a0 / a1 reloaded there
  before use; it does nothing unless the level display shows (byte 0 != 0), as .hook_si's call since lv1 (from
  switch-on, camera-run in lv1..lv3). And: byte 0 = 6 or a not-valid reading keeps the line shown (the last picture,
  byte 0 sent as 2) instead of handing that update to the camera (the flash). LEVEL line: the second updater's runs.
- Camera-only: the second updater path (om-emu cannot run it).

### lv4 on the camera; lv5
- Camera (owner, lv4): "its a little slow/laggy. it also has a pretty shallow angle ... doesnt get steep enough",
  "the green line when level can have too much angle still", "it does skip around if you make sudden angle changes
  and it sometimes doesnt come back when you turn the camera off or on again". So the line now shows and the flash
  is gone. Its log: `updates 195 (second updater 26); byte 0 seen: 0: 82, 2: 99, 6: 14; pictures 74`, the ring all
  line on except one 6 at the start (line not shown yet).
- The update rate is the camera's: the line is redrawn only when one of the two updaters runs (195 times in that
  test, duration not logged). PER_SLOPE publishes event 0x4125000 at each new sample (om-emu 4.7.3: every 20 ms when
  the sample counter moved; the accelerometer at 12.5 Hz on E147); its handlers (0x60af0874 among them) are
  application state, not a redraw. What schedules the shooting screen's updaters on the camera: open (lag, skips).
- lv5: the line turns to 19 degrees (HZ_RMAX 190; lv1..4: 10), its slope the true tangent (a + a^3/3 + 2a^5/15; lv1..4
  used the angle, 10 % shallow at 30 degrees), green within 0.2 degree (HZ_GRN; lv1..4: 0.4); hz_seg finds each row's
  five runs by four divisions instead of testing 500 pixels. **The firmware's malloc gives at most 16,448 B** (pools
  192 / 2112 / 16448): a 30-degree picture (352 rows, 27.6 KB) got no buffer and the camera's own gauge showed
  (om-emu); 20 degrees is 16,236 B, so 19 (model 15.4 KB) in one buffer shared by both descriptors (the pictures are
  drawn on the GUI task, as the updates). The line's boxes 680 x 224 at viewfinder 60, 188 / rear 110, 188. The LEVEL
  line adds the longest picture time (us, USCLK). om-emu: drawn angles 2.96 / 9.97 / 18.85 at roll 3 / 10 / 19,
  -14.87 at -15, 19.03 at 40 (the stop); test `level-horizon-line-steep-and-green` (caught on lv4).
- Camera log, lv5 (one power-on): `updates 313 (second updater 0); byte 0 seen: 2: 291, 6: 22; pictures 183, the
  longest (us) 7999`; the ring's line is on at every change; one 6 came with a valid reading (174:6/0/1/1), so 6 is not
  only "not valid" (the stability state, perhaps). The second updater did not run in this power-on (lv4's: 26 of 195).
  The longest picture took 8 ms on the camera (19 degrees, the span drawing).
- Owner, lv5: "it still feels laggy but the angle and green are better".
- lv6 (diagnostic, lv5's behaviour): the LEVEL line adds the intervals between updates with the level shown (USCLK, ms:
  < 50, < 100, < 200, < 400, more, and their sum), to see the camera's redraw pace. om-emu (not real time): mostly
  200..400 ms (23 of 28). In om-emu the updater runs through three paths, none a timer of the panel (no TMR_ARM on the
  shooting screen): 0x610e14a7 <- 0x610c0004, 0x610cce58 .. 0x610cd0ae (GUI messages 0x1802 / 0x1804 through the
  object's (564) method), 0x6118917c / 0x611887c1.
- Camera log, lv6 (a 7-second look at the level in that power-on): `updates 42; pictures 21, the longest (us) 1499;
  intervals (ms) <50 5, <100 12, <200 20, <400 3, more 1, all 7090`: **the camera redraws the level screen about 6
  times a second** (169 ms on average; 17 of 41 gaps under 100 ms, 20 between 100 and 200, 4 longer). The camera's own
  gauge is drawn by the same updaters, so it reads the angle exactly as often; it moves in whole degrees, where the
  line moves in 0.2 degree steps, so the gaps show.
- Owner, lv6: "the level line doesnt always render on camera power off and on" (also lv4). Not caught in a log. A
  likely cause (analysis): the buffer from the camera's heap, whose 16,448 B pool Film Rolls and others draw on; with
  no block, hz_upd falls back to the camera's own gauge for that whole power-on. lv7: a static 16 KB buffer in .ext11
  (hz_buf, 0x60f51eb0, inside section 6's camera-proven +64 KiB), no malloc; .ext11 50,864 of 65,536.
- Camera, lv7 (owner): "it looks great!". Log (one power-on, 67 s on the level screen): `updates 297; byte 0 seen: 2:
  285, 6: 12; pictures 131, the longest (us) 4587; intervals (ms) <50 32, <100 48, <200 124, <400 81, more 11, all
  66990` (4.4 redraws a second on average); the line on from the first update.
- lv8 (owner, lv7: "the outside indicator marks ... Can they be white when out of level, then green when in level?"):
  the end marks take the line's colour (hz_c) instead of grey 46. Test `level-horizon-line-marks-follow` (caught on
  lv7).
- Camera, lv8 (owner): "looks great!" (12 updates on the level screen in that log, the line on throughout, the longest
  picture 774 us).
- lv9 (owner, lv8: "could we be able to adjust the colors? ... like how the gridline colors are set in the menu", then
  "Two menu rows"): `firmware/src/levelmenu.s`. Two rows on the camera's Grid Settings page (menu id 0x2a; Custom
  menu > 5. Grid/Other Displays), Level Color (Tilted) and Level Color (Level), eight choices each: White, Red,
  Yellow, Orange, Green, Light Blue, Blue, Magenta (defaults White / Green). The page's tables (stock 1.1): menu entry
  0x6158f224 {0x2a, items 0x6158e520, 4} (36 B item records: Display Color 1144, Displayed Grid 155, Color of Preset
  1 / 2 5336 / 5337), row entry 0x61529d9c {0x124, rows 0x61529890, 4}, OK descriptor 0x6150f80c {0x6150ca3c, 2}
  (only the two Color of Preset rows, screens 685 / 686), and **the pop-up list** 0x6150f7f8 {0x124, 0x6150acbc, 2,
  0}: 16 B entries {u32 14, u32 setting id, 0, 1} for the rows whose OK opens the camera's own pop-up of choices
  (1144, 155). A row with a choice list but not in that list does nothing on OK (om-emu, first try). The movie Grid
  page has its own, 0x6150f81c {0x125, 0x6150acdc, 2}. build.py `level_menu_rows` copies the three lists into .ext11
  with ours added; the setting ids 0x7d90 / 0x7d91 are answered by `hzc_w*` in front of peaking's `pk_w*` (build.py
  WORDS), strings 0x7d10..0x7d19 through st_stk -> hzc_str -> ls_str; the values kept in M at +0x3FF20 ('OMLV', as
  peaking's 'OMPM' at +0x3FF00).
- The shooting screen palette the line can use (om-emu, a 640 x 8 strip of entries 0..127 drawn in the line's place;
  indices from 4): 10 white, 7 black, 16 orange (253,105,0), 19 yellow-green, 22 green (0,255,0), 87 blue
  (49,52,253), 88 purple, 89 magenta (254,0,254), 90 pink (253,0,83), 107 light blue (63,173,252), 122 red, 123
  yellow; 108..116 not drawn. No true cyan.
- Test `level-colours-picked-and-kept` (Yellow / Blue through the pop-ups, the end mark's luma at roll 5 and level,
  again after a power-off, and the LEVEL line's "tilted 2, level 6"; caught on lv8); the 7 level tests pass; static
  checks pass after three patch sites added to hooks.json by hand (0x6158f228, 0x61529da0, 0x6150f7fc: pointer + count
  of the item, row and pop-up lists); `sdcard41_test` 10 pass on the lv9 SD build. Package
  `v0.42-lv9` (CADUCEUS.BIN f4e5fb53…, CODE.BIN 50041eef…). Camera test pending.
- Camera, lv9 log (2026-12-15): build v0.42-lv9, colours tilted 1 (Red), level 6 (Blue) as picked in Grid Settings on
  the camera (the rows' values reached hzc_rec); 109 updates, all with the line on, 78 pictures, the longest 2154 us.
  Owner, 2026-12-15: "Looks great" (lv9 camera-tested).
- lv10 (owner, after mock-ups of two ways: "A: line moves"; and "when you flip the camera to portrait orientation the
  old style level gauges come back"):
  - **Forward / back:** the getter's +6 (pitch x 10) moves the whole line HZ_PPX 8 px a degree (at most 90) toward
    the world's up (HZ_PSIGN +1: a positive reading moves it up; a guess); the end marks stay on the middle rows (the
    reference); the level colour only when both are within 0.2 degree; a new picture when either moved 0.2 degree or
    the mode changed. om-emu's pitch reading is a third of its `tilt:` pitch input (lv10 log; om-emu's own note: "why
    a third is not read"), so its size and sign are camera questions.
  - **Portrait:** variable 60's byte 0 is 3 (om-emu roll +89: the camera turned anticlockwise, seen from behind) or
    4 (roll -89), 7 / 8 while unstable (as 6 for 2), 5 upside down (left to the camera). The getter's roll there is
    round +-900, so the line's own tilt is the roll -+ 900. hz_upd sends byte 0 as 2 (the landscape panel), and
    hz_bld draws the line standing up: 340 x 520, the line to 220 px from the middle with a 50 px gap, marks
    232..259 px out on the middle columns, moved right (3) / left (4) by P.
  - **A picture narrower than its widget's box sits at one side of it** (om-emu: 12095 at the box's right edge,
    12105 at its left): the landscape pictures fill their box (680 wide), so it never showed. Portrait uses widgets
    12096 / 12097 (variable 60 [7] 7 / 6: the arc lit 2 / 3 ticks on 12095's side; one widget per index), their boxes
    (layout records 0x614329d6 / e6) 340 x 520, the picture's own size. The landscape box 680 x 520 (was 224), for
    the moved line. The portrait gauge's own widgets and records (0x61432386.. left side, 0x61432646.. right side) are
    never shown now.
  - Buffer 28 KB (model: at most 27,748 B landscape at 19 degrees and 90 px, 22,236 B portrait); .ext11 65,376 of
    65,536 B. The LEVEL line adds "last reading (0.1 degree): side S, forward / back F, orientation O".
  - Tests `level-line-moves-with-forward-back-tilt`, `level-line-in-portrait` (both caught on lv9); the 9 level tests
    pass; static checks pass with the layout runs in hooks.json replaced (0x614329a6:16, 0x614329c6:25,
    0x614329e0:15, 0x614329f0:6); `sdcard41_test` 10 pass. Package v0.42-lv10 (CADUCEUS.BIN 77b96665…, CODE.BIN
    4ce765a6…). Camera test pending.
- Camera, lv10 (2026-12-15): forward / back direction right (HZ_PSIGN +1 kept) and portrait right (owner: "Yes, both
  right"). Log: 381 updates, byte 0 seen 2: 115, 3: 251, 6: 3, 7: 12 (portrait is 3 on the camera too, unstable 7);
  the longest picture 9053 us; last reading in portrait: side 44, forward / back -31, orientation 3: **the camera's
  side reading in portrait is the line's own tilt (4.4 degrees), not round +-90 as om-emu gives**; hz_upd's -+900
  only applies past +-45 degrees, so both work. **Bug (owner): with Red / Blue picked the line did not show at all**
  (rear and viewfinder, landscape and portrait); White / Green showed. lv9 showed Red / Blue on the camera; om-emu
  draws them in lv10. Not explained yet: diagnostic lv10b (245ee1d) adds the shown picture's palette index and size
  to the LEVEL line.
- Camera, lv10b (2026-12-15): Red / Blue showed this time (owner: "that looks good and works"); the log was cut at the
  card log's end (9216 B), so lv11 drops the colour legend and shows 8 of the 16 last changes. lv10's missing lines
  stay unexplained (not seen again).
- lv11 (owner: "a way to choose if you want horziontol leveling, vertical leveling, or both"; picked "Both / Side /
  Fwd-back"): Grid Settings' third row, **Level Line Shows**: Both (as lv10), Side Tilt (the forward / back reading is
  taken as 0: the line turns but stays in the middle), Front/Back (the side reading is taken as 0: the line stays flat
  and moves up / down). Stored at the record's byte 14 (0 in older records = Both); setting id 0x7d92, strings
  0x7d1a..0x7d1d. The menu code and its tables moved from .ext11 (full) to .ext15 (0x60fb7654..; .ext15 117,816 of
  139,264 B), .ext11 now 64,240 B. hz_bld masks the colour choice to 0..7. Tests level-shows-side-tilt-only and
  level-shows-front-back-only (both caught on lv10b); all 11 level tests and static_check pass.
- Camera, lv11 (2026-12-15): owner "it looks good"; log: shows 2 (Front/Back), picture 680 x 72 with forward / back
  -4.3 degrees, orientation 0. The LEVEL line is still cut near the log's end (at "intervals"). lv12: the choices
  renamed (owner: "can we rename the options to horizonal and vertical?"): Both / Horizontal / Vertical (only the
  strings; values, record and tests unchanged).
- Camera, lv12 (2026-12-15): owner "looks good!" (the names Both / Horizontal / Vertical). Log: 225 updates, 127
  pictures, the longest 7247 us; shows 0 (Both); last reading side 3.2, forward / back -5.4 degrees; no errors. The
  LEVEL line's tag still says lv11 (only the strings changed in lv12).
- Owner after #178 was merged (2026-12-15): "when the camera is pointing straight down, the old level guage is there
  instead of the new one". The level display's byte 0 has three more values the line did not take (om-emu E147, the
  getter's +10 orientation with each): **11 facing down (orientation 5), 10 facing up (4), 5 upside down (2)**, and
  9 = 5 while the reading is not stable (as 6..8 for 2..4). om-emu switches to 11 between 60 and 70 degrees down.
  Facing up / down, the getter gives the lens axis's lean from straight down / up, 0.1 degree, at full scale (80
  degrees down: forward / back 99; with roll 10: side 17; 70 down: 199; up gives the same signs); straight down
  both read 0. Upside down: side +49 at roll 175, -99 at -170 (the other way round to the screen), forward / back 16
  at pitch 5 (as landscape). **lv13** (branch `fix/level-down-up`): hz_upd takes 5, 10, 11 as the landscape line
  (hz_kd 1..3; each needs its own orientation, table hz_kor), side negated upside down, forward / back negated
  facing up, 9 kept like 6..8; the mode key is the mode | hz_kd << 4. Pointing straight down or up the line is level
  and green; leaning off it, it turns (side) and moves (forward / back). Tests level-line-pointing-down and
  level-line-pointing-up-and-upside-down (both caught on the build before). Which way the line should move facing
  up / down and upside down is a guess from om-emu: camera test pending.
- **lv14** (owner: "allow me to choose default level gauges or cadiceus level gauges"): Grid Settings' first level row,
  **Level Gauge**: Caduceus (the line, default) / Camera (the camera's own gauges); record byte 15 (0 in older records),
  setting id 0x7d93, strings to 0x7d20. Camera: hz_upd hands every update to the camera (as 80f). **The four widgets the
  line uses (12105, 12095, 12096, 12097) have the line's boxes in the build, and the camera's own arc ticks would draw
  there (the middle of the screen)**, so hzc_bxs writes the four layout records (0x614329a6 / c6 / d6 / e6, 16 B each)
  for the choice: from hzc_put when the row changes, and from hz_upd's first call after power-on (hzc_ld then reads M).
  **The camera reads those records each time it makes the shooting screen's panel** (om-emu, a read watch from
  power-on on 0x614329ae, code 0x610c9297..0x610c92ba): at the first shooting screen after power-on (after hz_upd's
  first runs), leaving the menu, leaving playback, and at the eye sensor's switch; never at start-up proper. So the
  note above ("a write to the RAM copy after start-up changes nothing") holds only until the next panel. om-emu:
  Camera shows the arc with 1 / 2 / 4 ticks lit in their own places, portrait's own gauges, kept after power-off;
  Caduceus again shows the line. Tests level-gauge-camera-choice (caught on lv13) and level-gauge-back-to-caduceus.
  Camera-only: whether the camera's first panel after power-on comes after hz_upd's first run there too.
- Camera, lv14 (2026-12-15): owner "this is working well" (Level Gauge, pointing down / up / upside down on the rear
  screen), but **in the viewfinder "if you switch to vertical or look down, the regular level gauges come back"**
  (landscape works there). om-emu's viewfinder shows the line in every pose, so camera-only. The log: 195 updates (44
  through the second updater, which om-emu never runs), byte 0 seen 0: 22, 2: 90, 3: 21, 4: 9, 6: 8, 7: 11, 8 or
  more: 34; its last changes include **byte 0 = 12** (orientation 4, not valid: facing up while unstable, a code
  om-emu never sent) and 10 with orientation 4. lv3..lv14 took byte 0 codes one by one, so any other code the camera
  uses (in the viewfinder, or 12 / 13) went to the camera's gauges. **lv15**: the mode comes from the getter's
  orientation (table hz_omd: 0 landscape, 3 / 1 portrait as byte 0 3 / 4, 2 upside down, 4 / 5 facing up / down)
  whenever byte 0 is not 0 and the reading is valid; not valid keeps the line shown, as before. The LEVEL line's
  byte 0 counts go to 14 (15 = more), only the codes seen (om-emu shows a 15 once). Test
  level-line-for-any-level-display-code (calls hz_upd with byte 0 2, 12, 13, 0; caught on lv14: 12 and 13 stayed the
  camera's). Not known yet: which codes the camera's viewfinder sends; lv15's log will show them.
  lv15's first build (3f7864c1) failed 4 of the 10 SD-card tests: 270 bytes of the .ext11..15 block changed against
  the 256 the test allows for running code, 258 of them hz_buf: **om-emu sends byte 0 = 15 or more once at power-on
  with no level shown** (lv15's LEVEL line in level-log-line: "15: 1"), and taking any non-zero code drew the line on
  it (on the camera that could show the line for an update at power-on). Fixed (lv15 as built): only byte 0 2 .. 14;
  level-line-for-any-level-display-code adds code 255 (stays the camera's).
- Camera, lv15 (2026-12-15): owner "looks good" (viewfinder and rear, after "the regular level gauges come back" on
  lv14). Log: byte 0 seen 2: 210, 3: 40, 4: 16, 6: 29, 7: 16, 8: 4, 10: 6, 15: 1: **the camera also sends one code of
  15 or more**, as om-emu does at power-on, so lv15's 2 .. 14 limit matters on the camera too. 112 of 322 updates came
  through the second updater; the longest picture 9410 us. The log was taken with Level Gauge on Camera.
- Camera, lv16 (2026-12-15; PR #186's code with main's #180): owner "looks good". Log: byte 0 seen 2: 258, 3: 19, 6:
  16, 7: 3, 10: 5, 12: 2 (facing up while unstable, now the line's), 15: 1, 0: 1; 14 of 305 updates through the second
  updater; the longest picture 8222 us; Level Gauge Caduceus.
- **lv17** (owner: "I want the default to still be the om one, users can opt into ours"): Level Gauge's values swapped,
  0 Camera (the default, and older records with byte 15 = 0), 1 Caduceus; the menu lists Camera first. **The build no
  longer patches the four level widgets' layout records** (build.py LV_BOXES, out of DATA; hooks.json loses the runs
  0x614329a6:16, 0x614329c6:25, 0x614329e0:15, 0x614329f0:6, reviewed: back to stock): hzc_bxs writes the line's at run
  time only when Caduceus is chosen. Every level test now turns the line on first through the menu (emu_test LEVEL_ON);
  level-gauge-camera-by-default (caught on lv16's build) and level-gauge-caduceus-and-back-to-camera replace lv14's two.
  The owner's own record (Caduceus picked as 0 on lv14..lv16) now reads as Camera.
- Camera, lv17 (2026-12-15): owner "Looks good, but lets rename camera to something else. that doesnt really fit." Log:
  gauge 1 (Caduceus), byte 0 seen 2: 113, 6: 2, 15: 1; the longest picture 3578 us. **lv18**: the camera's own choice
  is named **Standard** (the owner's pick; the OM-3's menus use it for the camera's usual setting); values unchanged.

### lv19: the box race (2026-12-15, on main after #186)
- Owner (main / v0.42 builds, Level Gauge on Caduceus): "sporatic reboots and sometimes the level line doesnt show
  up ... it seems random". The card's SDLOAD.TXT: one start after a **restart** (the loader's breadcrumbs kept: "the
  start before: step 12, ... heartbeats 19, the last at 6943 ms"), the camera up about 7 s. Analysis, not proven.
- Since lv17 the build leaves the four level widgets' layout records stock and hzc_bxs writes the line's at the first
  level update after power-on. The camera copies a record into its widget (object: vtable 0x6135993c, the box
  {x, y, w, h} of the screen it is on at +8; copied at 0x610c9297..0x610c92bd, four separate halfword reads) when it
  makes the panel. **A panel made before the write** keeps the camera's 17 x 52 boxes: om-emu shows only a stub of
  the line until the menu, playback or the eye sensor makes the panel again. **A panel made during the write** can
  take a half-written box, the camera's place with the line's size, reaching past the bottom of the screen: om-emu
  draws the line partly off it; on the camera such a draw could run past the screen's memory (a guess for the
  restarts). om-emu cannot show the timing: its level updates come first ('start'), the level boxes are read at the
  first 'wait'. Standard writes the stock values over the same stock values (no risk); up to lv16 the line's boxes
  were in the build.
- **lv19:** (1) hzc_bxs writes the 64 B under the firmware lock (LOCK / UNLOCK, as lg_write). (2) hzc_rep (from hz_ic,
  while hz_on, for 12105 / 12095 / 12096 / 12097): when the widget sets its picture (ic_get called from 0x610db121,
  MDR 0x610db128; a3 = the widget + 132, om-emu) and its box is the camera's own or half-written, it gets the line's
  box for its screen (by x, y: either set's), x, y first; counted; a box that is neither: the empty picture
  (refused). (3) A restart note, HZ_BC 0xa103ef40 (uncached scratch after the loader's breadcrumbs, before
  0x6103f000; dg_rix ends ~0x6103e344): 'LVB1', the stage (1 a level update, 2 writing the boxes, 3 written, 0 none),
  the counter at the last update, updates, boxes put right; kept in hz_bprev at the first update of a power-on. The
  LEVEL line: "boxes put right N, refused N; the start before: no restart seen / RESTARTED, level stage S, ...".
- Tests: level-line-panel-made-before-the-boxes and level-line-panel-made-half-way-through-the-boxes (records poked,
  the panel made again by the menu): caught on lv18's build (the line's pixel dark, Y 11); level-restart-note-in-the-
  log (hz_bprev poked). All 22 level and nearby tests pass; static_check passes.
- Camera, lv19 (2026-12-15): owner "looks good to me" (many power-ons). Log: boxes put right 0 (the race did not
  happen), byte 0 seen once **1** (new; left to the camera); "the start before: RESTARTED, level stage 0, ... updates
  2147483738, boxes put right 67141632": 'LVB1' kept, the counts damaged (bit 31, stray bits): memory kept over a
  quick off / on with bits lost, not a restart. So the note now keeps each word's complement 28 B on (52 B, to
  0x6103ef74) and the LEVEL line says RESTARTED only when every one is right, else "memory kept over a quick off / on
  (damaged), not a restart" (test level-restart-note-in-the-log, both). SDLOAD.TXT in that test: one line, "start 1"
  written over the first line at each start (only the newest start kept; the loader's, not the level's).
