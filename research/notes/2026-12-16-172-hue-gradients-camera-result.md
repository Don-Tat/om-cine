---
date: 2026-12-16
status: camera-tested
areas: [tone-colour]
branch: feature/hue-gradients-preview
issues: [172]
---

## #172 H/S/L gradients at 6 degrees a step: camera check passed (SD card build)
- Build: branch `feature/hue-gradients-preview`, commit 6506e95 (SD card build, CADUCEUS.BIN only changed from v0.42-beta).
- Change: `card/mkhbar.py` paints the H/S/L bar gradients at 6 degrees a step for all 12 colours (was the old per-colour
  fit, so Yellow and Cyan showed about 96 degrees at +-5). `webapp/src/preview.ts` 'even' uses the same 6 for all.
- Owner's camera test, 2026-12-16 (ColorChecker): the colours in the live view match the colours in the gradient.
- Not yet tested: the flashed (full firmware) build, and the LookLab preview against the camera on films.
