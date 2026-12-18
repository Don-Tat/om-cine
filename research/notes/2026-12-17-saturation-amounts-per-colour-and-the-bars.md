---
date: 2026-12-17
status: camera-tested
areas: [menus, tone-colour]
branch: feature/lightroom-presets
---

## Saturation per colour: the camera is far more even than the H/S/L bars showed
- Camera (SD card build of 9bb1bb3): the corrected bar hues look right.
- Stock amounts (12 records at 0x606ba608, steps at 0x606d413c). Colour left at Saturation -5, at the middle of each
  colour's area, with 0.0021 a unit:

  | Left at -5 | Colours |
  |---|---|
  | 3% | Red |
  | 22% to 24% | Yellow, Orange, Orange-red, Cyan |
  | 34% | Magenta |
  | 50% to 51% | Violet, Blue, Blue-cyan, Green-cyan, Green, Yellow-green |

- The differences are the stock firmware's own. Our patch does not change them.
- Check against photos: the 66 usable patch readings with Saturation below 0 in `research/film-grading/camera_response.json`
  fit 0.00213 a unit. The Saturation + copies gave 0.00210. The RMS error is 0.075 of the colour's strength, against
  0.293 with no change. Red has no usable patch, so its 3% is calculated only.
- Fault: card/mkhbar.py used LookLab's preview numbers (`OM3_CAL`), fitted to chart patches that sit off the middle of
  their areas. They turned Yellow, Orange-red and Cyan fully grey at -4 and left Violet at 72% at -5.
- Change: the bars use the stock amounts, checked by `static:bar-saturation`.
- Hue: the bars turned every colour 30 degrees at +-5. They now turn each colour as measured, from 23 (Blue, -5) to 44
  (Red, -5). Hue - was photographed on Yellow, Magenta and Cyan only. The others take the strength of their own Hue +.
- Luminance: the bars capped the effect at a colour strength of 0.25. The camera does not (19 patch readings: RMS error
  0.0034 without the cap, 0.0084 with it), so the bars' steps are 12 to 31% larger now.
- Split toning: Orange-red, Red, Magenta and Violet were drawn 3 to 11 degrees from the tint `st_k` gives. Now they match,
  checked by `static:bar-tints`. The tints stay drawn at full strength, not as faint as in a photo, so they can be read.
- The Hue and Luminance sliders follow Saturation all the way to -5. They used to keep the colours of -1 below it, so
  they showed colours the photo does not have. Red is all but grey at -5, as in the photo.
- The swatch, in the bar and beside "Color", shows the picked colour at Hue, Saturation and Luminance 0, so it still says
  which colour is picked. The set colour is at each slider's caret.
- Camera (SD card build of d6352f7): bars, swatches and tints look right, no issues. The per-colour amounts above remain
  calculated. LookLab's preview uses the same numbers.
