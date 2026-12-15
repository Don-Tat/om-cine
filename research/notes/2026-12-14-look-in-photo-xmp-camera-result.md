---
date: 2026-12-14
status: camera-tested
areas: [looklab, code-space]
branch: feature/photo-xmp
issues: [115]
---

## The look in the photo's XMP: camera result of test 1 (v0.42-x1, SD card build)

The owner's camera, 2026-12-14, test build v0.42-x1 = `feature/photo-xmp` 3d64431 plus its name (SD card build:
CADUCEUS.BIN 38c12ec2, CODE.BIN e47f507f; loader 822767b8 and CORE.BIN b8d758b8 unchanged). Photos read with
`exiftool -config docs/caduceus-xmp.config -XMP-cad:all` and LookLab's `lookFromPhoto`. Camera-tested, every step passed:

- RAW+JPEG on COLOR 1 with FILM 1 and FILM 2, COLOR 2 with FILM 6 and FILM 7: every JPEG carries the `cad:` fields with
  the right film number (5k + v) and name. FILM 6 (CineStill 800T): `Halation="5"`, `FilmWbMode="12"`,
  `FilmWbKelvin="3200"`; its hue, light, contrast, Blacks / Whites, Halation and WB equal its om3.2 photo code.
- A burst of four in the same second: all four with fields. A photo rated in playback: `xmp:Rating="1"`, fields intact.
- COLOR 1 on its own settings: `Film="0"`, no `Look`, the other fields there (no photo code on such a photo, so LookLab
  reads it from the fields). Monochrome Profile 1 JPEG: no fields. Every ORF: no fields.
- exiftool -validate: only its minor warnings about the camera's own EXIF, none about the XMP.
- Start-up, a short video, the curves page and Halation Radius (their code moved 4 KiB) normal (owner: "curves and
  halation radius look normal").
- Four earlier photos without fields were taken before the camera was switched off and on after the card change, so
  it still ran the build loaded at its last start (their UserComment is another build's photo code): not this build.
