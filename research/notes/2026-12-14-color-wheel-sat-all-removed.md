---
date: 2026-12-14
status: emulator
areas: [menus, tone-colour]
branch: feature/hsl-gradient-bars
---

## Color wheel: "Sat. All" removed (emulator only, camera test pending)
- The front dial steps over all colours (cursor 2197 + k = 255) on Saturation too (editor.s EDLR).
- Its guide "Sat. All [INFO]" could no longer appear, so it is gone: the picture (fl_sagd), its copy in the heap block
  and the SDESC swap in gd_s0 / gd_sel. `mkguides.build` lost its `key=None` form.
- A wheel left on all colours by an older build still opens that way, with the camera's own "Color Select [INFO]"
  guide. One front dial step or INFO leaves it (checked in om-emu: old build, then new build, settings carried).
