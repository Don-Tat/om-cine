---
date: 2026-12-17
status: analysis
areas: [tone-colour, tooling]
branch: feature/lightroom-presets
---

## A model that calculates what the camera's and Lightroom's colour sliders do
`research/sl-steps/colour_model.py`, from measured patch colours in `data/`. It needs no photos. LookLab reads its
`export` (`webapp/src/data/measured_colour.json`). Files and steps: `research/sl-steps/README.md`.

- Error (`check`): Hue 0.72 degrees RMS on the 12-colour chart copies, which are not in the fit (4.3 at worst). On the
  fitted copies: Hue 1.8 degrees, Saturation 0.03, Lightness 0.5 L* points.
- Measured on the camera: Hue + on all 12 colours; Hue -, Saturation + and Lightness + on Yellow, Magenta and Cyan. The
  other colours take the same strength per raw unit. Saturation - agrees with the photos of 2026-11-11. Lightness - is
  assumed.
- Assumed: overlapping colours add up, Lightroom's bands add up, straight lines between the 12 chart colours.
- `data/*.json` keeps the raw values the photos were taken with. A test fails as a reminder if `hue_tab` changes.

**What the camera's sliders do that a user would not expect** (calculated unless it says photo):
- Red acts on pinkish reds, Orange-red on true reds. Red +5 turned screen hue 330 by -31 degrees (photo).
- Strength at +-5 is uneven at each colour's strongest point (target 30 degrees): Blue 26 / 23, Green 36 / 35, Orange-red
  32 / 43, Red 41 / 44, Green-cyan 43 / 43.
- Neighbouring hues can swap order when one slider is strong and its neighbours are 0, which can band a smooth gradient.
  The largest steps without it, + / -: Yellow 5 / 1, Orange 5 / 4, Orange-red 2 / 3, Red 1 / 1, Magenta 5 / 2,
  Violet 5 / 5, Blue 3 / 5, Blue-cyan 2 / 2, Cyan 5 / 2, Green-cyan 4 / 4, Green 5 / 5, Yellow-green 1 / 5.
- Light's first two steps are half size: 25, 50, 100, 150, 200 raw for steps 1 to 5.
- Hue can change brightness: Cyan Hue -5 made bright patches up to about 11 L* darker (photo). Y stays the same.
