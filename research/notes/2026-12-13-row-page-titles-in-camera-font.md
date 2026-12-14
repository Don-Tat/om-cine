---
date: 2026-12-13
status: camera-tested
areas: [menus]
branch: feature/row-pages-band
issues: [159]
---

## Row page titles drawn by the camera in its own font (#159, camera-titles-1: camera-tested; -2 emulator only)
- **Why not a text object:** the wheel screen's objects are built by its class's constructor 0x61176e92 (vtable
  0x61452398) in a fixed loop, k = 1..11 (`cmp 12`), each from the pointer list at 0x60377954 + 4k into the screen's
  array at screen + 792 + 4k (12 slots). No slot is free, and every one of the 11 picture objects (labels at y 112 /
  458, the frame, the guide) draws on the colour wheel and Split toning pages too, so none can be turned into a text
  object.
- **The camera's text routines (E147 run-time addresses = om-emu's E143 address ported, - 0x50000000 + 0x60021020):**
  DrawText 0x610e7818 (a0 gc, d0 a 24-byte style {u32 colour, u32, u32, u8 h-align, u8 v-align, 4 x u16 margins, u8
  edge, 0}, d1 UTF-16 string, a1 box {x1, y1, x2, y2}), entered `call ..,[d2,d3,a2,a3],16`; DrawTextById 0x610eaf25
  (d0 a string id: the string getter 0x610f56a6, then DrawText); the GUI's bitmap draw 0x610f784f. The slider titles:
  gc 0x62bb6cd8 (the same gc draws the wheel screen's pictures), colour 13, 15, 15, centred both ways, edge 7, box 409 x
  61 at (245, 446). No font set call on the way (the gc keeps the menu font).
- **The picture object's draw** (0x610da9xx..0x610dac..): (28,sp) the gc, its origin the object's corner; the
  picture lookup 0x610f5611 at 0x610daa18; the draw 0x610eb153 at 0x610daba8 (d0 the picture id, d1 / a1 x / y, (4,sp)
  / (8,sp) w / h); (64..70,sp) the drawn rectangle in the object's coordinates (x1, y1, x2, y2); every draw path joins at
  0x610dabe4 (mov (36,sp),a0; mov a3,a1; call 0x610e59ef,[],4; then 0x610dabee). Nothing jumps into 0x610dabe5..e8;
  neither 0x610e59ef nor the code after reads d0 / d1. The site is in section 6 (flag 1, loaded after section 4).
- **rowtitle.s (.hook_rt at 0x610dabe4 -> rt_draw, .ext16):** on our row page (pg_key set, GDESC + 16 = hb_cur, the
  rectangle 679 x 119) DrawText with the slider titles' style and the page's title (card/mkrowpage.py PAGES, emitted as
  pg_tptr / pg_tt*) in TITLE_BOX (88, -12, 497, 49) of the page object: the camera's title box 6 rows lower, so the
  letters stay inside the object and go with its redraws. 1 KB below sp zeroed first (DrawText's iterator skip count,
  om-emu H-STACK). The page picture drops its own title (CAMERA_TITLE); the note stays (worst stream 13,396 B).
- om-emu: titles in the camera's font on all four pages, centred as "Contrast"; kept through dial turns; none left on
  the Color wheel / Split toning pages after a row page; the viewfinder the same. Test
  `row-page-title-drawn-by-the-camera` (caught on the band build 9bad1e5). Not known (camera): the look, any flicker,
  the stack question behind H-STACK.
- **Camera (owner, 2026-12-13, camera-titles-1, package fc063288):** "the titles work". Full suite 368 pass, 0 FAIL.
- **camera-titles-2 (81a9f3b; emulator only):** owner: "update all the custom titles" (Curves, Color Mix, the H/S/L
  and Split Tone hints) and the sliders "screen edge to screen edge like all the other color profile adjustments".
  - The gc (0x62bb6cd8) at the hook, as shorts: +12 / +14 the origin (the object's x / y negated), +24..+30 the clip
    (x1, y1, x2, y2 inclusive, screen). Every page redraw begins with a rect (0, 0, 900, 600, colour 255) over the
    whole layer (draw log), so drawing outside the object does not linger. The camera's picture draw by descriptor:
    0x610eaf3d (a0 gc, d0 / d1 x / y in object coordinates, a1 -> -> descriptor {14, w, h, 8, 0, 0, len, stream},
    (4,sp) / (8,sp) w / h, (12,sp) 0), `call ..,[d2,d3,a2,a3],40`; by id 0x610eb153 (d0 id, the lookup 0x610f5611).
  - The picture id at the hook: (12, (32,sp)->table + 16 (20,sp)->state) (0x610dab74). Our curve guides: 16247 / 16248
    with cv_on 1..3; their object 180 x 120.
  - The wheel screen's guide object 790 x 120 at x 55 rear / 5 viewfinder (0x61451e50; mkhbar PW 790, BARX 102 clear
    before every bar row in hbar.s / stwheel.s so the bars stay at rear x 157). Worst streams HB 14252, ST 14484, PG
    14812 (HB_BUF 16384; a 900-wide page with the bars padded would not fit: hence 790 and the band's sides drawn).
  - rt_band: tile 160 x 16 of GROUND, over (0..x-1, 510..599), (x+790..899 / 799, 510..599), (x..x+789, 584..599).
  - Tests `row-pages-band-edge-to-edge`, `bar-hints-drawn-by-the-camera` (both caught on 20c6325).
- **Camera (owner, camera-titles-2 photo):** band and rows edge to edge good; "the top of the titles get slightly cut
  off" (the camera clips DrawText at the gc clip, the object's top y 464; om-emu does not clip text there), and the
  note should "match camera theme more". **camera-titles-3 (b2ed292, emulator only):** rt_text lifts the clip's top 24
  rows for the draw and puts it back, so the titles use the camera's own title box (y 446..507, rows -18..43 of the
  page; Curves -12..49 of its object at 458); the note drawn the same way, right-aligned at the page's x 785 (pictures
  leave it clear, mkrowpage CAMERA_NOTE); Glow / Clarity's note "* not live" (the long one ran into the title at the
  camera's size). Test `row-page-title-and-note-at-the-camera-place` (caught on 81a9f3b).
- **Camera (owner, camera-titles-3, 5 photos):** titles whole, but bolder and bigger than the camera's own "Channel
  Swap"; Glow's title cut on the left; the rows' text, the Corrections choices' places, the rows' spacing in the band,
  the sliders (not as Contrast's) and Channel Swap's left-cell word not like the camera's.
  - **Cause of the font (analysis, om-emu probe):** the camera's text object draw (0x610e1d3c..0x610e1dc9) sets the
    object's font (movhu (128,obj); 1 for the slider titles, probe: GcSetFontById called with d0 = 1 from 0x610e1d47)
    with GcSetFontById 0x610f459d (a0 gc, d0 id -> a0 the font before; `call ..,[a2],8`), then 0x610f4647 (a0 gc,
    d0 2, `call ..,[],0`), DrawText, then 0x610f50d1 (a0 the font before, `call ..,[],4`) puts it back (the same at
    0x610dac3b with (144,obj)). rt_text set none: om-emu's gc had font 1 current, the camera's another.
  - **camera-titles-4 (e20d510, emulator only):** rt_text makes the same three calls around DrawText (editor.ld
    RT_FONT / RT_FMODE / RT_FREST). The row text (names, values by pg_key, words, legend) drawn the same way from
    mkrowpage `text_items` (16 B an item: string or 0 = the value, box, align, dial, base, steps; rt_items); the
    pictures keep only the dial signs, sliders and selected boxes (a word's box the whole cell, 2 px in from each side,
    rows 1..43, as Channel Swap's). The guide object 91 rows at y 509 (layout 0x61451e50: 5 / 55, 509, 790, 91);
    mkhbar PAD 5 (the INFO key's other 45 rows drawn by the hook over the object, rt_keyd), BOT 22; row pages TH 1,
    BH 45. Sliders as the camera's Contrast (om-emu: a 4-row black line, no step dots, a lime knob 36 px across in a
    2 px black edge, a white - / + 40 px wide): radius 11 / 14 (two sliders / one), - and + 24 / 30 wide. Glow's
    note back to "* not shown live", its title 80 px left of the middle (pg_tdx). Channel Swap's left cell drawn as
    the camera's "(icon) ±0" cells (a 34 px icon, its word to the right at the camera's 23 px digit height): the
    camera draws that column's cells without the picture-object end (0x610dabe4 never sees them; the "±0" are not
    DrawText either, probe: 8 DrawText calls on that screen, all titles).
  - In om-emu a picture drawn by the hook after rt_text on a row page came out missing (the band); rt_band now runs
    first. Not understood; the hints' key top (drawn after the hint's text) shows.
  - Tests `glow-note-says-not-shown-live`, `row-pages-rows-fill-the-band`, `channel-swap-cell-as-the-camera-cells`
    (each caught on camera-titles-3's build b11). The font itself is camera-only (om-emu always had font 1 current).
- **Camera (owner, camera-titles-4):** curve / Color Mix titles should sit at the left like H/S/L ("if it has something
  to the left ... the title should be ..."; asked: left side); H/S/L "seems larger" (owner unsure; om-emu: the same
  font and height as the titles); "Vignette gets cut off at the bottom"; Glow / Clarity "looks bad", not like Contrast;
  "not shown live" too big.
  - **The camera has one font** (analysis, om-emu memory): GcSetFontById's lookup 0x610f55f8 = table[language]
    (0x603794ec, filled at boot) + 74 x id; on the OM-3 (English) only id 1 is filled, "OlympusLanguage_enutft", +66 size
    62, +67 / +68 scales 1 (other ids draw nothing in om-emu; setting +66 smaller changed nothing there). The camera's
    small labels ("Sat ±0" on the wheel page, the left column's "±0") are pictures, not DrawText (probes: on those
    screens DrawText runs only for the titles and ours). So small text is ours as pictures (mkrowpage note_pic, big()).
  - **camera-titles-5 (0c82845, emulator only):** rt_cbox left-aligned at screen x 163 (object x -197); rt_text and
    rt_pic lift the clip's x1 to 0 as well as its top (rt_lift; om-emu dropped the left-aligned text with the clip at
    the object's x); rt_text puts the gc's +52 (draw mode, set to 2 as the camera's text object does) back. In om-emu a
    picture drawn by the hook after rt_items still came out missing (not after a single rt_text), so the note picture is
    drawn before the row text; cause not found. Row text ROW_DY (-3, -12) ("Vignette"'s g and its outline end at y 594).
    Glow / Clarity: bars 'bigt' / 'bigb', the halves of one 90-row Contrast-sized slider (- x 56..93, the line 138..761
    y 553..556, knob 36 across at y 555.5, dot y 525..530, + 806..843; cells 62 px from page x 53), its value on the title
    line at x 642..722 (Contrast's "±0" 666..698; the font has no "±": "0"), small words (cap 17) under it. Name parts
    40 px (the dial sign), value part 12 (clear): the names and values are camera text over the lead. Notes: pg_nq
    (descriptor, x, y, w, h per page), a picture 30 rows high (cap 21) at page y -45, right-aligned at x 786.
  - Tests `row-page-notes-small`, `curve-page-titles-at-the-left`, `glow-page-as-contrast`,
    `corrections-vignette-clear-of-the-bottom` (each caught on camera-titles-4's build b12).
- **Camera (owner, camera-titles-5, 3 photos):** the curve titles at the left good; the Tone / colour INFO key and WB
  Compensation's title should go left too; the rows "way to close" on Halation / Film Grain and overlapping on
  Corrections at ROW_DY (-3, -12) (36 rows apart; the camera's letters reach as far as om-emu's there).
  - **camera-titles-6 (4ae8f76, emulator only):** ROW_DY (-6, -10): 41 rows apart, Vignette's g with its outline to
    y 597. The H&S screen's guide object 967 (0x6146693c) and its frame 966 (0x6146692c) at x 163 rear / 113
    viewfinder (cv_gok matches the new x; the live object's y / h are still cv_gpd / cv_gbk's); rt_cbox (0, -12, 400,
    49) of the object. WB Compensation's title: its text object 833 (rect 170, 446, 560, 62 rear) is laid out from rect
    0x61398932 ({120, 446, 560, 62, 170, 446, 560, 62}); om-emu: of the 13 rects with those values only this one moved
    the title when poked; now {63, 446, 400, 62, 113, 446, 400, 62} (the centred title from x ~163). Its string is ours
    (0x60f49e6c, .ext11). Tests `corrections-rows-apart`, `curve-page-keys-at-the-left`,
    `wb-compensation-title-at-the-left` (each caught on camera-titles-5's build b13).
- **Camera (owner, camera-titles-6):** the rect 0x61398932 is also Channel Swap's and the film list's title box (both
  went left with WB Compensation's; om-emu's poke test had only looked at the WB page); rows "too high" at ROW_DY
  (-6, -10); the curve titles should be centred over the key. **camera-titles-7 (23497d5, emulator only):** that rect
  is the camera's again; rt_cbox (-110, -12, 289, 49) centred over the object at x 163; ROW_DY (0, 0) (text centred on
  its bar, as camera-titles-4); Corrections' bars swapped (Vignette, rear dial, on top) so no lower bar has a
  descender. Tests `row-pages-text-centred-on-the-bars`, `choice-page-title-box-kept`, `curve-page-titles-over-the-key`
  (each caught on camera-titles-6's build b14).
- **Camera (owner, camera-titles-7):** "it is almost perfect!"; the C of the Curves / Color Mix titles slightly cut
  off at the left (the camera clips the title's left edge where om-emu does not). **camera-titles-8 (9ef6565,
  emulator only):** rt_cbox (-116, -12, 283, 49): 6 px left.
- **Camera (owner, camera-titles-8):** the C "still gets cut off slightly" 6 px further left: not the place. On the
  camera the title was whole left-aligned in a box from the object's x (camera-titles-6) and cut once centred in a box
  reaching 110 px left of the object (camera-titles-7 / -8); om-emu cuts neither (guess: the camera clips the text to
  the object or the box's start differently for centred text). **camera-titles-9 (89a90d2, emulator only):**
  left-aligned again (rt_sty), boxes from inside the object: rt_cbox (33, ...) for "Curves", rt_cboxm (7, ...) for
  "Color Mix" (om-emu ink at x 198 / 172, camera-titles-7's places).
- **Camera (owner, camera-titles-9): "Looks great!!"** Camera-tested: the left-aligned curve / mix titles are whole.
  The row pages, titles, notes, keys and Channel Swap cell of camera-titles-7 stand as the owner accepted them.
- **camera-titles-10 (1422b52, emulator only):** from `docs/DESIGN.md` (PR #162) C10 / C11, owner "Yes, do both": the
  knob's lime 0xffd4ff00 (om-emu 212, 255, 0, the camera's Contrast knob; was 0xffd4ec00, 211, 235, 0), BIG_KR 18
  (Glow / Clarity's knob 36 px of lime, as Contrast's). Test `slider-knob-as-the-cameras` (caught on camera-titles-9).
