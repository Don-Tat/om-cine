---
date: 2026-12-14
status: emulator
areas: [tone-colour]
branch: feature/hsl-swatches
---

## The firmware's whole OpenVG function table, and the H / S / L and Split toning bars painted as gradients (emulator only, camera test pending)
- **The name / address table** at 0x603a2510 holds 103 {name, address} pairs (main firmware; strings 0x617e....): all of
  OpenVG 1.1, VGU and the vendor's DMP extensions. The addresses are `calls` entries (movm, then add -N,sp); a direct
  `call` enters 5 bytes on, with the frame `[regs], 4 x regs + N`. Arguments: whole numbers in d0, d1, pointers and floats
  in a0, a1, then what is left in the free registers of the other kind, then the stack: vgSetParameterfv(paint, type,
  count, values) is d0 paint, d1 type, a0 values, a1 count (the stock call at 0x61051724). Read from the decoded firmware: string pointer - 0x60021020 = file offset.
- **New in editor.ld:** vg_setpi = vgSetParameteri + 5 (0x617b4425, [d2,d3,a2],28), vg_setpfv = vgSetParameterfv + 5
  (0x617b44c7, [d2,d3,a2,a3],32). With them a paint becomes a linear gradient: VG_PAINT_TYPE 0x1a00 = 0x1b01,
  VG_PAINT_LINEAR_GRADIENT 0x1a04 (x0, y0, x1, y1), VG_PAINT_COLOR_RAMP_STOPS 0x1a03 (5 floats a stop).
- **The table:** vgGetError 0x617b413c, vgFlush 0x617b4157, vgFinish 0x617b4180, vgSetf 0x617b4272, vgSeti 0x617b428e, vgSetfv 0x617b42aa, vgSetiv 0x617b42cc, vgGetf 0x617b42ed, vgGeti 0x617b430a, vgGetVectorSize 0x617b4327, vgGetfv 0x617b4344, vgGetiv 0x617b4362, vgSetParameterf 0x617b4380, vgSetParameteri 0x617b4420, vgSetParameterfv 0x617b44c2, vgSetParameteriv 0x617b4568, vgGetParameterf 0x617b4609, vgGetParameteri 0x617b46ac, vgGetParameterVectorSize 0x617b4752, vgGetParameterfv 0x617b47d7, vgGetParameteriv 0x617b487d, vgLoadIdentity 0x617b41b0, vgLoadMatrix 0x617b41c4, vgGetMatrix 0x617b41dc, vgMultMatrix 0x617b41f4, vgTranslate 0x617b420c, vgScale 0x617b4226, vgShear 0x617b4240, vgRotate 0x617b425a, vgMask 0x617b50d6, vgRenderToMask 0x617b5124, vgCreateMaskLayer 0x617b5186, vgDestroyMaskLayer 0x617b51b5, vgFillMaskLayer 0x617b51cf, vgCopyMask 0x617b51f8, vgClear 0x617b491e, vgCreatePath 0x617b4958, vgClearPath 0x617b498a, vgDestroyPath 0x617b49a6, vgRemovePathCapabilities 0x617b49ca, vgGetPathCapabilities 0x617b49e6, vgAppendPath 0x617b4a03, vgAppendPathData 0x617b4a29, vgModifyPathCoords 0x617b4a56, vgTransformPath 0x617b4a84, vgInterpolatePath 0x617b4aa8, vgPathLength 0x617b4adb, vgPointAlongPath 0x617b4b03, vgPathBounds 0x617b4b34, vgPathTransformedBounds 0x617b4b5a, vgDrawPath 0x617b4b80, vgCreatePaint 0x617b4bb6, vgDestroyPaint 0x617b4bd1, vgSetPaint 0x617b4beb, vgGetPaint 0x617b4c07, vgSetColor 0x617b4c24, vgGetColor 0x617b4c40, vgPaintPattern 0x617b4c5d, vgCreateImage 0x617b4c79, vgDestroyImage 0x617b4cac, vgClearImage 0x617b4cd0, vgImageSubData 0x617b4cf5, vgGetImageSubData 0x617b4d26, vgChildImage 0x617b4d57, vgGetParent 0x617b4d81, vgCopyImage 0x617b4d9e, vgDrawImage 0x617b4de0, vgSetPixels 0x617b4e16, vgWritePixels 0x617b4e5c, vgGetPixels 0x617b4ef6, vgReadPixels 0x617b4f43, vgCopyPixels 0x617b4ea2, vgCreateFont 0x617b5231, vgDestroyFont 0x617b524e, vgSetGlyphToPath 0x617b5268, vgSetGlyphToImage 0x617b5291, vgClearGlyph 0x617b52b6, vgDrawGlyph 0x617b52d2, vgDrawGlyphs 0x617b5312, vgColorMatrix 0x617b4f8c, vgConvolve 0x617b4faa, vgSeparableConvolve 0x617b4fe3, vgGaussianBlur 0x617b5020, vgLookup 0x617b5045, vgLookupSingle 0x617b5076, vgHardwareQuery 0x617b509f, vgGetString 0x617b50be, vguLine 0x617b3417, vguPolygon 0x617b3451, vguRect 0x617b3487, vguRoundRect 0x617b34c1, vguEllipse 0x617b3503, vguArc 0x617b353d, vguComputeWarpQuadToSquare 0x617b3b40, vguComputeWarpSquareToQuad 0x617b3bb4, vguComputeWarpQuadToQuad 0x617b3df7, vgDrawSubImageDMP 0x617b53bf, vgDrawSubImagesDMP 0x617b5403, vgMultiDrawImageDMP 0x617b544a, vgDrawPathDataDMP 0x617b5485, vgDrawPathDataArraysDMP 0x617b54d4, vgCreatePathDataDMP 0x617b5555, vgCreateImageStandardDataDMP 0x617b5527.
- **The bars (feature/hsl-swatches):** the guide picture leaves a window over each slider (index 127, see-through:
  emulator, the window read the live view's black). hvbars.s paints them on Picture Mode's view at the end of command
  13's renderer (hook 0x61050bbb, stock `call 0x610502fc,[],16`, the frame swap; the renderer clears the surface and sets
  its own state at each frame's start, 0x61050b66.., and never turns on scissoring, masking or a colour transform):
  each slider a linear gradient with each step's colour at its band's middle. H / S / L from LookLab's camera model
  (card/mkhbar.py); Split toning as Lightroom shows it (grey to the Shadows tint, Shadows tint to Highlights tint, grey
  to the Highlights tint), because the modelled toned greys were too muted to tell the colour.
- **The swatch stays a palette entry** (108, hv_sw): om-emu (WATCH on hv_split and the C3D UPDATE send 0x604331b9):
  INFO on the Split toning row, and the dial on its Balance page, send the view no UPDATE, so a swatch painted there
  would keep the last page's colour. Every other step (dial, INFO and row moves on the colour wheel row; the dial on
  Split toning's tint pages) publishes first, then sends the UPDATE.
- **Publishing:** CPU 0 writes the stops into the array not published (hv_sa / hv_sb, double buffered), then publishes
  through the uncached alias: the array, the stream buffer (GDESC's), the kind. CPU 1 paints only when GDESC shows that
  buffer. om-emu checks hv_buf (emu_test HV_HSL / HV_ST / HV_OFF), but it does not run CPU 1: the painting is
  camera-only.
- **Open (camera):** the surface's mapping to the rear screen and viewfinder (taken as rear-screen pixels 1:1, picture
  at 55, 509), and whether CPU 1 runs code from .ext15 (Film Rolls' CPU 1 code runs from the heap).
