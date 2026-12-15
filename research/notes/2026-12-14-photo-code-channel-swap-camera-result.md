---
date: 2026-12-14
status: camera-tested
areas: [looklab]
branch: feature/photo-code-4
issues: [168]
---

## Photo code om3.2 with Channel Swap: camera test passed

Camera result for the build of `2026-12-14-photo-code-om3-2-channel-swap.md` (commit 4317cf7 as the SD card build,
"v0.42-pc4" in the debug log; the flashed loader unchanged).

Three film photos, the code read from each JPEG with `devkit/photo-code/om3code.js`, each compared with the debug
log's "Channel Swap on COLOR 1-4" line:
- a film with Channel Swap Off: 64 characters, byte 45 = 0;
- a film with R-G: byte 45 = 1;
- the first film again with B&W (no filter): byte 45 = 6, the rest of the code the same as with Off.
A photo on a COLOR without a film kept its blank fields, as before. Owner: "shooting feels normal".

Not camera-tested: the other colour swaps, the B&W filters (Yellow / Orange / Red / Green: byte 45 = 7..10) and a
film as built with no half-press before the shot; these are in the emulator test
(`photo-code-om32-carries-channel-swap`).
