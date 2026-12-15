# Design language for the camera pages

Rules for every page our firmware draws on the OM-3's screens (Picture Mode rows and pages, hints, left-column
cells, menu rows), so that ours look like the camera's own. They apply to our pages and to pages from contributors.
Owner, 2026-12-13: "design language rules for the firmware going forward"; then: "analyze the stock firmware and its
screens, menus, etc. Then base the design rules on that." A first version was audited the same day against 171
screenshots of the stock firmware and corrected; this is the corrected version.

![Two stock pages, drawn from the measurements](design/row-page-layout.svg)

*Schematics of two stock pages (Contrast, a slider page; Gradation, a choice page), our own drawing from the numbers
below, not screenshots.*

- **A. How the camera draws its own pages** (stock firmware 1.1, no patches, in om-emu).
- **B. Rules for our pages**, each taken from part A.
- **C. Where our pages differ from the camera's** (the owner's calls).
- **D. Matching the camera on the camera** (what om-emu draws differently).
- **E. Not covered yet.**

**Status words:** **stock** = measured on the stock firmware in om-emu (positions and colours are the firmware's own
drawing, shown by an emulator: part D lists where om-emu is known to differ from the camera). **camera-tested** =
seen on the owner's OM-3. **emulator only**, **analysis**, **unknown**.

Coordinates are GUI pixels on the rear screen, 900 x 600, x to the right, y down, both ends of a range included.
Colours are red, green, blue as om-emu shows them over a black live view.

**Two words used throughout:** the **cursor** is where the next key press acts. The **current choice** is the value
the setting has now.

---

## A. How the camera draws its own pages

### A0. Palette

| Use | Colour | Where measured |
|---|---|---|
| Live view (om-emu's black) | 11, 11, 11 | every page |
| Band, hint box fill, panel title bar | 29, 29, 29 (see-through on the camera) | Contrast, Gradation, the curve hint |
| Text, pictures' white | 255, 255, 255 (pictures 254) | titles, signs |
| Outline round live-view text and pictures | 0, 0, 0, 2 px | titles |
| Knob, cursor frame, bright page-bar segment on the camera tab | 212, 255, 0 | Contrast, left column |
| Current choice (no cursor) | 110, 133, 1 | Gradation |
| Cell inside the cursor frame | 88, 107, 0 | Gradation after ◀▶ |
| Inactive label, menu page title | 178, 178, 178 | "Mid ±0", "1.Card/Folder/File" |
| Disabled text, a slider's − or + at its end | 115, 115, 115 | Contrast at +2; menu rows |
| Hint box frame | 114, 114, 114, 2 px | "Mid [INFO]" |
| Graph frame, drop-down frame | 102, 102, 102 | curve; menu drop-down |
| Panel grid lines / cells | 71, 71, 71 / 27, 27, 27 | super control panel |
| Menu row / footer bar | 52, 52, 52 / 33, 33, 33 | MENU |
| Menu cursor bar by tab: camera 1, gear, playback, wrench | 110, 133, 3 / 136, 111, 21 / 31, 68, 148 / 152, 63, 91 | MENU |
| A confirmation page's title | 253, 105, 0 | Card Formatting |

Status: stock. Camera 2, AF and video tabs: unknown (not captured).

### A1. Two families of screens

| Family | Looks | Status |
|---|---|---|
| **Live-view pages**: Picture Mode and its rows, the WB strip, anything opened from the control panel | Over the live picture. Text white with a 2 px black outline. Band and column see-through. | stock (33 text draws, all outlined); see-through camera-tested (owner's photo of the Halation page, 2026-12-13) |
| **Menus** (MENU) and the **super control panel** | Solid or panelled background. Text without an outline. | stock (111 text draws, none outlined) |

### A2. Text

| Fact | Numbers | Status |
|---|---|---|
| One routine (DrawText 0x610e7818), one font, one size, for every word on every screen. | 144 different text draws logged: every box 62 rows high. | stock |
| Capitals are 34 rows of white (39 with the outline). Descenders go 10 rows lower. | "Contrast": white y 460..493, outline y 458..496; "Sharpness" down to y 503. | stock |
| Colour 13 = white, edge 7 = black outline. Menu: 13 no edge; 19 = page titles (grey 178); 22 = disabled (grey 115); 25 = disabled under the cursor bar (41, 41, 41); 16 = a confirmation title (orange). | | stock |
| Everything smaller is a **picture**: strip words 32 rows (two-line words 52), cell values and labels 24 rows. | | stock |
| No stock text contains "±": "±0" is always a picture. (That the font lacks the sign: emulator only, #159 note.) | | stock / emulator only |
| Only font 1 exists on the English OM-3. | | emulator only (#159 note), not re-checked |

### A3. The title line (live-view pages)

| Fact | Numbers | Status |
|---|---|---|
| One line, y 446..507, centred on the screen's middle (x 449.5). | Slider pages: box x 245..654. Choice pages: x 170..729. Ink centres x 448.5..449.5 on 12 titles. | stock |
| **Slider page:** the setting's name, then its value as a picture, left edge fixed. | Value ink from x 666, y 462..491 (glyph cells from x 663: sign 16 wide, digit 22 wide, 38 rows from y 458). "±0", "+1", "−2". | stock |
| **Choice page:** on arriving at the row, the setting's name ("Gradation"). **After a change, the name plus the choice's full name** ("Gradation High Key", "Film Grain Effect Low"), or the choice's name alone ("B:Blue", "Sunny 5300K", "Portrait"). | | stock |
| A **dial sign** at the right end. | x 844..885, y 469..486; on slider and choice pages alike. | stock |
| **One sign, the rear dial's**, though both dials step a slider page's value. | Contrast: the rear dial's sign only. | stock |
| **Zero is "±0"**, never "0": a picture (A2). | Contrast: "±" x 666..675 (a 10 px plus over a 10 px bar), "0" x 681..698, y 462..491. | stock |
| **Picture pages have no title** (colour wheel, Highlight & Shadow curve, Color Filter, Color Creator). | | stock |

### A4. The band

| Fact | Numbers | Status |
|---|---|---|
| Slider and choice pages: a grey band across the whole screen. | x 0..899, y 510..599: one 900 x 90 picture. | stock; see-through on the camera (our pages' photo; the camera's own page: unknown, no photo on file) |
| Picture pages: no band. | | stock |

### A5. Slider pages (Contrast, Sharpness, Saturation, Shading Effect)

| Fact | Numbers | Status |
|---|---|---|
| One slider per page. | | stock |
| Line: black, 4 rows, no step marks. | x 138..761 (624 px), y 553..556. | stock |
| Knob: lime disc, 2 px black edge. | 36 px of lime (40 with the edge), centre y 555.5. | stock |
| Knob positions (5 steps, −2..+2): | centres x 139.5, 294.5, 449.5, 604.5, 759.5: 155 px a step, the end steps on the line's ends. Other step counts: unknown. | stock |
| **The end steps sit on the line's two ends**: no line past the first or the last knob, no space kept at either end. | The line 138..761 runs from the first knob's centre to the last's. | stock |
| A white dot over the **centre (0)**; it does not move with the value. | White 6 x 6 at x 447..452, y 525..530, 2 px black edge. | stock |
| "−" left, "+" right; **grey at the end of the range.** | − x 56..93, y 553..556. + x 806..843, y 536..573. Grey 115. | stock |
| Shading Effect: small pictures at the ends, a small − / + above each. | Pictures x 52..97 and 802..847, y 552..587. | stock |
| Lower values on the left. ◀▶ and **both dials** step the value: a page of one slider answers either dial. | om-emu: main dial +1 = +1, sub dial +1 = −1, ▶ = +1, ◀ = −1. Which dial is which on the body: unknown. | stock |

### A6. Choice pages (Gradation, Film Grain Effect, Monochrome Color, profile strips, Add Effects, WB)

| Fact | Numbers | Status |
|---|---|---|
| One row of choices per page. | | stock |
| Cells 112 px apart, the row centred on x 449.5. | 4 choices from x 224; 5 from x 168; 7 from x 56. | stock |
| More than fit: "<" and ">" at the band's ends. | "<" x 16..37, ">" x 862..883, y 535..574. Rear: 7 cells; viewfinder: 6. | stock |
| **Current choice: its cell olive, the band's full height.** | 116 x 90 (2 px over each neighbour). | stock |
| **Cursor: a 2 px lime frame, dark olive inside.** | Frame 116 x 90, inside 112 x 86. | stock |
| A choice is a word, a two-line word ("COLOR / 1"), a picture, or a picture with a word under it. | Words y 539..570. | stock |

### A7. The cursor (strip and column)

The lime frame is on **one side at a time**. After ▲▼ it is on the left column's cell, and the strip's current
choice is plain olive. After ◀▶ or a dial turn it is on the strip's cell, and the column's cell is plain olive.
When a page opens from the control panel it starts on the strip. Status: stock (15 states measured).

### A8. Picture pages

| Page | Layout | Status |
|---|---|---|
| Highlight & Shadow curve | Graph at the right: frame x 542..845, y 148..451 (2 px, grey 102), 300 x 300 inside. Labels above it, y 113..136: "Sh ±0", "Mid ±0", "Hi ±0", each active one with its dial sign above (y 92..104). **Active labels white, inactive grey 178.** | stock |
| Colour wheel (COLOR) | Labels at the right: "⌒ Color" (y 115..138), "⌣ Vivid ±0" (y 461..484). The wheel itself: unknown (om-emu does not draw it). | stock / unknown |
| Color Filter (MONO) | "⌒ Color Filter" top right, its value under it as camera text ("None", "Yellow-Green", box x 544..843, y 80..141); "⌣ Level +2" lower right. | stock |
| Color Creator | Both labels at the top (y 113..136); no hint. | stock |

### A9. Hints

| Fact | Numbers | Status |
|---|---|---|
| A hint is a word and a key picture in a thin grey box. | Box 180 x 50, 2 px frame grey 114, filled 29. Key 60 x 36; word 30 rows. | stock |
| **The INFO hint** is centred at the bottom. **Its word names what INFO switches to**, not what is showing: "Mid [INFO]" while Sh / Hi are active, "Hi/Sh [INFO]" while Mid is; "Color All [INFO]", then "Color Select [INFO]". | x 360..539, y 528..577. | stock |
| **"Reset [OK Hold]"** appears once the page's value has been changed. | Same size, same y. x 703..882 on the curve page; x 604..783 on the wheel and Color Filter pages. | stock |

### A10. The left column

| Fact | Numbers | Status |
|---|---|---|
| A see-through column, x 0..109, y 0..509, **fading out at the top and the bottom**. | 11 at y 0, 29 at y 200..290, 11 at y 509 (one 110 x 510 picture). | stock; see-through camera-tested (photos) |
| Five cells of 110 x 74 from y 78 (78, 152, 226, 300, 374). "∨" under the fifth, "∧" above the first on later pages. | "∨" x 35..74, y 469..490; "∧" x 35..74, y 35..56. | stock; the arrows and cells camera-tested (photos) |
| Three kinds of cell: **value** (icon about 34 px + a 24-row value: "◐ ±0"), **choice** (short name over value: "COLOR / 1"), **page** (a small picture of the page). | | stock |
| A changed row shows a **'*'** at its cell's top right; so does the profile's cell. | 16 x 18, x 89..104, from 5 rows into the cell. | stock |
| Cursor and current choice as in A7. | Frame 110 x 74, inside 106 x 70. | stock |

### A11. Viewfinder

| Fact | Numbers | Status |
|---|---|---|
| GUI 800 x 600, shown at 1024 x 768 (1.28 x) at Style 3. | Band from y 510, column 110 wide, as the rear. | stock |
| Centred things centre on x 399.5: title boxes x 195..604 and 120..679. | | stock |
| The slider is laid out again, not shifted: | − x 16..53, line x 88..711, + x 747..784, knob centre x 400. | stock |
| Strips show 6 cells and ">" where the rear shows 7. | | stock |
| Layout rects come in pairs (viewfinder, then rear). | | analysis (`firmware/build.py`) |

### A12. Menus (MENU)

| Fact | Numbers | Status |
|---|---|---|
| Tab icons along the top; the active one in its tab's colour. | y 4..50. | stock |
| Page title under them, left, grey 178. Under it a **page bar**: one segment per page of the tab, the current one bright. | Title box from (10, 60); bar y 122..128. | stock |
| Seven rows a page: bars of 62 rows, 2 px apart, from y 141. Name left, value right-aligned. | Bar 52, 52, 52. Name from x 35; value to x 874. | stock |
| Cursor: the whole bar in the tab's colour. Disabled rows grey 115. | | stock |
| **A value opens a drop-down** at the right of its row: a 4 px grey frame, rows of 62, the cursor's row in the tab's colour, the other rows dimmed. | | stock |
| **A settings sub-page**: title centred in grey, a rule in the tab's bright colour (y 62..65), rows from y 77, tick boxes left, ">" right, a footer bar with "↺ MENU" left and "☑ OK" right. | Footer y 538..599. | stock |
| **A confirmation page**: title centred in orange, the choices centred. | | stock (one page) |

### A13. Super control panel

A name at the top left (the cursor's cell: "Color Profile 1", "WB"), then a grid of 4 columns (x 2..223, 226..448,
451..673, 676..897) with 2 px lines; row tops y 107, 217, 317, 387, 456, 526. Cursor: lime frame, dark olive inside.
Status: stock (two states).

### A14. Keys

▲▼ move between rows. ◀▶ and both dials change the value (on a slider page, either dial steps its one slider).
INFO switches a page's mode. OK held resets. Status:
stock (om-emu) for all but OK held, which is read from the hint.

### A15. Wording

Names in Title Case, one to three words. Cells and strips use short forms ("Norm", "Med", "N", "S"); the title gives
the full name once chosen ("Gradation Normal", "S:Sepia"). Status: stock.

---

## B. Rules for our pages

1. **Words at title size are camera text** (DrawText, font 1; colour 13 with edge 7 over live view, no edge in
   menus). **Smaller words are pictures** in the camera's heights: 32 rows in a strip, 24 for a value or label; white
   with a 2 px black edge. (A2)
2. **Title:** on the title line, centred on the screen's middle, in the camera's box. A slider page adds its value
   from x 666 as the camera's own value pictures (B16), **zero as "±0"**, never a bare "0". A choice page shows the setting's name, and the
   choice's full name after a change. The dial sign goes at x 844..885: **one sign, the rear dial's**, on a slider
   page too, though both dials step it. A picture page has no title. (A3)
   **One title line for every page:** any title-size text over the band (a title, an INFO hint's word, the key beside
   it) sits in the camera's title box (y 446..507), so its baseline is y 493, 16 rows clear above the band (y 510).
   Never place such text by hand: use the row pages' box (card/mkrowpage.py TITLE_BOX; the hints take HINT_ROWS from
   it). Descenders may go below the baseline, as in the camera's own titles.
3. **Band:** slider and choice pages get the full-width band, y 510..599. What sits in it is centred on its middle,
   y 554.5. (A4)
4. **Slider:** line x 138..761, y 553..556, black; knob 36 px of lime 212, 255, 0 with a 2 px black edge, on
   139.5 + 620 k / (n − 1) for step k of n; the white dot over the centre; − and + at x 56..93 and 806..843, grey
   at the end of the range. One slider per page. **The end steps on the line's ends**: the line runs from the first
   knob's centre to the last's, with no line past either end knob. This holds on every slider of ours, the small
   two-row ones (C2, C13) too. A slider row's padding is even: its `+` ends about as far from the right edge as its dial
   sign starts from the left (62 px). (A5)
5. **Choices:** 112 px cells centred on the screen's middle; the current choice olive 110, 133, 1 the band's full
   height; "<" / ">" when there are more than 7 (6 in the viewfinder). One row of choices per page. (A6)
6. **Cursor:** the 2 px lime frame with dark olive inside, on the strip or on the column cell, never both. (A7)
7. **Picture pages:** the picture at the right; labels with their dial signs; active labels white, inactive grey
   178. (A8)
8. **Hints:** 180 x 50 boxes at y 528..577. The INFO hint centred, its word naming what INFO switches to. A
   "Reset [OK Hold]" hint once the page's value has been changed. One style everywhere. (A9; one style: owner,
   2026-11-23)
9. **Left column:** one of the three cell kinds; the '*' at the cell's top right only for that row's own change
   (owner's rule, camera-tested 2026-11-14). (A10)
10. **Disabled** things are grey 115, not hidden. (A5, A12)
11. **Keys:** ▲▼ rows; ◀▶ and the dials change the value; INFO switches; OK held resets. **One slider on a page:
    both dials step it**, the same way as on Contrast (sub dial +1 = −1). Two values on a page (C2): the rear dial the
    first, the front dial the second. (A5, A14)
12. **Viewfinder:** every layout rect has its viewfinder copy; centre on x 399.5; lay sliders out as A11; keep
    what matters inside 800 px. (A11)
13. **Menu rows** as the camera's: 62-row bars 64 apart, name from x 35, value to x 874, the tab's colour for the
    cursor, a drop-down for a value. Use the camera's own menu tables where we can. (A12)
14. **Words:** the camera's terms; Title Case; short forms in cells, full names in titles. A slider whose two ends
    are two effects is named for them in the slider's order, left end first ("Clarity / Glow"). (A15)
15. **Space:** a page picture's stream must fit `HB_BUF`, 16,384 B (`firmware/build.py` asserts it). Code space at
    PR #152's build: `.ext11` 49,072 of 65,536 B; `.ext12` 130,144 of 131,072; `.ext13` 81,728 of 81,920; `.ext14`
    15,776 of 16,384; `.ext15` 130,640 of 139,264. Read the build's own SIZE lines before designing: these move
    with every change. So: large words as camera text, small words as small pictures, one stored picture tinted at
    run time, only the moving parts drawn live.
16. **The camera's own pictures first.** Where the camera has a picture for a thing (a dial sign, a value's sign or
    digit), draw that picture by its id, at the place the camera draws it, rather than a copy of our own. Read it at
    run time from the camera's picture table (`(0x60379740)` + 4 × id → its descriptor; `rowtitle.s rt_cpic`); never
    copy it into the repo or a card file. It then matches the camera's pages pixel for pixel, costs no card space,
    and lines up with the camera's other values. A slider page's value is always the camera's pictures: the sign in
    its 16 px cell from x 663, the digit in its 22 px cell from x 679, both 38 rows from y 458, so "±0", "+1" and
    "−5" share one left edge. Ids on stock 1.1 (om-emu draw log, Contrast):

    | Id | Picture | Size | Where Contrast draws it |
    |---|---|---|---|
    | 10320 | front dial's sign (teeth up) | 50 x 36 | our two-row pages' lower row |
    | 10321 | rear dial's sign (teeth down) | 50 x 36 | x 840, y 459 |
    | 12960..12969 | value digits 0..9, white with an outline | 22 x 38 | x 679, y 458 |
    | 12970, 12971, 12972 | value signs "±", "+", "−" | 16 x 38 | x 663, y 458 |
    | 12900..12959 | the small grey font | | |

---

## C. Where our pages differ from the camera's

Our pages as of camera-titles-9 on `feature/row-pages-band`, **camera-tested and accepted by the owner
(2026-12-13: "Looks great!!")**, with camera-titles-10's knob fixes (C10, C11). These are recorded differences, not mistakes; the rules in part B describe the
camera, and a new page that departs from them needs the owner's word.

| # | What | The camera | Ours | From |
|---|---|---|---|---|
| C1 | Curves, Color Mix | No title; INFO hint centred at the bottom. | A title, left-aligned from a fixed start, with the INFO key under it at the left. | The owner (camera-titles-5 to -9) |
| C2 | Two values on a page | One slider or one row of choices. | Halation, Film Grain, Corrections: two rows of 45 in the band. | PR #152 |
| C3 | Corrections' choices | 112 px cells, centred, the cell the band's full height. | Words spread to the band's ends; the box one row high. | The owner (camera-titles-3) |
| C4 | Dial signs | One, at the title line's right end. | One per row, at its left: the camera's pictures (B16), ink x 59..100, as far from the edge as each row's `+`. | PR #152 |
| C5 | Values on two-row pages | Right of the title, a picture. | Beside each row's name. | PR #152 |
| C6 | Notes | None. | "not shown live", small: right of the title on Halation and Film Grain; under the slider's middle ("* not shown live") on Clarity / Glow, its ends named "Clarity *" and "Glow". | PR #152, the owner (camera-titles-5) |
| C7 | H/S/L and Split Tone bars | (No stock page like them.) | Hints at the left over the bars, on the title line (B2); the bars 409 px from x 157, ending before the camera's Reset guide (#175), which is drawn again over the band (`rt_reset`). | PR #152, #175 |
| C8 | The INFO hint's word | Names what INFO switches to. | Names the page showing ("Tone [INFO]"). | PR #152 |
| C9 | Title after a change | Adds the choice's name. | Does not change. | Not decided |
| C10 | Knob colour | 212, 255, 0. | Was 211, 235, 0 ("matched by eye"); 212, 255, 0 since camera-titles-10. | Fixed (owner: "Yes, do both"; emulator only until its camera test) |
| C11 | Knob size on Clarity / Glow | 36 px of lime. | Was 32 px; 36 since camera-titles-10. | Fixed (as C10) |
| C13 | Knob size on Halation, Film Grain | 36 px of lime. | 22 px (26 with its edge), on a 3-row line: two sliders share the band's 90 rows. The end steps on the line's ends as B4 (line x 416..666, both rows the same length), since slider-ends. | Follows C2 |
| C12 | Zero on Clarity / Glow | "±0". | Was "0" (camera text has no "±"); since slider-ends the camera's own value pictures (B16), which line up with "+1" and "−1" as on Contrast. | Fixed (camera-tested) |

---

## D. Matching the camera on the camera

| Do this | Why | Status |
|---|---|---|
| **Paint the band yourself.** | The camera draws no band under our pages on the wheel screen; om-emu does. | camera-tested (row-band-1: "the band works") |
| **Set the font around DrawText** (GcSetFontById 0x610f459d id 1, mode 2 by 0x610f4647, put back by 0x610f50d1). | Otherwise the camera uses whatever font is current: bold, big titles. om-emu always has font 1. | camera-tested (camera-titles-3 → -4) |
| **Lift the clip's top for text above the page object.** | The camera clips text at the object's box; om-emu does not. | camera-tested (camera-titles-2 → -3) |
| **Do not centre text in a box that starts left of the page object.** Left-align it from inside the object. | The camera cut the first letter of such titles; om-emu did not. | the cut and the fix camera-tested (camera-titles-7, -8 cut; -9 whole); the cause (the box's start left of the object) is analysis |
| **Never move a camera layout rect without checking every screen that uses it.** | WB Compensation's title rect is also Channel Swap's and the film list's. | camera-tested (camera-titles-6) |
| **Test the first view after opening Picture Mode.** | The camera copies a page's objects from their template at each opening. | camera-tested (PR #152 SD tests 4-6) |
| **Leave room for the camera's "Reset [OK Hold]" guide** (rear x 604..783, viewfinder 524..703, y 528..577 on the wheel screen) under any picture of ours in the band. | The camera draws the guide, then the band, which can hide it: `rt_reset` (rowtitle.s) draws it again over our H/S/L and Split Tone pictures. On v0.42-t1 the camera showed it over the bars. | camera-tested (#175: v0.42-t1 overlap, rb1 fixed; hidden hint fixed 2026-12-15) |
| **Do not rely on a hook that only om-emu reaches.** | Our hook at the guide frame's lookup ran in om-emu, never on the camera. | camera-tested (PR #152 SD test 2) |
| Give each row its real height: two 45-row rows, text centred, a row with a descender on top. | Rows 36 apart touched. This showed in om-emu too: check the emulator shot for it. | camera-tested (camera-titles-5 problem; -7 accepted) |
| Small-word pictures: stems 1 px heavier than DejaVu Sans Condensed. | Done in commit 9bad1e5 to match the camera's weight. | emulator only (no camera result names it) |
| Check the viewfinder too. | | unknown (no camera result names it) |

om-emu differs from the camera in these ways, all camera-tested: it draws the band under our pages; it does not
clip text at the page object, top or left; it always has font 1 current; it reaches a lookup hook the camera does
not; it does not draw the colour wheel.

---

## E. Not covered yet

| Area | Needed for | Evidence missing |
|---|---|---|
| Playback screens | A Film Rolls playback panel | No capture at all |
| The shooting screen's information | Any indicator of ours in live view | Captured (three INFO views), not measured |
| Full-screen pages of our own | A list of rolls, a set-up page | No stock model chosen: the nearest are the settings sub-page (A12) and the control panel (A13) |
| Icons | New cells and strip pictures | Stroke, size and edge not measured |
| The colour wheel | Any wheel of ours | om-emu does not draw it; a photo of the camera is needed |
| Menu tabs camera 2, AF, video | Menu rows there | Not captured |
| Motion | Page changes | Nothing from stills |

## Checklist for a new page

1. Which stock page is it like: slider, choice, picture, menu row, sub-page? Copy that page's numbers from part A.
2. Title as B2. Band as B3. Slider as B4 or choices as B5. One value per page.
3. Cursor frame and current-choice olive as B6; disabled things grey.
4. Hints as B8; the '*' as B9; keys as B11.
5. Viewfinder copies as B12. Stream under 16,384 B.
6. Anything that departs from part A: the owner's word, then a line in part C.
7. On the camera, not only in om-emu: the band, clipping (top and left), the font, the first view after opening
   Picture Mode, the viewfinder.
8. A test in `tools/test/emu_test.py` for each place the page draws.

## How this was measured

Stock firmware 1.1 (the decoded main section, no patches) in om-emu with `research/showcase/shoot.sh` on a blank
card: 171 screenshots with draw logs across Picture Mode on every creative-dial position, values changed with keys
and both dials, INFO pressed, the viewfinder, the control panel, the WB strip, MENU tabs, drop-downs and
sub-pages. Text facts come from om-emu's draw log (every DrawText with its string, colour, edge and box; bitmaps
with their positions); everything else from the screenshots' pixels by script. The screenshots stay out of the
repo.
