# Caduceus for OM-3 v0.41.1

**The Fn lever's Drive and Subject Detection, kept for each custom mode
([#144](https://github.com/androidfanman/caduceus-om3/issues/144)).** v0.41 plus this one change, camera-tested
(2026-12-12).

**New since v0.41**
- **The Fn lever per custom mode** ([#144](https://github.com/androidfanman/caduceus-om3/issues/144), reported by
  ThunderBearCN): the Drive and Subject Detection each Fn lever position keeps (#31) are now kept for each mode, as the
  films already are: P / A / S / M / B share one set, and C1 to C5 have one each. A custom mode follows its Save
  Settings (Hold keeps lever changes made in it; Reset forgets them when you leave the mode), and Assign / Recall copy
  the lever's settings with the rest.

**Different from v0.41**
- A Drive or Subject Detection set on a lever position in one mode no longer shows in the other modes.
- After the update every mode starts with the one shared set v0.41 had, so nothing changes until you set something new.

**Also new: the SD card release.** The same v0.41.1 comes as a second release, "v0.41.1, SD card release": only a
small loader is flashed into the official firmware, and Caduceus itself is read from the card at each switch-on (about
a second and a half later; without the card the camera runs as stock). Pick whichever you prefer:
see its release page and the [install guide](../../docs/INSTALL.md#install-the-sd-card-build).

**Firmware Version screen:** shows "Caduceus : 0.41.1".

**Make it and copy it:** download this version's install zip, run the launcher and press Return (or
`python3 firmware/patch.py --release v0.41.1`). Copy `DCOLYMP` and `OM3MOD` to the top of the card and flash it (hold
OK, then switch the camera on; it can take up to about five minutes). **Updating from v0.41 with your own films on the
card:** the launcher asks before replacing them (Enter keeps yours); copying by hand, copy only `DCOLYMP` and
`OM3MOD/CODE.BIN` (this version's `CODE.BIN` goes with this firmware). Your films, changes, custom modes and settings
stay in the camera.

Going back: make v0.41 and copy its `DCOLYMP` and `CODE.BIN`.

If something looks wrong, please open an issue with a [debug log](../../debug-log/README.md).
