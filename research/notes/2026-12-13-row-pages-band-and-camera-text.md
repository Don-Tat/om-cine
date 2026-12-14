---
date: 2026-12-13
status: camera-tested
areas: [menus]
branch: feature/row-pages-band
issues: [159]
---

## Row pages: the slider band painted by the page (camera-tested), and a first look at camera-drawn titles (#159)
- **Owner's camera (SD card build of #152, c6769b20):** the Glow / Clarity page shows no grey band under its slider;
  the camera's own Contrast page does (owner's photos, 2026-12-13). om-emu draws the band (picture 10957, set as the
  wheel screen frame's picture in its layout, 0x61451d60 / 70 / 80) under every row page, the SD build booted in
  om-emu too (CADUCEUS-emu.BIN applied at a half-press, then the page opened: band shown). So the camera does not
  draw that frame there at all, matching #152's camera test 3 ("guide frame lookups 0"): the emulator is not a model
  of this frame object.
- **Fix (9bad1e5, row-band-1):** card/mkrowpage.py GROUND = 52 (palette 62, 0x99282828, as #152's first camera tests)
  from the page's row 46 (BAND_TOP, screen y 510) down; the title rows above stay clear over the live view. The
  outlined letters (put_text) get 1 px heavier stems, as the camera's (rgbpics.guide5); NW 222 -> 223 for "Noise
  Filter". Worst page stream 15,708 B (HB_BUF 16,384). The band is the picture's 680 px (rear x 157..837), not the
  camera's full 900. Test `row-pages-paint-their-own-band`: the frame's states poked back to stock (10172 / 10173 /
  10172), then luma at (830, 580) on four row pages must be 25..35; caught on main (Y 11), passes on 9bad1e5; full
  suite 367 pass, 0 known, 0 FAIL. **Camera (owner, 2026-12-13, package 828930b4):** "the band works", "the grey
  shading looks good".
- **Camera-drawn titles (#159), analysis / emulator only:** om-emu's draw log (`draw:`) shows the camera's slider
  titles as text draws ("Contrast", "Sharpness", "Shading Effect": colour 13, edge 7, box 409 x 61 at (245, 446));
  the choice rows' titles ("Channel Swap", "WB Compensation", "Color Profile 1") the same with box 559 x 61 at
  (170, 446). The wheel screen (our row pages, the colour wheel, Split toning) draws no text at all.
  - The slider title is a type 0x8010 layout record: 0x6145eb9c (id 0xf19) and 0x61404a88 (id 0xd00), each with its
    rect pair (x, y, w + 1, h + 1) = (245, 446, 410, 62) at 0x6145c16a / 0x6140446e; its states {0xffff, 7, 1, 0, 0}
    hold no string (set at run time).
  - The wheel screen's objects: the null-separated pointer list at 0x60377958 (0x61451e78, ed0, f28, f80, fd8, e60,
    2030, 2088, 20e0, 2138, 2190; a 0 at 0x60377984, then the next screen's list). Code reaches these lists by index
    (e.g. 0x61176cb8: `add 0x6037794c,a2` on a computed offset), not by a pointer to the list.
  - So a camera title on the row pages needs: a text record of ours (a copy of 0x6145eb9c's shape, in our space),
    a place in the wheel screen's object list (the list cannot grow in place: relocate it and whatever indexes it),
    and the call that sets a text object's string, with our string ids through st_get. Not tried yet.
