---
date: 2026-12-15
status: emulator
areas: [looklab, code-space]
branch: feature/look-in-photo-xmp-fields-v2
issues: [115]
---

## The look in the photo, XMP fields v2: Body, RGB curves, colour mix, grain, Channel Swap (emulator only, camera test pending)

What: `cad:Version="2"` of the XMP fields (docs/FORMATS.md "XMP fields (v2)", `docs/xmp-fields.json`). Every v1 field
stays as it was; `cad:Body="OM-3"` follows the Version; after `FilmWbKelvin` come `RgbR` / `RgbG` / `RgbB` (5 points
each), `Mix` (hue and strength for R, G, B), `GrainStrength` (0..5), `GrainSize` (1..3) and `ChannelSwap` (0..10).
Values are camera steps as the camera shows them; `xmp-fields.json` gives each field `ranges` per body (`om3`, and
`ep7` where the E-P7 project's public source gives it: cakelesscoder/caduceus-ep7 `webapp/src/cameras.ts`, `pack.ts`
at 6b421a4, read only) and `since: 2` for the new ones. Design decided with iancw 2026-12-15 (no per-field scale
attributes; one `Body` per photo). Names follow the look format's fields (`rgb`, `mix`, `grain_strength`,
`grain_size`, `swap`; `shared` in the JSON).

Firmware:
- **No new hook.** `hook_xmp` (0x60455d39) and its gate as on main. The code block's `xb_xmp` calls one new editor
  routine after `pf_capto`: `xm_ext` (.ext11, 0x60f4e993 in this build), which fills the scratch record's +64..+87
  from COLOR k's curves slot now (`cv_lk`, live[k]), reading it as `ex_cd1` does for the om3.2 photo code (the curves'
  points 0, 2..5; the mix; the grain byte, with the level's strength when none is given, 0 / Medium when the record's
  level +51 is 0; `sw_of` / `sw_flt` for the swap and the black and white filter). `ex_cd1` itself is unchanged.
  Difference from the photo code: the photo code falls back to the film's built-in curves when there was no
  half-press record for this COLOR (`ex_rk`); the XMP reads live[k] always, as its v1 record reads `pf_capto` always.
- `xb_xfmt`: kind 1 is now a constant whose text is all in the table (`Version="2`, `Body="OM-3`), and kind 16 + n a
  list of n numbers (12 for Hue / Light / Saturation, 5 for a curve, 6 for Mix) with its length at (24,sp). The
  scratch record is 88 bytes.
- **Space:** GUIDES.BIN 16296 -> **16428 B** (cap 16448: 20 B left). .ext11 64320 -> 64464 of 65536. The rest of the
  code block is nearly full: a v3 with more fields needs the table (about 480 B) moved into section 6.
- **Packet room:** the longest text v2 can write is 871 characters (golden case `worst`); the block's bound
  `XB_XMP_MAX` is 958 and it writes nothing into a gap under 958 + 48. The camera's packet has 2006 bytes free after
  the Rating (the v1 camera result's packet: Rating only, then blanks), so at least 1135 blanks stay.

LookLab: `webapp/src/xmp.ts` reads v1 and v2 (v1: no Body, none of the v2 fields); v2's curves, mix, grain strength
and size and swap go into the look as `lookFromPhotoCode` puts an om3.2 code's. A photo whose Body is not OM-3 is
clamped to the OM-3 ranges; an OM-3 photo out of range is refused, as before. 264 vitest pass, `tsc --noEmit` clean.

Emulator (om-emu 88e6502, its own copy in the container at `/root/om3-work/om-emu-88e6502`, since the shared
`om-emu` there is at another branch's pin): `look-in-photo-formatter-matches-the-contract` passes on the 9 golden
records (88 bytes; v1's six with neutral v2 bytes, a curves / mix / swap case, a black and white one, the worst case)
and the refusals. `look-in-photo-hook-writes-the-look` passes with two new cases written into live[0] and COLOR 1's
grain level (P + 85): curves with a non-zero spare value that must not be read, mix, GBR swap, the grain byte's own
strength 4 and Coarse at level 2; B&W Red (filter 3 from the slot's +1) with the level's strength 5 and Medium at
level 3. Full suite on c718c20 (build `/root/om3-work/xv2-b2` in the om3-linux container, package sha256
042a04c4238794970c49fcb800a3b95be90cf6ba30565f9faac024578e6ff303): **415 pass, 0 known, 0 FAIL, exit 0**, the static
checks included. `--without` main 45bd7fb's build: both look-in-photo tests `caught`. (The suite's pull request pass
record was not written: the worktree's git link points to a Mac path the container cannot see. Run the suite from a
plain checkout before a pull request.)

Camera-only, still open: everything in the JPEG on a real OM-3 (the v1 checks again, plus the new fields after
editing curves, mix, grain and Channel Swap on the camera, and a black and white COLOR), exiftool with the updated
`docs/caduceus-xmp.config`, and LookLab loading such a photo.
