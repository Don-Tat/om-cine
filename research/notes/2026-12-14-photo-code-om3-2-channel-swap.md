---
date: 2026-12-14
status: emulator
areas: [looklab]
branch: feature/photo-code-4
---

## Photo code om3.2 gains Channel Swap: 64 characters (emulator only, camera test pending)

Owner, 2026-12-14: "start a new session on updating our om3.2 code"; asked whether to extend om3.2 or make a new
version: "Extend om3.2". Earlier entry: `2026-11-24-photo-code-om3-2.md`.

**What was out of date on main 8abc7a4 (read of the code, analysis).** The 60-character code carries the 64 record
values, the curves slot's 24 values and the grain byte. Channel Swap (v0.41; five black and white choices since #158)
lives in the curves record's flags byte (`cv_ram` live[k] +24, bits 3..5: 0..5, or 6 = black and white, bit 7 = flags
set) and, for black and white, the filter 0..4 in the slot's +1; `ex_cd1` did not read the flags, so the row was not
in the code. LookLab's `photoCodeOf` / `lookFromPhotoCode` and the developer kit did not know it either. Film ISO
(`FILMISO.BIN`) is not in the code and stays out: it is not a Picture Mode row (the owner was asked; no answer yet).
The #152 reorder (Tone Curve row, Corrections row, WB Compensation after Channel Swap) moved rows only: their values
are where they were (the record's bytes 49 / 50 / 43 and the camera's own Shading through `pf_capto`'s getter).
One side effect seen: with a B&W choice the code's spare curve value 1 (red) is the filter number, as the slot keeps
it; every reader already skips that value.

**The change.** The code grows by one group: `om3.2.` + 64 characters = 48 bytes. Byte 45 = the row's value 0..10
(0 Off, 1 R-G, 2 G-B, 3 R-B, 4 GBR, 5 BRG, 6 B&W, 7 Yellow, 8 Orange, 9 Red, 10 Green), bytes 46 / 47 spare (0).
- Firmware `ex_cd1` (`firmware/src/editor.s`, .ext12): as set, `sw_of` on live[k] +24; as built, `ck_bi[j]` +25;
  6 gets `sw_flt` of the slot's +1 added. `ex_nb` already had 48 bytes; `ex_code` 68 -> 72; the base64 loop 15 -> 16
  groups. .ext12 129,896 -> 129,928 of 131,072 (+32 B). No new hook, no new patch site. The UserComment keeps its
  117 characters (66 -> 70 used).
- `firmware/photocode.py` (`encode2(swap=)`, `extras()['swap']`, `SWAPS`), LookLab (`photoCodeOf`,
  `lookFromPhotoCode`: `Look.swap`), the developer kit (`channelSwap`, `blackAndWhite`, `CHANNEL_SWAPS`, four
  examples written by the firmware in om-emu), `docs/PHOTO_CODE.md`.
- Readers of the 60-character code (v0.41's LookLab, the kit as released) accept the longer code and read what they
  know; a 60-character code reads as Channel Swap Off.

**Checks (om-emu 88e6502).** New test `photo-code-om32-carries-channel-swap`: `ex_fill` on a scratch EXIF block, ten
cases (as set: Off, flags not set, R-B, BRG, B&W, B&W Red, B&W Green; as built: Off, G-B, B&W Yellow): byte 45 right,
46 / 47 zero, the 64 values unchanged. `photo-code-om32-carries-every-picture-mode-row` now asks for 64 characters.
Results of the full suite and LookLab / kit tests: the branch's commit message.

**Camera-only, left to do:** a photo on a swapped film and on a B&W film read back in LookLab; shooting feels as
before (the fill runs once per photo; the added work is a few instructions).
