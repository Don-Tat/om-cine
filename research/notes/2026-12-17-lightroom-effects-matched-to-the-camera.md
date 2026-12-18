---
date: 2026-12-17
status: analysis
areas: [looklab, grain, shading, tone-colour]
branch: feature/lightroom-presets
---

## Lightroom's grain, vignette and Clarity matched to the camera's effects
Lightroom Classic 16.0.1, exports from the comparison plug-in. The amounts are in `webapp/src/presetexport.ts`,
fitted by `research/sl-steps/lr_effects.py`.
No effect has been compared with a camera JPEG in Lightroom.

- **Effects:** the camera's side is the preview's model, measured on a camera (calibration card 2 and the stock Shading
  levels, 2026-11-18), put on one photo's plain Lightroom export. No new camera JPEGs.
  - **Film Grain:** Lightroom's Y noise is 0.18 of the amount at size 25, 0.30 at size 10, 0.14 at size 50. Size 10 / 25 / 50
    have the camera's Fine / Medium / Coarse clump size. The old amounts were less than half of what is needed. Strong
    grain needs more than 100: cut at 100. Lightroom's grain has no colour; the camera's has.
  - **Shading:** the camera is darkest at the far corners, so Midpoint 65 - 70 (dark) and 40 - 45 (light). Error of the
    brightness ratio, RMS over the frame: 0.07 - 0.29 -> 0.02 - 0.03.
  - **Glow / Clarity:** only Lightroom's Clarity, and it stays a rough match: it takes away about 20 - 30 % of the
    difference. Adding Texture and Dehaze gains little more (5 - 9 %), so they are left alone.
