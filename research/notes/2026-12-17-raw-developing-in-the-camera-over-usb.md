---
date: 2026-12-17
status: camera-tested
areas: [tooling, tone-colour]
branch: feature/lightroom-presets
---

## Developing a RAW in the camera over USB with OM Workspace works, but skips our Hue
Goal: replace the hand-made RAW Data Edit copies of a hue / saturation / lightness sweep with a script.

- OM Workspace has "USB RAW Data Edit". OM's OM-3 manual documents it: the camera develops the RAW while plugged in
  with the USB setting RAW/Control, and the output is JPEG. That setting is the firmware's `pcapl` mode (kind 11).
- The commands are the vendor opcodes 0x94cd..0x94db that the camera lists in that mode. Their handler is 0x618da34a,
  with a jump table at 0x61997300. OM Workspace's `OlyCameraLib.dll` names the steps. Its table pairs each opcode with
  the id that follows it (checked on close, which also appears as the plain number 0x94cf):

| Opcode | Step (name in the library) |
|---|---|
| 0x94cf | close |
| 0x94d0 | power off the camera: do not send |
| 0x94d1 | develop function info |
| 0x94d2 | open |
| 0x94d3 | file info: kind, object handle of a RAW on the card |
| 0x94d4 | file info: kind, size of a RAW the computer will send |
| 0x94d5 | send a piece of the RAW |
| 0x94d6 | get the Bayer information |
| 0x94d7 | send the register block |
| 0x94d8 | execute |

- Names are from the library, the arguments of 0x94d3 / 0x94d4 from the handler. The other arguments, the result
  download and the layout of the register block are not traced.
- The library has two modes, RAW_EDIT (settings as camera properties) and RAW_DEVELOP (the register block). Which one
  the OM-3 and OM Workspace use is not known.
- Our hue needs no menu. `hl_pp` (`firmware/src/editor.s`) reads the COLOR slot's 12 hue and 12 lightness values from
  RAM each time the colour table is built, so a setting can be changed by writing bytes there.
- **Camera result:** our Hue has no effect there. With COLOR 1 at Magenta Hue +5, OM Workspace's USB RAW Processing of a
  fine-target RAW (CC170205) matched the RAW's own preview within 0.9 degrees on all 96 patches (TIFF and JPEG). The same
  setting turned magenta 26 degrees in the menu's RAW Data Edit.
- So the computer most likely sends finished processing settings. `OlyPoplar.dll` builds a register block with the 12
  colour areas' fields in its name list. Changing that block could set Hue directly. Its layout is not traced.
- **Open:** the debug shell answers in MTP mode, and is refused in RAW/Control. 0x618ce576 refuses kind 11
  (compare at 0x618ce583), and 0x618ce7f9 picks the opcode list that leaves out 0x9034 unless the kind is 4. Changing
  both in RAM from MTP mode would be a first write to running code. Without it, each setting needs a change of USB mode.
- A script that does this is still a lead, not a working method.
