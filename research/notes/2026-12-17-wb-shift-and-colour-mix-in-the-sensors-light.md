---
date: 2026-12-17
status: camera-tested
areas: [looklab, tone-colour]
branch: feature/lightroom-presets
---

## WB shift and Color Mix work in the sensor's light: the exports' film maths is within 0.7 to 0.8 of the camera
Colour differences are CIEDE2000. Photos: CC170205.ORF (the fine hue target) developed with RAW Data Edit.

- **WB shift, from the maker notes** (ImageProcessing 0x0100, red and blue gain): +5 A = red x 1.10, blue x 0.90; +5 G =
  red x 0.90, blue x 0.90. So 2 % a step, on the sensor's channels, before the camera's colour matrix (0x0200).
- **The rule:** JPEG value -> light (one curve) -> back through the matrix -> gains -> matrix -> curve. Only the curve
  was fitted (`research/sl-steps/wb_shift.py`). It is far from sRGB's curve: JPEG 0.5 is light 0.12, not 0.21.
  Error on bright colours for A+5, A-5, G+5, G-5: 0.42 to 0.48, was 1.6 to 1.85 with LookLab's old gains.
- **Color Mix** is a matrix on top of the same camera matrix: 0x0200 of a film JPEG = `mixMatrix` x the plain matrix,
  within its rounding. So the exports now use the new curve for it and for Channel Swap too.
- **Films, model against the camera's JPEG** (bright colours; before -> after): Portra 160 0.82 -> 0.77, Gold 200
  1.04 -> 0.79, Portra 400 1.00 -> 0.67, Velvia 50 2.39 -> 1.94 (worst near Lab hue 200, 5.4). These checks were not used
  in the fit. Dark and mid tones are hardly in the target.
- The films on the camera were the recipes of 51d99ae (2026-11-15), not today's: their Saturation, tone, contrast and WB
  shift are in the maker notes, and the version with RGB curves and Color Mix fits best.
- **RAW Data Edit and white balance:** all 13 new JPEGs came out with Auto WB, the RAW was 6400 K. The four film shots
  were repeated with 6400 K asked for and came out with Auto again. The cause is not known.
- **No film, Lightroom against the camera** (even areas, mostly dark background): Camera Natural 1.7, Adobe Standard
  2.3, Adobe Color 1.8. The profiles correct it: `2026-12-17-lightroom-export.md`.
- LookLab's preview uses the same rule. The corrected order brings the films closer still:
  `2026-12-17-camera-processing-order.md`.
