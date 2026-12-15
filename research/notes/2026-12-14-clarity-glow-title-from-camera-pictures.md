---
date: 2026-12-14
status: camera-tested
areas: [menus]
branch: feature/slider-ends
issues: [165]
---

## Clarity / Glow title drawn with the camera's own value pictures (camera-tested)
- Our own "±0" picture and dial sign did not line up with the camera's: the camera draws each slider value as two
  pictures (sign cell 16 x 38 at x 663, digit cell 22 x 38 at x 679, y 458) and the rear dial's sign at x 840, y 459.
- The page now draws those pictures by id from the camera's picture table (pointer at 0x60379740, entry = table +
  4 * id, each to a descriptor `<6H3I>`). Ids on stock 1.1: docs/DESIGN.md B16. Nothing is copied into the repo.
- Picture payload: a 4-byte header (height - 1, width - 1, type 11), then 8-byte words of five 12-bit tokens
  (colour << 4 | run - 1).
- The clip (gc + 24, gc + 28) stops at the page object, so a draw right of it widens x2 for that draw only.
- Camera: the Clarity / Glow title looks right, the viewfinder's too. Also camera-tested on the same build: both dials
  on that page and the end steps on the line's ends on Halation and Film Grain.
- After the camera test: the Clarity / Glow knob was 37 px, 1.5 px left and 0.5 px high of Contrast's and Shading's,
  and its dot 5 px. `mkrowpage.big()` now draws the camera's 36 px knob and 6 px dot at its place (om-emu: same
  extents, 8 anti-aliased edge pixels differ on the knob; the knob fix is emulator only).
