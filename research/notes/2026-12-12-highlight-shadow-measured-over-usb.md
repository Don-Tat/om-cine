---
date: 2026-12-12
status: camera-tested
areas: [tone-colour, tooling]
branch: experiment/hs-capture
---

## Highlight & Shadow measured on the camera over USB (build hs1)
- Build `v0.41-hs1` (experiment/hs-capture, E1479999.BIN `ec044566…c185`): t_cap at st_run's entry copies a
  still's request R (0x800 B), output O (0x1200 B) and the luminance LUT O+3828 points at (256 × u16, 10-bit) into
  CV_WRK (0x60fdd000), with the C / R / O pointers. Read with `Om3Usb.exe read 60fdd000 1c40` after each shot (MTP,
  camera kept on). COLOR 1, a film with Blacks / Whites 0 and no RGB curves.
- Where it acts: the luminance LUT only. The gamma tables (O+1252..) are the same for every setting. With
  Sh / Mid / Hi all 0 the LUT is a fixed table in ROM (0x6068cf08 for this still); any other value gives a LUT in
  RAM near R (heap). None of the three values sits in R or O as a plain byte (searched for 7 / -7 / 3 in each
  capture), and R+1568 (the art override) stays 0. The RAM LUT's builder is not found yet; 0x60518f09.. copies the
  LUT into O+3832 and calls 0x604aedcc when 0x604aea60(R+1556) says so.
- Why om-emu could not show it: its fake live job never reaches a RAM LUT (2026-12-12 plan note).
- LUT change against all-0, in 10-bit output units (1023 = full scale), at LUT input 0..255:

| Setting | 0 | 32 | 64 | 96 | 128 | 160 | 192 | 224 | 255 |
|---|---|---|---|---|---|---|---|---|---|
| Shadows +7 | +0 | +109 | +97 | +25 | +0 | +0 | +0 | +0 | +0 |
| Shadows -7 | +0 | -108 | -95 | -25 | +0 | +0 | +0 | +0 | +0 |
| Shadows +3 | +0 | +47 | +42 | +10 | +0 | +0 | +0 | +0 | +0 |
| Highlights +7 | +0 | +1 | +1 | +0 | +4 | +59 | +117 | +106 | +0 |
| Highlights -7 | +0 | +1 | +1 | +0 | -4 | -59 | -117 | -105 | +0 |
| Midtones +7 | +0 | +109 | +189 | +229 | +235 | +208 | +154 | +93 | +0 |
| Midtones -7 | +0 | -107 | -187 | -229 | -235 | -208 | -154 | -93 | +0 |
| Sh +7, Mid +3, Hi -7 | +0 | +156 | +204 | +158 | +73 | -11 | -64 | -62 | +0 |

- Each value is linear: Shadows +3 is 3 / 7 of +7 at every entry (0.40..0.45, rounding). Minus mirrors plus.
- Peaks: Shadows ±11.5 % at input ~40 (16 %), back to 0 by ~47 %. Highlights ±11.9 % at ~200 (78 %), from ~50 % up,
  0 at 255. Midtones ±23 % at ~114 (45 %), over the whole range, 0 at both ends.
- They do not add: Sh +7, Mid +3, Hi -7 differs from the sum of the three by up to 44 (4.3 %), most in the middle.
  Applying the three one after another (as maps on the output) fits worse (37..86). So the camera builds one
  curve from the three values together; its rule is not known yet.
- Against the drawing (2 CV_STEP a step, a Catmull-Rom through 0 / 25 / 50 / 75 / 100 %): wrong place and size.
  Shadows peaks at 25 % and 16 % in the drawing, 16 % and 11.5 % on the camera; Midtones 16 % in the drawing, 23 %
  on the camera.
- Next: find the RAM LUT's builder (who writes the heap LUT before st_run), or draw each value from these
  measured shapes, which is exact for one value at a time and within 4.3 % for mixes.
