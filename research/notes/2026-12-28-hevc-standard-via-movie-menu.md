---
date: 2026-12-28
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## One range-table byte keeps standard Picture Mode available with H.265

The standard E147 1.1 range rule maps setting 1361 to 254 on an AVC
to HEVC switch. The [earlier replay](2026-12-25-movie-group-selection-and-look-names.md)
used the settings API. This trial used the camera UI. On a fresh boot
select Movie, open MENU, tap the Movie tab, move down twice, and open
Video Codec. Right selects H.265 and left selects H.264. Confirm each
choice with OK. The codec changed both ways and bitrate choice stayed 9.
The paired queue trace shows synchronous MOV_COMMAND 2 when MENU opens
and 1 when it closes, from TAKE_FUNC_CP. This identifies the two extra
commands in the menu-driven runs. The stock decoder 0x60483f46 returned
indices 1 and 0 respectively. The emulator supplied the replies.

| ROM range rule | AVC start | First HEVC selection | Return to AVC | Second HEVC selection |
| --- | ---: | ---: | ---: | ---: |
| Baseline with stock mapping | 0 | 254 | 0 | — |
| Standard-only trial | 0 | 0 | 0 | 0 |

The emulator trial changes the output of row 0 at 0x605d2452 from
254 to 0. The six keys and their original values are checked before the
copy is edited. This is one byte of the historical four-byte trial at
the table starting 0x605d2450. Changing all four made the HEVC Picture
Mode screen show the Cinema and Flat choices and removed the HLG tile
in the checked state. Changing only row 0 adds Same as Camera while
keeping the stock HEVC options OM-Log400 and HLG. Cinema and Flat stayed
grey. The regular H.264 menu kept the stock codec rules.

From the HEVC Picture Mode screen the standard-only trial confirmed HLG,
then OM-Log400, then Same as Camera using arrows and OK. Setting 1361
returned 255, 254 and 0 in that order. Setting 2131 stayed 1, and 1288
stayed 9. The linked emulator plans use this menu round trip beside the
Video Codec round trip. The test checks the standard-range byte and
codec byte in each saved header and uses the existing stop-only Creative
Dial guard for REC experiments.

The guarded test copy is built in memory. The physical codec UI and
native MOV rendering remain unverified. Four 30-sample trials passed
strict stop and retained their respective REC headers through standby.

| Codec | Selection | Header mode +10 | Header codec +44 |
| --- | --- | ---: | ---: |
| AVC | Natural | 2 | 0 |
| HEVC | Natural | 2 | 1 |
| HEVC | Muted | 3 | 1 |
| HEVC | Portra 400 via COLOR | 11 | 1 |

A separate Muted trial powered off into a temporary virtual NVRAM and
started a fresh emulator process with that file. It recalled HEVC,
standard range and Muted while retaining bitrate choice 9. Both codec
and picture mode had been selected through native menus before power-off.

The same native menus initialized two 900-frame Portra runs using the
supplied AVC and Main 10 originals. The inputs looped after 165 and 173
source samples respectively. Both REC intervals lasted 60.53 emulated
seconds. All 43 AVC and 42 HEVC intermediate checkpoints passed the
decode and card readback checks. The isolated color record stayed stable
through standby and the captured start packet replay reached the stock
receiver for both codecs. The host previews matched the previous Portra
outputs byte for byte.

Without the emulator stop guard, both the Muted and Portra HEVC controls
started REC again after the first stop. Their TAKE_FUNC command sequence
was [30,31,30]. A separate trial with the official E147 image and the
one-byte range edit selected standard HEVC and stopped once. That trial
used the emulator counter and command history. Camera-side stop behavior
with the Caduceus build remains unverified.

Stock menu references include [Video Codec, p. 216](https://download.omsystem.com/pages/inst/om3/manual_om3_ENU.pdf#page=216)
and [Movie Picture Mode, p. 230](https://download.omsystem.com/pages/inst/om3/manual_om3_ENU.pdf#page=230).
