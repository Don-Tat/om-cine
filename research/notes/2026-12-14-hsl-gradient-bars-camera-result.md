---
date: 2026-12-14
status: camera-tested
areas: [menus, tone-colour]
branch: feature/hsl-swatches
---

## Gradient bars and title line on the camera: both good; H and L sliders too grey at low Saturation (camera-tested)
- Camera (SD card build of 2a7885d): the H / S / L and Split toning gradients look right, and the two titles are level
  with the other pages'. Settles the open camera questions of
  2026-12-14-openvg-function-table-and-gradient-bars.md and 2026-12-14-bar-hints-on-the-title-line.md. Viewfinder not
  reported separately.
- Problem: at Saturation -2 or lower the Hue and Luminance sliders are too grey to tell their steps apart.
- Change: both sliders now show their steps at Saturation -1 or more (card/mkhbar.py S_SHOWN_MIN, hvbars.s
  HV_SHOWN_S). The swatch and the Saturation slider are unchanged. Camera-tested: good.
