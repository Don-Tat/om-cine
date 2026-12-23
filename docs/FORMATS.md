# Card file formats (`C:\OM3MOD\`)

All multi-byte values little-endian. CRC-32 = zlib/PNG CRC-32. Signed values are s8.

## LOOKS.BIN v1 (1632 bytes)

Called `PROFILES.BIN` in v0.16–v0.18 (same format). v0.19 reads `LOOKS.BIN`, or `PROFILES.BIN` when there is no
`LOOKS.BIN`, and always writes `LOOKS.BIN`. v0.20 reads only `LOOKS.BIN` and adds the Extras bytes `+47..+49` (zero in
older files, which therefore load unchanged).

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | magic `OM3P` |
| 4 | 4 | total length 1632 |
| 8 | 4 | CRC-32 of bytes 12..1631 |
| 12 | 2 | version 1 |
| 14 | 2 | record count 20 |
| 16 | 4 | selection per COLOR 1..4 (0..5; the camera writes what is selected, LookLab writes 0) |
| 20 | 12 | zero |
| 32 | 20 × 64 | records: COLOR k (0..3) look v (1..5) at index 5k + v − 1 |
| 1312 | 20 × 16 | names, ASCII, zero-padded (up to 15 characters) |

Record (64 bytes): `+0` hue[12], `+12` light[12], `+24` saturation[12] (all −5..5, slices clockwise from Yellow),
`+36` WB shift on (0/1), `+37` A/B, `+38` G/M, `+39` Blacks, `+40` Whites (−5..5; v0.28: −7..7, the same step), `+41` Contrast (−2..2),
`+42` Sharpness (−2..2; 0 from v0.22, see `+52`), `+43` Shading (−5..5), `+44` Shadows, `+45` Midtones, `+46` Highlights (−7..7),
v0.20: `+47` Glow (−5..−1) / Clarity (1..5), `+48` Art Effect (0 Off, 1 Star Light, 2 Pin Hole, 3 none, 4 White Edge,
5 Frame: the Caduceus ids; v0.25 removed them; v0.40: the Border, −5..5, minus black, plus white, 0 none), `+49` NR (0 Camera, 1 Standard, 2 Low, 3 Off), v0.21: `+50` VigFix (0 Camera: the lens
shading correction as set, 1 Off), `+51` Grain (0 Off, 1 Low, 2 Med, 3 High; v0.40 reads them as Film Grain 2 / 3 / 5 at Grain Size Medium, and keeps
strength and size in the curves record), v0.22: `+52` Sharp (−5..+2, the
camera's own sharpness numbers, 0 its normal, −5 Off; LookLab's v0.22 export leaves `+42` at 0), v0.26: `+53` Shadows
colour (0..11, the wheel's colours clockwise from Yellow), `+54` its strength, `+55` Highlights colour, `+56` its
strength (−5..5; v0.26: minus = the opposite colour. From v0.28 a code for 0..10 in half the v0.26 step: v ≥ 0 means
2v, so v0.26 values keep their strength, v < 0 means −2v − 1), `+63` zero.
v0.28: `+57` Halation (0 Off, 1..5; checked as −5..5, 0 and below = Off), `+58` Tone Balance (−5..5: − the shadow
colour reaches further, + the highlight colour), `+59..+62` film WB (each pair a value v = lo + 11 hi, lo / hi −5..5:
`+59` / `+60` the Custom WB Kelvin as (K − 2000) / 100 − 60 when the mode is Custom WB, else 0; `+61` / `+62` the WB
mode as its index in the camera's 13-mode list, 0 = Auto / none). Firmware before v0.28 needs `+57..+62` to be 0 and
ignores the whole file otherwise, so LookLab's older exports leave them out. Bytes `+47..+49` and `+51` are checked as −5..5 by the camera, `+50` as −1..1, `+52` as −5..2; the editor keeps
them in the ranges above. v0.20 and older require `+50` and `+51` to be 0, and v0.21 and older `+52` (they ignore the
whole file otherwise), so LookLab's older exports leave them out; its v0.21 export puts the look's sharpness
in `+42` instead (−2..+2, softer values as −2).

The camera checks size, magic, CRC, version, selection range and every record byte's range; a file that fails is
ignored and left alone (the Looks page is then hidden). From v0.29 the camera never writes this file.
Before v0.29, with no file, the camera started a neutral bank and wrote the file the first time a look was used,
through `LOOKS.NEW`.

Generators: `card/mkprofiles.py` (JSON → file) and LookLab (`webapp/src/om3.ts`: `profilesBin` / `readProfiles`), byte-identical
(`webapp/tests/om3.test.ts`).

## Films in the camera's memory (v0.29)

From v0.29 the camera keeps the files below in a block in its own settings memory (store M, image offset 0x3A000 in
the part OM's firmware 1.1 leaves unused) and no longer writes them to the card. A card's `LOOKS.BIN` is read at the
first half-press and taken when its films differ from the camera's (up to v0.41-beta6: only when the camera never had
that set of films); `EDITS.BIN` and `BUNDLES.BIN` on a card
are read only when the camera's block is empty or invalid (the first start). Block (3,912 bytes):

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | magic `OM3U` |
| 4 | 2 | version 1 |
| 6 | 2 | length 3912 |
| 8 | 4 | CRC-32 of bytes 16..3911 |
| 12 | 4 | generation (+1 at every write) |
| 16 | 4 | next ring slot |
| 20 | 4 | zero |
| 24 | 64 | 16 film-set identities (CRC-32 of a LOOKS image's bytes 32..1631: records and names) |
| 88 | 1632 | the films, as `LOOKS.BIN` |
| 1720 | 1648 | the changes made on the camera, as `EDITS.BIN` |
| 3368 | 544 | the Extras settings, as `BUNDLES.BIN` |

`GUIDES.BIN`, `LABELS.BIN` and `TONES.BIN` are built into the firmware from v0.29 (the formats below are unchanged;
copies on a card are ignored).

## The RGB curves record (v0.30)

Per COLOR / film R / G / B tone curves (5 points each at 0 / 25 / 50 / 75 / 100 %, offsets −7..+7) are kept in a record of their own in the same
store, at image offset 0x3B100 (3,348 bytes), so no file above changes and older firmware never reads it:
`OM3R` | u16 version 2 | u16 length 3348 | CRC-32 of bytes 12.. | u32 the films block's generation when written (the
record is used only with that block: a block saved by older firmware leaves every curve flat) | at 16: 196 slots of 17
bytes: COLOR 1–4's slots now (4), EDITS record r's (24), then the same 28 for each per-mode set as `OM3S` (6). A slot
= its 18 curve values (red 6, green 6, blue 6) two to a byte, low nibble first (a curve's points are its values 0, 2,
3, 4, 5; value 1 was test 1–2b's 10 % point and is 0 since test 4), then 8 bytes for the per-film colour mix
(colour mix: for red, green and blue a hue and a strength, −7..+7, stored h R, s R, h G, s G, h B, s B; all zero
= no mix; the matrix they make: `research/colourmix/model.py`), byte 6 the slot's flags (v0.30, with `CURVES.BIN`:
bit 0 its curves follow its film's built-in, bit 1 its mix does, bit 7 the flags are set; 0 from older firmware, whose
all-zero parts then follow), byte 7 zero. Not in LOOKS.BIN, EDITS.BIN or the photo code yet.

## The `OM3W` record (v0.40.3-beta2 / beta3 only, no longer used)

Those two test versions kept the camera modes' own WB compensation in a record `OM3W` at image offset 0x3FE80 of the
same store (180 bytes, after `OM3S`) while a film's was in the camera. Later firmware keeps a film's shift in the film
and never reads or writes this record; what an earlier version left there is ignored.

## CURVES.BIN v1 (432 bytes, v0.30)

Each film's built-in RGB curves and colour mix: what a film shows before you change them on the camera, and what
Reset on the RGB and Mix rows returns to. Written by LookLab with `LOOKS.BIN`; `card/mkcurves.py` makes the same
bytes from a `LOOKS.BIN` and the films' values. Firmware before v0.30 never reads it.

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | magic `OM3K` |
| 4 | 2 | version 1 |
| 6 | 2 | total length 432 |
| 8 | 4 | CRC-32 of bytes 12..431 |
| 12 | 2 | entry count 20 |
| 14 | 18 | zero |
| 32 | 20 × 20 | entries: COLOR k (0..3) look v (1..5) at index 5k + v − 1, as `LOOKS.BIN` |

Entry (20 bytes):

| Offset | Size | Field |
|---|---|---|
| +0 | 4 | check: the CRC-32 of the 64-byte `LOOKS.BIN` record (index j) these values were made for |
| +4 | 8 | the 15 curve values, two to a byte, low nibble first, 4-bit two's complement (−7..+7; −8 is refused): red's 5 points, then green's, then blue's, each at 0 / 25 / 50 / 75 / 100 % (the RGB page's points); the 16th nibble 0 |
| +12 | 6 | colour mix, s8 −7..+7: hue R, strength R, hue G, strength G, hue B, strength B (the Mix page's values) |
| +18 | 1 | zero; v2: the film's grain byte G (below) |
| +19 | 1 | zero |

The camera reads `C:\OM3MOD\CURVES.BIN` at the first half-press with a card (never at start-up). It checks the
size, magic, version, length, count, CRC, the zero bytes and every value's range; a file that fails is ignored. A
valid file that differs from the one the camera already has is kept in the camera's memory (store M, image offset
0x3BE20, the file's 432 bytes as they are), so any card works afterwards; the same file again changes nothing.
Film j takes entry j's values only while its `LOOKS.BIN` record's CRC-32 equals the entry's check (as `EDITS.BIN`
records): films changed or replaced since the file was made show flat curves and no mix, as without a file. A film
you changed on the camera keeps your curves and mix; values you never changed follow the file. With no file the
camera behaves as v0.29.5 with flat built-in curves and mix.

**CURVES.BIN v2 (432 bytes, test build v0.41-b6 card grain; camera test pending):** v1 with version 2 and each entry's
byte +18 = the film's grain byte G, as the camera keeps it per COLOR (the curves record's spare byte): 0 = the Film
Grain strength from the `LOOKS.BIN` record's `+51` level (Low 2, Med 3, High 5), Grain Size Medium, Halation Radius
Bloom; else `0x80 | radius << 5 | size << 3 | strength` (strength 1..5, 0 = the level's; size 0 Fine, 1 Medium,
2 Coarse; radius 0 Bloom, 1 Tight, 2 Medium, 3 Wide). The level stays in `LOOKS.BIN` (Off there = no grain, whatever
G says). The camera checks G: 0, or bit 7 with strength 0..5 and size 0..2; a v1 file with byte +18 set, or a v2 file
with a G out of range, is ignored whole. G follows the file as the curves and mix do (slot flags bit 2, bit 6 = the
flags know bit 2; older flags: G 0 follows) until the Film Grain, Grain Size or Halation Radius row is changed on the
camera; the whole-profile reset makes it follow again. Firmware v0.30 .. v0.41-b5 refuses v2 (byte +18 must be 0 and
the version 1), so LookLab writes v2 only when its export is set to v0.41-b6 or later; `card/mkcurves.py` writes v2
when a film has a `"grain"`.

**CURVES.BIN v2 byte +19, Channel Swap (firmware v0.41):** the film's Channel Swap, 0 Off, 1 R-G, 2 G-B, 3 R-B,
4 GBR, 5 BRG (the Picture Mode row of that name; output channel i takes the camera's channel p[i] before the colour
mix: R-G p = 1,0,2, G-B 0,2,1, R-B 2,1,0, GBR 1,2,0, BRG 2,0,1), and black and white (feature/color-processing): 6 B&W,
7 B&W Yellow, 8 B&W Orange, 9 B&W Red, 10 B&W Green (the camera's Monochrome filters), where every output channel is
w x Mix (w = R, G, B weights out of 256: 54, 183, 19 / 77, 179, 0 / 128, 128, 0 / 192, 64, 0 / 26, 218, 12), so the
photo is grey, the mix acts as a colour filter and Halation glows grey. It goes with the film's mix part: picking the
film sets the row; a swap set on the camera makes the mix the user's own until the film is picked again or the Mix row
is reset. The camera keeps the swap in the curves record's flags byte, bits 3..5 (6 = black and white), and the filter
0..4 in the slot's red value 1 (unused by the curves). Byte +19 above 10 (above 5 in firmware without black and white),
or set in a v1 file, makes the file ignored whole. Firmware up to v0.41-beta9 needs byte +19 zero, so
LookLab sets it only for a film that has a swap.

## FILMISO.BIN v1 (176 bytes, Film ISO, from v0.41-beta8)

Each film's own ISO, for Film ISO (code `OM3MOD/CODE.BIN`, `ISOLOCK.BIN` up to v0.41-beta9; `firmware/src/isoblock.s`). Written by LookLab with
`LOOKS.BIN`; `card/mkfilmiso.py` makes the same bytes from a `LOOKS.BIN` and the films' ISOs.

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | magic `OMPI` |
| 4 | 2 | version 1 |
| 6 | 2 | total length 176 |
| 8 | 4 | CRC-32 of bytes 12..175 |
| 12 | 2 | entry count 20 |
| 14 | 2 | zero |
| 16 | 20 × 8 | entries: COLOR k (0..3) look v (1..5) at index 5k + v − 1, as `LOOKS.BIN` |

Entry (8 bytes): +0 u32 the CRC-32 of the 64-byte `LOOKS.BIN` record (index j) it was made for; +4 u16 the ISO as the
camera keeps it (settings 6 / 1701, Sv × 256), 0 = none; +6 u16 zero. The values the camera takes are its own stills
list: L80 1194, L100 1280, then ISO 200 1536, 250 1621, 320 1706, 400 1792, 500 1877, 640 1962, 800 2048, 1000 2133,
1250 2218, 1600 2304, 2000 2389, 2500 2474, 3200 2560, 4000 2645, 5000 2730, 6400 2816, 8000 2901, 10000 2986,
12800 3072, 16000 3157, 20000 3242, 25600 3328, 32000 3413, 40000 3498, 51200 3584, 64000 3669, 80000 3754,
102400 3840.

The camera reads `C:\OM3MOD\FILMISO.BIN` at the first half-press with a card (never at start-up), and again when a
card comes back after none. A file with a wrong size, magic, version, length, count, CRC, a non-zero pad or any value
not in the list is ignored whole. Film j has its ISO only while its `LOOKS.BIN` record's CRC-32 equals the entry's
check, so an ISO never moves to another film. The ISO from before the hold is kept in the camera's memory (store M,
image offset 0x3CC00: `OMPL`, u16 setting 6 + 1 (0 none), u16 setting 1701, u32 the word at +4 xor 0xa5a55a5a, u32 0)
and given back when the film has none, the file is gone or no card is in.

`CODE.BIN` (`ISOLOCK.BIN` up to v0.41-beta9) is code, not data: built with the firmware (`firmware/build.py`), ending in a tag
that ties it to that exact firmware build; the camera does not run one built for another.

## FILMS.BIN v1 (the films' card files in one, from v0.41)

`OM3MOD/FILMS.BIN` holds other card files as parts, so the card needs one file for the films. Written by LookLab
(firmware choice "v0.41 or later") and by `card/mkfilms.py`; read by `firmware/src/filmsfile.s`.

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | magic `OMFS` |
| 4 | 2 | version 1 |
| 6 | 2 | n, the number of parts (1..16) |
| 8 | 20 × n | entries: name (12 bytes, ASCII, NUL-padded, e.g. `LOOKS.BIN`), u32 offset from the file's start, u32 size |
| 8 + 20n | | the parts, each from a 4-byte boundary |

The camera's reads of `C:\OM3MOD\<name>` (mode `r`) for a name FILMS.BIN holds get that part, as if it were the file:
the same checks, sizes and seeks. A name it does not hold, no FILMS.BIN, or a FILMS.BIN with the wrong magic, version or
count reads the separate file as before; a part's entry with an offset inside the table is ignored. So a part wins over
the separate file of the same name. LookLab writes `LOOKS.BIN`, `NAMES.BIN`, `CURVES.BIN` and `FILMISO.BIN` in it;
writes, `EDITS.BIN`, `BUNDLES.BIN` and the debug log stay separate.

## EDITS.BIN (1648 bytes, v0.24)

Written by the camera only, before v0.29 (at the half-press save, when something changed). It holds the changes you make to each film and
COLOR 1–4's own settings while a film sits on that COLOR. The films as built stay in `LOOKS.BIN`.

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | magic `OM3T` |
| 4 | 4 | total length 1648 |
| 8 | 4 | CRC-32 of bytes 12..1647 |
| 12 | 4 | valid bits: bit r = record r holds saved settings |
| 16 | 24 × 68 | record r: 64 bytes in the `LOOKS.BIN` record format, then a u32 check |

Records 0..19 = film j (the `LOOKS.BIN` record of the same number; its check is the CRC-32 of that `LOOKS.BIN`
record when the changes were saved, so a film rebuilt in LookLab starts again as built). Records 20..23 =
COLOR 1–4's own settings (check 0). A file that fails the size, magic or CRC check is ignored. Deleting it puts every
film back as built.

## XMP fields (v2)

Version 2 of the look in the photo (2026-12-15, iancw's branch `feature/look-in-photo-xmp-fields-v2`; emulator only
until the owner's camera test). It keeps every v1 field with its name, place and meaning, says which camera the steps
are from, and adds what the om3.2 photo code carries (`docs/PHOTO_CODE.md`) and v1 lacked. `docs/xmp-fields.json` is
still the single source of truth (names, order, record offsets, per-body ranges, `since`, each field's `description`
with `{range}` where its OM-3 range goes). `docs/xmp-namespace-1.rdf` and `docs/caduceus-xmp.config` are made from it by
`tools/xmp_docs.py` (edit the JSON, then run it; LookLab's tests fail when they are stale). `docs/xmp-golden.json` has
exact texts (a curves / mix / swap case, a black and white case and the longest text the firmware can write).

What changes from v1:
- `Version` is `2`, followed by **`Body="OM-3"`**: the values are **camera steps as the camera shows them**, on that
  body's ranges, not rescaled. Ranges differ between Caduceus bodies (E-P7 and E-M5 II hue / light −7..7, OM-3 −5..5),
  so `xmp-fields.json` gives each field `ranges` per body: `om3` always, `ep7` where the E-P7 project's public source
  gives it (its `webapp/src/cameras.ts`, `pack.ts`). A reader for another body clamps (or scales) with them, as the
  E-P7 project's shared look format does (one field at the widest range, each body clamps). LookLab clamps a photo
  whose `Body` is not `OM-3` to the OM-3 ranges and refuses an OM-3 photo with a value out of range.
- New fields, after `FilmWbKelvin`, named after the look format's fields (`shared` in `xmp-fields.json`):

| Field | Record | Value (OM-3) |
|---|---|---|
| `Body` | | `OM-3` |
| `RgbR`, `RgbG`, `RgbB` | +64, +69, +74 | the RGB curves: 5 comma-separated numbers each (the points at 0 / 25 / 50 / 75 / 100 %), −7..7 |
| `Mix` | +79..+84 | the colour mix: 6 comma-separated numbers, hue R, strength R, hue G, strength G, hue B, strength B, −7..7 |
| `GrainStrength` | +85 | Film Grain strength 1..5, `0` off |
| `GrainSize` | +86 | Grain Size 1 Fine, 2 Medium, 3 Coarse (2 when there is no grain) |
| `ChannelSwap` | +87 | the Channel Swap row: 0 Off, 1 R-G, 2 G-B, 3 R-B, 4 GBR, 5 BRG, 6 black and white, 7 B&W Yellow, 8 B&W Orange, 9 B&W Red, 10 B&W Green |

Sources at the shot: the same COLOR k and record as v1, and COLOR k's curves slot as it is now (`live[k]`, the slot
the om3.2 photo code reads at the half-press, `ex_cd1`): its 18 curve values (a curve's points are its values 0, 2,
3, 4, 5; value 1 is spare, or a black and white filter), its 6 mix values, its grain byte and its Channel Swap flags.
`GrainStrength` is 0 when the record's grain level (`Grain`, +51) is 0, else the grain byte's own strength when given,
else the level's (Low 2, Medium 3, High 5), as the photo code's reader does. `Grain` (the level 0..3) stays as in v1.
The record the firmware formats is 88 bytes: the 64 of LOOKS.BIN, then +64..+87 as in the table (`editor.s xm_ext`).

Room: the longest text v2 can write is 871 characters (`xmp-golden.json`, the case marked `worst`: a 15-character
name, every value at its longest, Custom WB 14000 K); the firmware's own bound (`XB_XMP_MAX`, from the ranges) is 958,
and it writes nothing unless the packet's free gap is at least that + 48. The camera's packet has 2006 bytes free
after the Rating, so about 1100 bytes of padding stay.

v1 photos: `Version="1"`, no `Body`, none of the v2 fields. They are OM-3 photos: the OM-3 ranges hold for them,
Blacks / Whites −7..7 and Border −5..5 as the v1 firmware wrote them. LookLab reads both versions.

### The crop (`cad:Crop`)

With Image Aspect set to one of Caduceus's crops, the JPEG's XMP also says which one: `cad:Crop="5:4"`, `"XPan"` or
`"21:9"` (crop built-in 6, #204; the camera's own data names XPan 7:6 and 21:9 6:5, as the OM-3 knows no such ratios).
It is written whether or not the photo has a look: after the look fields, or, with none, after the namespace
(` xmlns:cad="…" cad:Crop="XPan"`, with no `Version`). It is not part of the look's field set (`xmp-fields.json`) and
has no version of its own: a reader of the look leaves it aside, and a photo whose only `cad:` field is `Crop` has no
look (LookLab says so). Written by the firmware itself (`crop.s cr_xmp`, from `s_xmp` after the code block), not the
code block; nothing is written for a stock ratio or when the packet's padding is too short.

## XMP fields (v1)

(The first version, 2026-12-14 to v2. v2 above keeps all of it; the table below is still each field's meaning.)

The look a photo was shot with, written into the photo's XMP packet as `cad:` attributes. The single source of truth is
`docs/xmp-fields.json` (names, order, record offsets, ranges); `docs/xmp-golden.json` holds exact expected text.
The firmware table, the Control Panel (`webapp/src/xmp.ts`) and the exiftool config are all checked against them.

Placement: the camera's packet is 2301 bytes (`xmp:Rating` only, then blank padding). The text goes **after the
`xmp:Rating` digit's closing quote and before `/>`**; the packet length and the closing `<?xpacket end="w"?>` do not
change. Text = ` xmlns:cad="https://caduceus.om-recipes.com/ns/1/"` then ` cad:Name="value"` for each field in
order (one space before each).

| Field | Record | Value |
|---|---|---|
| `Version` | | `1` |
| `Look` | name | look or film name from `LOOKS.BIN` (up to 15 characters; `& < > " '` and anything outside 0x20..0x7e become `_`); omitted when no film is selected |
| `Film` | | 5 × (COLOR − 1) + look (1..20), `0` when the COLOR used its own settings |
| `Hue`, `Light`, `Saturation` | +0, +12, +24 | 12 comma-separated numbers (−5..5), no spaces |
| `WbOn`, `WbAB`, `WbGM` | +36..38 | 0/1, −7..7, −7..7 |
| `Blacks`, `Whites` | +39, +40 | −7..7 |
| `Contrast`, `Shading` | +41, +43 | −2..2, −5..5 |
| `Shadows`, `Midtones`, `Highlights` | +44..46 | −7..7 |
| `GlowClarity` | +47 | −5..−1 Glow, 1..5 Clarity, 0 off |
| `Border`, `NR`, `VigFix`, `Grain`, `Sharp` | +48..52 | as the record: Border −5..5 (minus black, plus white, 0 none), NR 0..4 (0 Camera, 1 Std, 2 Low, 3 Off, 4 High), VigFix 0..1, Grain 0..3, Sharp −5..2 |
| `ShadowColor`, `ShadowStrength`, `HighlightColor`, `HighlightStrength` | +53..56 | colour 0..11 (as the record); strength in **half steps, 0..10** (the camera's v0.28 split toning steps are halves; the record's code v ≥ 0 is 2v half steps, v < 0 is −2v − 1) |
| `Halation` | +57 | 1..5, `0` off (the record checks −5..5) |
| `ToneBalance` | +58 | −5..5 (minus: the shadow colour reaches further, plus: the highlight colour) |
| `FilmWbMode` | +61 / +62 | the film's white balance mode, its index in the camera's 13 modes: 0 Auto / none, 1 Sunny, 2 Shade, 3 Cloudy, 4 Incandescent, 5 Fluorescent, 6 Underwater, 7 Flash, 8..11 One-touch 1..4, 12 Custom WB (the record holds it as a pair, v = lo + 11 hi) |
| `FilmWbKelvin` | +59 / +60 | the Custom WB colour temperature in Kelvin, 2000..14000 in steps of 100 (K = 8000 + 100 v); **only present when `FilmWbMode` is 12** |

Colour order of the three lists (the record's, clockwise from Yellow): Yellow, Orange, Orange-red, Red, Magenta, Violet,
Blue, Blue-cyan, Cyan, Green-cyan, Green, Yellow-green. Record `+42` (legacy Sharpness) is not written. The values are
the settings as applied at the shot (a film edited on the camera shows the edited values). The film WB is the camera's own white balance at the half-press before the shot, as in the photo code (`om3.1.`) in the UserComment.

## BUNDLES.BIN (544 bytes)

Caduceus BUNDLES.BIN v1 layout with OM-3 identity: `OM3B` | u16 version 1 | u16 header 32 | u32 firmware build 1100 |
u32 payload 512 | u32 CRC-32 over bytes 0..15 + 20..543 | 4 bytes decoded-firmware SHA-256 prefix | 8 zero |
8 slots × 64 bytes (slot k = COLOR k+1): hue[12] `+0`, light[12] `+12`, `+25` WB flags (bit 0 on), `+26` A/B,
`+27` G/M, `+31` flags (bit 1 = Hue/Light on), `+47` Blacks, `+48` Whites, v0.20 Extras: `+49` Glow/Clarity,
`+50` Art Effect, `+51` NR (as the LOOKS.BIN record's `+47..+49`), v0.21: `+52` VigFix, `+53` Grain (the record's
`+50`, `+51`), v0.22: `+54` Sharp (the record's `+52`), v0.26: `+55..+58` split toning (the record's `+53..+56`). v0.28: `+30`
Halation 0..5 (the record's `+57`; the shared layout's `vignette` byte, −5..5 to every OM-3 firmware, unused before),
`+33` Tone Balance −5..5 (the record's `+58`; the shared layout's first `sat` byte, −5..5 to every OM-3 firmware,
unused on COLOR slots), `+34..+37` film WB (the record's `+59..+62`, also `sat` bytes).

## GUIDES.BIN v4

`OM3G` | u32 total | u32 CRC-32 of bytes 12.. | u16 width 175 | u16 height 50 | u32 length of streams 1..4 |
streams (Hue, Light, Extras, Film; before v0.20: Hue, Light, WB/BW, Looks), each padded to 4 bytes. Streams are OM-3
OSD type-11 pictures (palette indices, run-length tokens); see `card/mkguides.py`.

From v0.20 the file ends with the **Extras code block** (our code, built from `firmware/src/xblock.s` by
`firmware/build.py`): code (linked at 0x10000000) | u32 relocations (bit 31 set: absolute, + delta; else
PC-relative to the firmware, − delta) | {u32 tag, u32 end − code, u32 code length, u32 count}. The firmware loads it
with the pictures, checks the tag (made from the firmware image, so a block only runs on the firmware it was built
with), relocates it in its heap buffer and runs the Extras effects from it. A `GUIDES.BIN` without a matching block
still gives the page labels; the Extras values then save but don't change the photo.

## LABELS.BIN v2 (5686 bytes, v0.20)

The Extras labels next to the value (the stock "Vivid" picture, 70 × 30). `OM3V` | u32 total | u32 CRC-32 of bytes
12.. | u32 count 21 | 21 bitmaps of 30 rows × 9 bytes (70 px, MSB first, 1 = letter). The camera draws the picture
from the bitmap (white letters, a 1 px dark edge, grey out to 2 px) and encodes it only when the label changes.
Labels, in order: NR, NR Std, NR Low, NR Off · Glow, Clarity, Glo/Cla · B, A, A/B · M, G, G/M · Art Off, Star,
Pin Hole, Art Off, W. Edge, Frame · Blacks, Whites. See `card/mklabels.py`.

## NAMES.BIN v1

Pictures of the look names, shown under the wheel on the Film page. Written by LookLab (`webapp/src/om3names.ts`: `namesBin`)
together with `LOOKS.BIN`, in the camera's label style (`card/mkguides.py` metrics).

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | magic `OM3N` |
| 4 | 4 | total length |
| 8 | 4 | CRC-32 of bytes 12..end |
| 12 | 2 | version 1 |
| 14 | 2 | entry count 20 |
| 16 | 2 | picture width 175 |
| 18 | 2 | picture height 50 |
| 20 | 12 | zero |
| 32 | 4 × 8 | groups {u32 offset, u32 length}: COLOR k's five pictures, contiguous from 144, each group ≤ 16384 bytes |
| 64 | 20 × 4 | entries {u16 offset in its group, u16 length}: COLOR k look v at 5k + v − 1 (length 0 = none) |
| 144 | … | group data: OSD type-11 pictures, 175 × 50, each 4-byte aligned |

The camera loads each group into its own buffer at the first half-press and checks the CRC and every picture's
header; a file that fails is ignored (the label then says "Film").
