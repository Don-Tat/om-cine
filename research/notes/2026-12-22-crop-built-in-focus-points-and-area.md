---
date: 2026-12-22
status: camera-tested
areas: [crop]
branch: feature/crop-built-in
issues: [204]
---

## Crop modes built-in: feffef's four focus findings (2026-12-21) fixed; the AF module picks only points inside the strip (camera-tested)
- **Findings** (feffef on #210, camera, SD build of 624850c): 1. Digital Tele-converter on: the area outline is the
  base's and the target jumps to the far side at the edge. 2. 5:4 in Sequential SH2 / ProCap SH2: 4:3's width. 3. AF
  Area Pointer On2: in-focus squares in the bars. 4. 5:4's outline a little narrower than the picture (by design: only points
  inside it). Also a fourth reader of the area table 0x615ee5c0.
- **1, cause:** the stock keys with setting 34 on (8 = 4:3, 10 = 16:9) went unmapped, and `cr_akq` gave a crop its base's.
  Those areas are wider than the target's limits (XPan / 21:9 rows +-3, 5:4 columns +-8). **Fix:** rows of their own in
  `cr_akt`: 19 = columns 10..28, rows 10..16 (XPan / 21:9), 20 = columns 11..27, rows 7..19 (5:4), from all three
  lookups (`AKMAP`: 10 -> 19, 8 -> 20; `cr_akq` by setting 34).
- **2, cause:** 0x612925b1 gives 4:3 key 2 (rows 2..24) when setting 3265 is 41 / 43, and the spec has the same key; at
  5:4 it went unmapped. **Fix:** row 21 = columns 2..36, rows 2..24 (`AKMAP`: 2 -> 21 at 5:4; `cr_akq` by setting 3265).
  XPan / 21:9 need nothing: 16:9 keeps key 3 there. The lookups' count is 21.
- **The limits' second pair** (0x6035f79c / 0x6035f7c8, bytes 2 and 3) is the one with the Digital Tele-converter on
  (settings 2136 / 2137, read at 0x603f4372), not the one for larger targets, as step 5's note had it.
- **3, how the camera picks:** the AF module (section 4) keeps a window on the 39 x 27 point grid, {u16 rows, columns}
  at **0xa33ca38e**, written by **0x60903e88** from 0x60a3cd1e (settings block +62 = 100) or 0x60a3cd4a (200, the
  tele-converter), row = the block's ratio. **0x60913aad** turns it into columns 19 -+ n/2 and rows 13 -+ n/2, for the
  code that picks points (0x609122c4, 0x609123e8, 0x60912801, 0x6091356d, 0x6091407e, 0x6095c72b). The list of in-focus
  points then goes to the display (0x60907645 -> 0x60046885, area numbers 0..1052, count at 0xa320e766): On2's squares.
  Since cb7 the module's ratio is the crop's base, so the window was the base's, bars included. The focus itself could
  be picked there too, not only the squares.
- **cb5's conclusion was wrong:** "the AF module spreads its grid over its frame, so fewer rows made each row a bigger
  step". It is a window of fixed points: 1:1 is 29 columns, 29/39 of 4:3's width. cb6 put the base's grids back and the
  offset stayed; cb7 (the module's ratio) and cb8 (the box row 0x60046a03) removed it.
- **Fix (`cr_afw`, `.hook_cgw` 0x60903ff5, 5 B, stock `3c 20 1e f0 60`, -> .ext4, section 4 to section 4, no gate):**
  after the photo branch's table read, the crop's own size: XPan 13 rows, 21:9 15 rows, 5:4 35 columns; with the
  tele-converter 7 rows / 17 columns: the points of the target area above. The crop is known from `cr_afr`, which `cr_afi`
  writes with the ratio as read. SH2's own step after it (23 rows at 4:3) is kept. Movies take another branch.
- **om-emu runs this code:** 0xa33ca38e is 13 x 39 / 15 x 39 / 27 x 35 at XPan / 21:9 / 5:4, 7 x 19 / 7 x 19 / 13 x 17
  with the tele-converter, 23 x 35 at 5:4 in SH2; 1:1, 16:9 and 4:3 as before. The target stops at the strip's edge
  with the tele-converter and in SH2; Cross, Middle and Large too (XPan, tele-converter).
- **The fourth reader:** 0x61290b62 (lookups 0x61290b94 / 0x61290c92, from 0x61187a80) compares a place on an 11-column grid (index / 11)
  with the table's columns and rows, so it does not follow this camera's 39-column grid at any ratio. It gets the
  base's key from the spec, never one of ours. Left on the stock table.
- **Tests:** `crop-af-target-with-the-tele-converter`, `crop-af-target-with-the-tele-converter-5-4`,
  `crop-af-target-in-sh2-5-4`, `crop-af-points-kept-to-the-strip`, `crop-af-points-with-the-tele-converter`,
  `crop-af-points-in-sh2`; `crop-af-target-half-size-area` has the new keys. All seven pass; `--without` the
  build before (b3957d7): all caught.
- **Camera test (owner, 2026-12-22, `0.42-cb16`, flashed): passed.** With On2 and All, focus is normal at 4:3; at XPan and 21:9
  the squares and the focus stay in the strip with an object only in a bar, and it focuses near the strip's edge; with the Digital
  Tele-converter a small target stops at the strip's edge and focuses there; at 5:4 in SH2 the target stays in the frame.
  Log: "nothing unusual", 77 photos. The SD card build of this code was not on a camera.
- **Full suite** on c8cb6ee (in eight parts, `--only`): 474 of 475 pass. `shading-matches-the-model` ran over its 300 s limit, on
  its own too; without the limit `research/shading/emu_check.py` is bit-exact, 23 of 23, in 317 s here, and in 309 s on the build before
  (b3957d7) with the same step counts: the machine's speed, not this change. `sdcard41_test.py`: 18 pass.
- **Not seen in om-emu, camera only:** where the camera focuses with All or a large target at the strip's edge, and On2's squares (om-emu has
  no autofocus); SH2 shooting; the state in which 0x60913b13 widens a window
  narrower than the base's by a point each side (stock, as at 1:1; its conditions are not traced).
- **Space:** .ext4 1444 / 1776 B, .ext12 127992 / 131072 B.
