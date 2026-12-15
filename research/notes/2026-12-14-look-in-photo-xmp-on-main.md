---
date: 2026-12-14
status: emulator
areas: [looklab, code-space]
branch: feature/photo-xmp
issues: [115]
---

## The look in the photo's XMP, ported to main (emulator only, camera test pending)

iancw's proposal #115 and his branch `feature/look-in-photo-xmp-v2` (his fork, 4f4d3fc, on v0.40.3), itself built on
our `feature/look-in-photo-xmp` of 2026-11-10, merged into `feature/photo-xmp` from main 8abc7a4 with his commits as he
wrote them. His own notes (they were in `research/NOTES.md` on his branch, now retired) in short:

- The camera already writes a 2301-byte XMP packet into every JPEG: `xmp:Rating` only, then blank padding. The JPEG
  XMP writer (entry 0x60455cfa, `call 0x60455cfa,[d2],8`, a1 = where the APP1 segment goes) writes FF E1, the length,
  the 29-byte `http://ns.adobe.com/xap/1.0/` header and then copies the packet 0x62a982e6 with the ROM memcpy
  (0x50002909, 2301 bytes, at 0x60455d32) to d2, and returns d2 + 2301 (0x60455d39: `mov 2301,a0; add d2,a0`;
  0x60455d3e `ret [d2],8`).
- The in-camera rating edit (helper 0x604580c2) finds `xmp:Rating="` by search and changes one digit, so our text
  must come after the Rating's closing quote and keep the packet's length and framing.
- Shot-time values: the effective COLOR k (getter 63153), its record through `pf_capto`, the film WB (+59..+62) from
  `ex_rec` when `ex_rk` is this COLOR (the half-press record the photo code uses), the film number 5k + v and its name
  from the loaded LOOKS image (+1312), as `fl_film` does.
- His camera results (his OM-3, build `xmp11` on v0.40.3, 2026-11-26): JPEGs on COLOR 1 with film 2, COLOR 2 with film 8
  and COLOR 3 with FILM 12 (Halation 5, Tone Balance 1, split toning) carry all fields right, also Custom WB 7000 K;
  COLOR on its own settings Film 0 and no Look; Natural / Monochrome none; every ORF none. exiftool reads them with
  `docs/caduceus-xmp.config`; LookLab loads them. Not seen: photo apps keeping the fields.

What changed on main:
- **One hook, after the copy.** His build wrote the camera's packet before the copy (hook at 0x60455cfa) and put the
  stock text back after it (second hook at 0x60455d39), because that packet is also copied for other files (a RAW's).
  Here only `.hook_xmp` 0x60455d39 stays: `xm_g` (.ext1, SEC_READY gate, 26 B) -> `s_xmp` (.ext11) -> block +160
  `xb_xmp` with a0 = d2, the copy in the JPEG. The camera's packet is never written. His two gates needed 52 B of
  .ext1, which has 48 B left. a1 and d0 are changed at the hook, as in his camera-tested second hook (a0 is the
  writer's return value and is set as stock; a1 is not live after it).
- **Space.** GUIDES.BIN 14836 -> 16296 B (cap 16448: 152 B left). The built-in files (GUIDES, LABELS, TONES) sit
  from .ext12's end to .ext13's start and no longer fit, so .ext13 / .ext14 / .ext15 start 4 KiB later
  (0x60f84000 / 0x60f98000 / 0x60f9c000); .ext15's end, section 6's loaded end 0x60fbd000, is unchanged, so the
  start-up copy (#124) is the same length. .ext15 has about 18 KB left after it.
- **Fields.** His v1 list (about 30 fields from the 64-byte record). `Art` (+48) is the Border since v0.40: renamed
  `Border`, −5..5; Blacks / Whites −7..7. Not written: what om3.2 adds (curves, colour mix, grain strength and size)
  and the Channel Swap / black and white choice. Adding them needs code outside the GUIDES block (no room in it).
- **LookLab:** no separate button: Open takes a camera JPEG as before (photo code first), and one with no photo code
  loads from its `cad:` fields.

Emulator (om-emu 88e6502): `look-in-photo-formatter-matches-the-contract` passes (the 6 golden records and 3 refusals);
`look-in-photo-hook-writes-the-look` passes (film, own settings, awkward name, film WB from the half-press record and
from the slot, gate closed; the camera's packet unchanged in every case) and fails on main 621471e's build (`--without`:
caught). The real writer cannot run in om-emu (ROM memcpy missing). LookLab: 246 tests pass.
Full suite on 342d6f1 (build ~/om3-work/xmp/b2): 397 pass, 0 known, 0 FAIL, the 8 static checks included
(`static:hook-list` with `hook_xmp` 0x60455d39 in hooks.json, `static:section-order` with the gate). SD card build
(`build_sd.py --body v41.s`): loader 822767b8 and CORE.BIN b8d758b8 as in the camera now, only CADUCEUS.BIN new;
`sdcard41_test.py` 10 pass, 0 FAIL.

Camera-only, still open: the hook on the real writer (no freeze or restart while saving; bursts; RAW+JPEG), the fields
in the JPEG and none in the ORF, the curves page and Halation Radius after the 4 KiB move of .ext13..15 (code moved,
work areas not), start-ups, and the SD card build (the hook goes through its patch list like the others).
