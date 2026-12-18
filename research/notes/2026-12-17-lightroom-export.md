---
date: 2026-12-17
status: analysis
areas: [tone-colour, looklab, films, bugs, tooling]
branch: feature/lightroom-presets
---

## How LookLab's Lightroom profiles and presets are made, and how close they come
Colour differences are CIEDE2000, about 1 is the smallest visible. Code: `webapp/src/lrprofile.ts` (profile),
`presetexport.ts` (preset), `camcolour.ts` (the camera's colours, the 24 sliders), all from `research/sl-steps/`.

**Profile:** one 32 x 32 x 32 colour table (`crs:RGBTable`, layout in `lrprofile.ts`) on Adobe Standard, which exists for
every camera. The table corrects Adobe Standard to the camera's JPEG, then applies the whole film, Channel Swap
included. WB mode, Sharp, Halation and the effects are not in it.

LookLab offers the profile with a preset that selects it, since presets are the usual way to use Lightroom. The preset
names the profile by UUID, as Adobe's own presets and the plug-in's test presets do, and adds what the profile does not
hold: the film's WB mode, Sharp, Grain, Shading and Glow / Clarity. Those left the profile, so they are not applied twice.
Sharp to Lightroom's Sharpening (Off 0 to +2 70, normal 40) was chosen by eye, not measured. Not yet tried in Lightroom.
The slider preset stays 3 to 5 from the camera, so it is not offered. Its code stays for the test presets.

**Preset:** sliders and curves on Camera Natural. All 24 HSL sliders are solved together, side effects included. WB shift,
split toning and RGB curves are in the red, green and blue curves, Color Mix in the HSL sliders. A channel swap
cannot be copied.

**The fault it replaces:** up to v0.42-beta the preset's Hue went the wrong way and its Saturation and Luminance were far off.
Over 68 films the calculated difference was larger than with no sliders at all. `rapidraw.ts` had the same fault by
reading. Its export now uses the same solver and has not been looked at in RapidRAW.

**Against the camera's film JPEGs** (hue target, bright areas). Exported by the plug-in from Lightroom 16.0.1 with the films
the camera had (recipes of commit 51d99ae):

| Film | Preset | Profile |
|---|---|---|
| No film | - | 0.75 |
| Portra 160 | 3.7 | 1.2 |
| Gold 200 | 4.3 | 1.0 |
| Portra 400 | 3.4 | 1.0 |
| Velvia 50 | 5.5 | 1.6 |

Velvia 50 is the furthest off in greens, about 4.

**The base** (`lr_base.py`): five photos and the hue target without a film. Photos left out of the fit go from 1.8 - 2.6 to
0.96 - 1.22. The target left out: 3.0, so strong colours need it in the fit.

**Lightroom facts found with the plug-in** (`research/sl-steps/lr-plugin/`):
- A plug-in can apply presets, not profiles. `make_presets.py` writes a preset that names the profile by UUID.
- A change made by a plug-in while Develop is open can get lost. `applyDevelopSnapshot` does nothing in Library. The
  plug-in works on a virtual copy and reads every setting back.
- A profile imported again with the same UUID but another table was not replaced: the export still held the old table.
  LookLab's UUID comes from the film's name and group.
- A preset without a profile needs an empty `crs:Look`, or an Adobe Color chosen before stays on.
- Lightroom's Saturation above about +40 clips on the chart in sRGB, so those values continue in a straight line.
- Lightroom's Hue + is the camera's Hue -.
