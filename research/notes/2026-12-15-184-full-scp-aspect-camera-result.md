---
date: 2026-12-15
status: camera-tested
areas: [crop, bugs]
branch: fix/issue-184-aspect-scp
issues: [184]
---

## #184 fix on the camera: the full Super Control Panel names XPan after a half-press
- Build: `fix/issue-184-aspect-scp` 9a043fa8 as an SD card build (CADUCEUS.BIN 7e04c145, CODE.BIN ea9c9d1a, loader
  822767b8 unchanged); see 2026-12-15-184-full-super-control-panel-aspect-cell.md.
- Owner's camera: with EVF Auto Switch On, the LV button puts the full Super Control Panel on the rear screen; there
  the Image Aspect box shows the new ratios after a half-press (owner: "it looks good"). The debug log: SD load in
  full, Image Aspect 6 (XPan), no errors.
- Reaching the panel: with EVF Auto Switch Off the LV button only swaps viewfinder and rear screen (the manual's
  View Selection), so that camera never shows the full panel; press and hold LV for the setting.
