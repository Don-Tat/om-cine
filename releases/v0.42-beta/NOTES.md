# Caduceus for OM-3 v0.42-beta (test version)

**Picture Mode's new pages in the camera's own look, Picture Mode on a button, black and white films, and the look
in each photo.** A test version (a GitHub pre-release): v0.41.1 stays the current version. Everything merged since
v0.41.1, camera-tested on an OM-3 (2026-12-15) as both builds, flashed and SD card.

**New**
- **Picture Mode reordered, with new pages** ([#152](https://github.com/androidfanman/caduceus-om3/pull/152), by
  crombach): one Tone Curve row (Tone, Red, Green and Blue on one page; INFO steps through them), a Color Mix page,
  and Halation, Film Grain, Corrections (Vignette Correction and Noise Filter) and Glow / Clarity each on one page with
  all their values. WB Compensation comes after Channel Swap; Shading is the camera's own row again.
- **In the camera's own look** ([#163](https://github.com/androidfanman/caduceus-om3/pull/163),
  [#169](https://github.com/androidfanman/caduceus-om3/pull/169) by crombach,
  [#175](https://github.com/androidfanman/caduceus-om3/issues/175)): the camera's grey band behind the rows, titles and
  values in the camera's font, the camera's knob and dial signs. The H/S/L and Split Tone bars end before the
  camera's Reset hint.
- **Picture Mode on a button** ([#137](https://github.com/androidfanman/caduceus-om3/issues/137)): Picture Mode is a
  new choice in every stills Button Function list (after Off and Dial Swap). One press opens the Picture Mode screen.
- **Black and white films** ([#158](https://github.com/androidfanman/caduceus-om3/pull/158)): five more Channel Swap
  choices after BRG: B&W, B&W Yellow, Orange, Red and Green (the camera's Monochrome filters). Halation and Film Grain
  stay grey on them, and the film's Color Mix acts as a colour filter. The photo code om3.2 carries them
  ([#170](https://github.com/androidfanman/caduceus-om3/pull/170)).
- **The look in each photo** ([#115](https://github.com/androidfanman/caduceus-om3/issues/115), iancw's work): every
  JPEG shot on COLOR 1–4 carries its look as readable fields in the photo's XMP. LookLab's Open… reads them back.
- **The level gauge as a horizon line** ([#167](https://github.com/androidfanman/caduceus-om3/issues/167)): the level
  screen shows one line that turns with the camera and moves up and down with its forward tilt, in the level and
  tilted colours, with a "Level Line Shows" choice.

**Fixes**
- Custom modes saved on stock firmware keep the films' settings at power-on and their WB at a dial turn
  ([#173](https://github.com/androidfanman/caduceus-om3/issues/173),
  [#174](https://github.com/androidfanman/caduceus-om3/issues/174)).
- No false '*' on a film in the Picture Mode list after its mix or curves were changed and set back
  ([#161](https://github.com/androidfanman/caduceus-om3/pull/161)).
- SD card build: the ▲ and ◀ Button Function lists no longer open blank.

**Different from v0.41.1**
- The Picture Mode rows are in a new order and look different (see above).
- The level screen is a horizon line instead of the camera's arc and bar.
- In a custom mode saved on stock firmware, a film uses its own WB, not the one saved in the mode.

**One release, both builds.** This release holds the usual flashed build and the SD card build (only a small loader is
flashed; Caduceus is read from the card at each switch-on, about a second and a half later). The launcher asks which
you want.

**Firmware Version screen:** shows "Caduceus : 0.42-t2" (the name of the build that was camera-tested).

**Make it and copy it:** download this version's install zip, run the launcher, choose the build and press Return (or
`python3 firmware/patch.py --release v0.42-beta`, with `--sd` for the SD card build). Copy `DCOLYMP` and `OM3MOD` to
the top of the card and flash it (hold OK, then switch the camera on). **Updating with your own films on the card:**
the launcher asks before replacing them (Enter keeps yours); copying by hand, copy `DCOLYMP` and `OM3MOD/CODE.BIN`, and
for the SD card build also `OM3MOD/CORE.BIN`, `CADUCEUS.BIN` and `SDFULL.BIN`. Your films, changes, custom modes and
settings stay in the camera. After flashing, delete `DCOLYMP/E1479999.BIN` from the card.

Going back: make v0.41.1 (or v0.41.1-sd) and copy its `DCOLYMP` and card files.

If something looks wrong, please open an issue with a [debug log](../../debug-log/README.md).
