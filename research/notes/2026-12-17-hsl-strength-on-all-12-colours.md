---
date: 2026-12-17
status: camera-tested
areas: [tone-colour, looklab, menus]
branch: feature/lightroom-presets
---

## Hue, Saturation and Lightness measured on all 12 colors: one strength each, and Hue turns a pale color less
Ten RAW Data Edits of the four-saturation chart (`sl_target.py --levels`) against its no-film JPEG: Saturation +5 and
-5, Lightness +5 and -5, Hue -5, each on one half of the colors (Yellow, Orange-red, Magenta, Blue, Cyan, Green) and
then the other. `collect_patches.py levels` reads them into `research/sl-steps/data/levels.json`. `colour_model.py`
fits them together with `data/camera.json`.

- **Every color has the same strength per raw unit,** for Hue, Saturation and Lightness, in both directions. The
  colors differ only by the raw values the firmware writes (the stock Saturation amounts, `hue_tab`, `hl_lut`). The
  per-color Hue strengths fitted before were an effect of the patches' chroma.
- **Hue turns a color in proportion to its chroma, up to 0.338 (Cb / Cr), and fully above it.** Turn per raw unit at
  chroma 0.05: 0.0019 degrees, 0.15: 0.0045, 0.25: 0.0074, 0.35 and over: 0.0093. Error: 6.4 degrees RMS with one turn
  for every chroma, 1.0 with the ramp. The 12-color chart (`data/chart.json`, not used in the fit) is within 0.28
  degrees RMS.
- **Saturation:** 0.00237 a raw unit for every color, + and - (was 0.00210, pulled down by patches clipped at white).
  It does not depend on the chroma. Red at -5 goes past gray: it stops at gray.
- **Lightness:** 0.00237 of Y per raw unit and chroma, as before, now confirmed on all 12 colors and for -.
- **LookLab** (`camcolour.ts`, `preview.ts`): the Hue turn is scaled by `hueShare(chroma)`. LookLab's model against
  the camera's film JPEGs of one RAW (mean CIEDE2000): Velvia 50 1.75 → 1.19, Portra 160 0.68 → 0.39, Gold 200
  0.86 → 0.55, Portra 400 1.06 → 0.77. Lightroom profiles and slider presets follow, as they use the same model.
- **Camera bars** (`card/mkhbar.py`) read `webapp/src/data/measured_colour.json`, no copied numbers. Emulator: the five
  H / S / L bar tests pass. `static:bar-saturation` uses 0.00237 and stops at gray.
- **Lightroom by chroma** (the plug-in's 240 slider exports of the four-saturation chart, `collect_patches.py lightroom`,
  `data/lightroom_levels.json`): Lightroom's sliders depend far less on a color's chroma than the camera's Hue. Share of
  the change at the chart's colors (chroma 0.31), at chroma 0.10 / 0.21 / 0.41: Hue 0.88 / 0.95 / 1.00, Saturation
  0.88 / 0.93 / 1.09, Luminance 0.72 / 0.95 / 1.01 (the camera's Hue: 0.30 / 0.61 / 1). LookLab's Lightroom import
  scales by it (`lrShare`), and the export fits the sliders on all four strengths. A preset can't turn pale colors as
  little as the camera does: on six pale test colors it leaves 37 % of the difference, the pale orange 61 %.
- **Open:** LookLab's grade fit (`convert.ts fitLook`) goes a step at a time. With the new numbers it stops at 1.82 on
  the "bent" test grade, where 1.21 is reachable. The test now checks that curves never make the fit worse.
- **`hue_tab` (v0.42, #172) is now even:** it was made to turn every color 6 degrees a step from the per-color Hue
  strengths fitted before, which came from the target's uneven patches, so strong colors turned 6.3 to 10.0 degrees a
  step. Every color now has the same step, 860 raw (`research/hue-steps/hue_table.py`): a strong color turns 8.0
  degrees a step, 39.8 at +-5. LookLab's conversion of v0.41 Hue numbers is one ratio, 1000 / 860, and the films'
  numbers follow (`webapp/scripts/films.py`). Emulator: `hue-lightness-follows-the-look` and the bar tests pass.
  Camera (SD card build of 6b44315, with this FILMS.BIN): Hue steps, the H / S / L bars and the films look right, no
  issues.
- **Kept current:** `test_colour_model.py` fails when `measured_colour.json` is not a fresh export, or when LookLab's
  step is not the firmware's.
- **Open:** regrading the films with this model needs their references, which are not in the repo: issue #205.
