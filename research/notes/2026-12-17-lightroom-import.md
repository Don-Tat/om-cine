---
date: 2026-12-17
status: analysis
areas: [looklab, tone-colour]
branch: feature/lightroom-presets
---

## Opening a Lightroom preset in LookLab follows Lightroom's measured behaviour
Checked against Lightroom's own exports of the hue target with four slider presets (Camera Natural). Mean colour
difference (CIEDE2000) between LookLab's reading of the preset and the export:

| Preset | Doing nothing | Old import | New import |
|---|---|---|---|
| Portra 160 | 7.28 | 4.30 | 2.18 |
| Gold 200 | 9.35 | 9.02 | 4.56 |
| Portra 400 | 12.44 | 7.76 | 4.85 |
| Velvia 50 | 9.37 | 5.91 | 4.49 |

What is left is mostly extreme colours that the export clipped to sRGB.

**Lightroom's order, the one that fits best:** HSL sliders, then the tone curve, then the R, G and B curves. The curves work in
ProPhoto primaries with sRGB's gamma. On the tone curve the largest and the smallest channel follow the curve, and
the middle one keeps its place between them (the rule of Adobe's DNG SDK). Curves before sliders fits worse. Straight
lines or a smooth line between the curve's points made no difference. Keeping colours outside sRGB between the
sliders and the curves was worse.

**What the import uses** (`webapp/src/convert.ts`, `lightroomTransform` and `lightroomExtras`):
- HSL sliders: the measured 8 x 3 tables (`lightroomSliders` in `camcolour.ts`, data from `research/sl-steps/`).
- Grain, vignette, Clarity: the export's matched tables read backwards (`fromExtras` in `presetexport.ts`).
- A preset on Adobe Standard: the camera's colour is first turned into Adobe Standard's (`toAdobeStandard` in
  `lrprofile.ts`). Steps of 0.6 settle on every colour tried, whole steps swing for ever on bright cyans.
- A profile's name no longer replaces the preset's own name.

**Still guessed:** white balance, exposure and the tone sliders, Saturation, Vibrance, split toning and colour grading,
and the Adobe Color profile (read as if it were the camera's Natural).
