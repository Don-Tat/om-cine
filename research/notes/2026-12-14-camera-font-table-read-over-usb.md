---
date: 2026-12-14
status: camera-tested
areas: [menus]
issues: [159]
---

## The camera's font table read over USB: one font, size 62 (camera-tested)
- Read on the OM-3 over USB (MTP, `research/tools/adj-probe/Om3Usb.exe read`, read-only), stock 1.1 font code, English
  menus.
- The lookup 0x610f55f8: `table[language]` with the table at 0x603794ec, then + 74 x id (`mulu 74`).
- 0x603794ec on the camera: only language 0 is set, 0xa5170c8c. Languages 1..15 are 0.
- 0xa5170c8c, 5 records of 74 B (ids 0..4), then 0xff fill. Only id 1 is filled: name (UTF-16)
  "OlympusLanguage_enutft", +64 0, +66 size 0x3e (62), +67 / +68 scales 1, the rest 0. Ids 0, 2, 3, 4 are all zeros.
- This confirms on the camera what om-emu showed (`2026-12-13-row-page-titles-in-camera-font.md`): one font at one size.
  `docs/DESIGN.md` A2 "Only font 1 exists" can move from emulator only to camera-tested.
- The bolder, bigger titles of camera-titles-3 were therefore not a second font. The likely cause is the gc's draw
  mode, which rowtitle.s now sets to 2 with 0x610f4647 (analysis).
- The set-font routine 0x610f459d -> 0x610f45ae reads the record at every call. It reads +66 twice as width and
  height (u16), +67 / +68 as scales, +69 and +71..+73 as bytes, and +70 bits 1 / 2 as two flags. Then it calls the font
  engine through pointers at 0x6036f74c / 0x6036f758 / 0x6036f778.
- Camera test (RAM only, `put1` in a temp copy of Om3Usb): +66 at 0xa5170d18 set 0x3e -> 0x28 (62 -> 40), read back
  0x28. With the camera still on, the MENU pages, the camera's Picture Mode pages and our Halation / Film Grain titles
  all looked unchanged. Our titles call the set-font routine before every DrawText, so the engine ignores the size
  or caches the font by name. That matches om-emu, where a smaller +66 also changed nothing.
- Not known: whether the engine caches by name, whether a font of another name or a size set at start-up would draw
  smaller, and what the flags at +70 do. Small text stays pictures for now.
