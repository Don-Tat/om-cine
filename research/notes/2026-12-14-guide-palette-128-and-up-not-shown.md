---
date: 2026-12-14
status: camera-tested
areas: [tone-colour]
branch: feature/hsl-swatches
---

## The guide plane shows palette entries 0..127 only: an index of 128 or more wraps to index & 0x7f (camera, USB probe)
- **Question:** the H / S / L bar has 13 free palette entries (108..120, `2026-11-22-the-h-s-l-bar-round-3-h3-solid-colours-400-x.md`).
  One swatch per step (11 per slider) needs about 31 colours. Entries 128..255 of palette 62 are 0x01010101 in the
  table, and om-emu dropped them, but whether the camera's hardware shows them was not known.
- **Probe (RAM only, over USB with the factory shell, `research/tools/adj-probe/Om3Usb.cs` plus a checked `put1` /
  `put4`):** build main 621471e (v0.41.1) running. Three writes, each checked against its expected old value first:
  palette 62's entry 130 (0x614a69f8) 0x01010101 -> 0xffff00ff (magenta); hb_spal's `mov 13,d1` before gpi_setpal
  (0x60fb6c36) 13 -> 33, so GPISetPalette loads entries 108..140 from the table; bar_cmap's 108 (0x60facb51) -> 130,
  so the swatch, S's end and L's middle draw with index 130.
- **Camera result:** those parts flashed between light blue and black or clear. Light blue is palette 62's entry 2
  (0xff5fb0ff) = 130 & 0x7f, and no magenta showed. So the OSD plane takes 7 bits of index, as om-emu's kind-2 VSC
  model (`mask: 0x7F`). The flashing is most likely the load past 128 writing the low entries of a bank. Power-off
  reverts all of it.
- **Before that:** reading the VSC channel 1 registers (0x9bb8c400) over USB made the camera drop off USB. A power
  cycle brought it back. Channel 2's palette area (0x9bb94400, 0x1800 B) read as 0x00808000 everywhere while the USB
  screen was up. Do not read the VSC's registers over USB again.
- **So:** 13 free entries is the limit on the guide plane. More colours than that need dithering between entries.
