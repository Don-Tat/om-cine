---
date: 2026-12-13
status: camera-tested
areas: [tone-colour, grain]
branch: feature/color-processing
---

## Black and white test 3 on the camera: grey grain works (camera-tested)

The SD card build of `feature/color-processing` c4f8031 (CADUCEUS.BIN 7f8b499f…, CODE.BIN 6a7f3834…, with the Picture
Mode button test 6 CORE.BIN b8d758b8; build entry `2026-12-13-black-and-white-grey-grain.md`) on the project owner's
OM-3. Debug log: grain tiles made 2 (the camera route, Coarse), Film Grain 5 Coarse, COLOR 1 at B&W. On the JPEGs the
chroma is Cb std 0.08..0.23, Cr 0.07..0.17 (max 5, JPEG rounding), against 8.1 / 4.5 on test 2's grain photo, with
the Y grain unchanged (std 23). So the grey tile (`tg_g4bw`, its own texture key) is used on the camera. Black and
white is now camera-tested in all its parts: the five filters, grey Halation, grey grain.
