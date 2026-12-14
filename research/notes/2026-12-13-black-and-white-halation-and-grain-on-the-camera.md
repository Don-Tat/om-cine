---
date: 2026-12-13
status: camera-tested
areas: [tone-colour, halation, grain]
branch: feature/color-processing
---

## Black and white test 2, result 2: Halation is grey on the camera; Film Grain still adds colour speckle

Same build as `2026-12-13-black-and-white-test-2-camera-result.md` (3c783eb). The owner tested Halation and grain on a
black and white film (COLOR 1 at B&W Green, Film Grain 5 Medium). Debug log: 4 of 5 photos had a pass of ours (longest
364 ms); grain tiles made 0, so the grain went the CPU route. Measured on the JPEGs (Cb / Cr per pixel): the four
photos before the grain photo have no colour at all (Cb = Cr = 0, at most 1), Halation included; the grain photo has
coloured grain (mean chroma 8, 99th percentile 21) with no overall cast. So the grey Halation (`hl_c0`) works on the
camera, and grain needs its own black and white handling (both routes: the CPU pass and the camera's texture with our
colour tile) if the owner wants it.
