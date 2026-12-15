---
date: 2026-12-15
status: camera-tested
areas: [menus, bugs]
branch: fix/color-menu-text
issues: [175]
---

## #175: the camera's Reset hint ran into the H/S/L and Split Tone bars; the bars end before it now
- **Report (htreguier, v0.41.1):** on the colour wheel row, "Sat. All" sat across the top edge of its hint box with all
  colours on; on Split Tone (all colours still on) "Color Select INFO" did the same; and the "Color All" box did not
  line up with "Reset [OK Hold]" beside it once Saturation was changed.
- **v0.41.1 in om-emu shows all three** (88e6502): the hint box frame at y 521..570, its word ~y 503..536 across the
  top edge; the Reset box at y 528..577, 7 px lower.
- **main af99186 (emulator):** spots 1 and 2 are gone. Since #152 / #159 the hint frame's rectangle (0x61451e40) is the
  band (900 x 90 at y 510) and the picture widget (0x61451e50) 790 x 91 at x 55: "Sat. All" and "Color Select INFO"
  sit inside the band, no box. Camera-tested on rb1 (below): owner, "yes they looked clean too".
- **main, camera (owner's photos, v0.42-t1):** "Reset [OK Hold]" is drawn **over** our bars at its stock place (rear
  x 604..783, viewfinder 524..703, y 528..577: the guide's layout rects, `524,528,180,50, 604,528,180,50`), over
  "L±2" on H/S/L and "H±0" on Split Tone. The bars (mkhbar.W 676 from rear x 157) reached x 832. **om-emu draws our
  picture over the guide instead, so it hid the hint**: a new emulator / camera difference (docs/DESIGN.md part D).
- **Fix (owner, 2026-12-15, from a mock-up: "Shorter bars"):** mkhbar.W 409 (SLW 67, GW 61: 6 px a step, about
  v0.41.1's size), the bars end at rear x 565 / viewfinder x 515, 8 px or more before the guide; the picture stays 790
  wide, clear to the right. Data only: no hook, no new code. build.py asserts the room; test
  `hsl-and-split-tone-bars-leave-room-for-reset` (no bar ink at x 590..845 on the bar's rows, changed H/S/L one colour
  and all, changed Split Tone) passes on the fix and is caught on main af99186.
- **Camera-tested:** test build v0.42-rb1 (`test/i175-rb1` = the fix + its name; CADUCEUS.BIN 4285568e, CODE.BIN
  d73ba466): owner, 2026-12-15: "it works, the reset hint fits now".
