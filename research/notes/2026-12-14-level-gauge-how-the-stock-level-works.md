---
date: 2026-12-14
status: emulator
areas: [screen-info]
branch: feature/level-gauge
issues: [167]
---

## Level gauge (#167): how the stock level works, and the owner's wish (emulator + analysis, nothing on the camera)
Owner's wish (2026-12-14, after a sheet of rough sketches): the stock level "sucks", wanted "something simpler. Maybe
something similar to how fuji film camera do the level": **a horizon line** across the picture that tilts with the
camera and turns green when level. Shown where the stock level is now (its own INFO screen, the Level Gauge tick of an
Information display), the same on the rear screen and in the viewfinder. Nothing built yet.

### The sensor side (om-emu's own reading, `docs/hle-gaps/4.7.md` 4.7.3 of om-emu 88e6502, checked here on E147)
- An accelerometer (WHO_AM_I 0x70, by ST's map an LSM6DSV: inference) is read by ACC_MAIN every 30 ms on E147 into a
  sample cache; a temperature / factory / Level Adjust correction gives the corrected cache.
- PER_SLOPE (E147 init 0x5005c730, task 0x5005c79b in om-emu's id space; run time = id + 0x10021020 there) turns each
  sample into angles (asin by table, 0.05 degree near level) and the **getter 0x5005c57f** (run time 0x6007d59f) fills
  a record: +2 roll x 10 (short, 0.1 degree), +6 pitch x 10, +4 / +8 validity, +10 the orientation (0 landscape, 1 / 3
  portrait, 2 upside down, 4 / 5 facing up / down). The pitch is the z angle divided by 3 in landscape (om-emu: "why a
  third is not read"); what the pitch reading means physically needs the camera.
- om-emu E147, `tilt:roll=R,pitch=P` token: the getter is called from 0x60405215 (return address; mdr 0x60450931) about
  twice per redraw of the shooting screen. That is the one place every level drawing reads its angles from.

### The drawing side (om-emu, stock 1.1, `session_ed1.mjs` `draw:` token)
- Information 2 (om-emu's default cycle) shows the level; it is GUI variable 60 (+0) of the shooting-screen updater
  (`2026-11-14-shooting-screen-info-how-it-is-drawn-and.md`), per Information display through the stock Level Gauge
  ticks (Custom menu, 4. Information, Camera Info Settings / EVF Camera Info Settings; also "EVF Level Gauge").
- **It is two whole pictures, not lines:** the roll arc is one bitmap at x 376, y 402, 147 x 52 (rear screen), the
  pitch bar one bitmap at x 586, y 233, 32 x 133, both format 11 (the camera's picture streams), each drawn a second
  time through a colour table (LUT) for the green "level" state. No GPI line or rectangle calls on this screen
  (trace of GPI_DRAW_OSD_LINE / _RECTANGLE / RECT / BITMAP / COPY entry points in id space: no hits; the GUI's own
  bitmap path draws it).
- Look (om-emu pixels): 21 ticks on the arc, one per degree, lit from the middle to the current roll; all green within
  about +-0.5 degree (green at roll 0.3, one white tick from 0.6); the end ticks plus an orange mark past about 10
  degrees. The bar: 17 ticks, lit from the middle, green within about +-0.5 degree of the getter's pitch.
- Viewfinder (`--device evf`, 1024 x 768): the same arc and bar, smaller relative to the frame.

### What a Fuji-style horizon line needs (analysis)
- **Angles:** free: read the getter's record as the stock GUI does (one call, or hook where the GUI reads it).
- **Drawing a tilted line:** our framing lines and Border use the grid's line slots, which are horizontal / vertical
  only. Two ways for a tilted line:
  1. **Build the picture at run time:** when the roll changes, our code writes a format-11 stream of a thin line at
     that angle into a RAM buffer, and the stock gauge's bitmap draw is pointed at it (bigger box, centred on the
     frame). The stream format is known (crop.py / gridlines.py make type-11 streams for the framing-line icons); a
     run-time encoder for one line is small code. Green when level = the stock LUT pass or a second colour.
  2. **Pre-made pictures**, one per 0.5 degree in +-10: about 41 pictures of a 600-px line, roughly 20-40 KB:
     needs section 6 / section 4 space, simpler code.
- **Where:** the code block in GUIDES.BIN (cap 16448 B) or the section 6 extension; .ext13 has 128 B left.
- **Camera-only:** the real sensor's noise and how jumpy the line looks, the pitch meaning, the viewfinder look,
  speed of the redraw, Level Adjust's effect on our line.
- Next: find the gauge sub-panel's draw code (the code that picks the arc picture from the roll) for the hook.
