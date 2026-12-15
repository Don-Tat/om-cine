---
date: 2026-12-14
status: emulator
areas: [split-tone, tone-colour, menus]
branch: feature/hsl-bars
---

## Viewfinder layout fixed, and a dimmed wheel on Split toning's Balance step (emulator only, camera test pending)
- Camera, viewfinder Style 3: the gradients, the curve line and the Color Mix dots sat right of their places, and the
  H/S/L and Split Tone hints ran into the left column. The viewfinder's GUI is 800 wide (rear 900): positions written
  for the rear screen are now chosen by the display drawn (`DISP_DEVS`, 0xa32da62c, bit 1). Gradients 50 px left
  (hvbars.s `hv_view`), graph box 80 px left (rgbcurves.inc `CV_XY`; this one predates the gradient bars), hints
  keep the rear screen's x (rowtitle.s `RT_EVF_DX`). Styles 1 and 2: not verifiable in om-emu.
- Camera: on Balance the gradients went with the wheel (they are painted at the end of command 13's renderer, which
  Balance asked nothing of). Now Balance asks for the wheel too, and om-emu shows the UPDATE (command 13) on each
  INFO and Balance dial step.
- The wheel renderer (0x61050bc3, CPU 1): the background is sprite 350 (312 x 312), drawn by the call at 0x61050dbf;
  the colors' shape, the 12 dots (sprites 351..374) and the lines (375) all come after. Hook at 0x61050dcf (`hv_bg`):
  on Balance it multiplies the surface's alpha by 0.4 (`VG_BLEND_DST_IN`) and jumps to the epilogue 0x61051122.
- A `.set` absolute as a `jmp` target assembled as a PC-relative offset (jump to 0xc200b54c). Targets in the firmware
  go in `editor.ld`.
- Not run by om-emu: the renderer on CPU 1, so the dimmed wheel and the gradients are camera-only.
