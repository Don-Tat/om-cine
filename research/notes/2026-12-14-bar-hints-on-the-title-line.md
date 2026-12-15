---
date: 2026-12-14
status: emulator
areas: [menus]
branch: feature/hsl-swatches
---

## The H/S/L and Split Tone hints moved up to the title line (emulator only, camera test pending)
- Seen in om-emu: the row pages' titles (Halation) span rows 460..493 (baseline 493, 16 rows clear over the band at
  y 510). The H/S/L and Split Tone hints' words spanned 471..504 and the INFO key reached the picture's rows: 11 rows
  lower, 5 rows over the band.
- Now the hints' word box is the titles' (card/mkrowpage.py HINT_ROWS = TITLE_BOX's rows, -63..-2 over the picture)
  and the whole INFO key is drawn by rowtitle.s (RT_KY: its last row 5 under the box's, as before); the bar picture's
  5 top rows are clear. Both words now span 460..493.
- docs/DESIGN.md B2 now has the rule: every title-size text over the band uses the camera's title box. Test:
  emu_test bar-hints-on-the-titles-line (passes; caught on main 621471e).
