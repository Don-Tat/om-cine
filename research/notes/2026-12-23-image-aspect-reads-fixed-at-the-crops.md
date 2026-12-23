---
date: 2026-12-23
status: camera-tested
areas: [crop]
branch: claude/project-thread-bwrc20
issues: [220]
---

## The stock reads of Image Aspect that were wrong at 5:4, XPan and 21:9, fixed (#220)
Follows [the list of every read](2026-12-23-every-place-that-reads-image-aspect.md). Camera-tested on `0.42-ia1`, except where it says so below.
- **The 8 faults are real in the stock code:** each read run directly in om-emu with 5 / 6 / 7 saved gives no area or
  skips the scaling; the stock ratios are right. Test `crop-in-the-stock-reads-of-image-aspect` (caught without the fix).
- **Area choices of the position guide and sequential shooting** (0x611e429e, 0x611eabe5, 0x611d5187, 0x6122bc2d,
  0x6122c2ba, 0x6122c348): each compares the ratio in code, there is no table to add a row to. Hooks `hook_rg1..3` and
  `hook_rc1..3` on the read (`mov 269,d0; calls (a2)`, 5 B) go through `cr_rb`: 5 -> 1, 6 / 7 -> 3, as `cr_spec` does,
  because the AF coordinates at a crop are in the base ratio's space. The code is in `.ext12`.
- **`finishedAfUpdate` 0x60c0dfa0 (Magnify's place after AF):** jump table 0x60e905e4 rows 5 -> 0x60c0e22a, 6 / 7 ->
  0x60c0e283 (no code), and its read for output types 16 / 17 (call at 0x60c0e191) through `cr_fau` (`.ext4`).
- **A ninth, focus stacking's frame:** 0x61238902 writes a style at +2960 of the shooting screen from its read of 269
  (0x61238985), and 0x6117df23 takes the rectangle from table 0x603781d4 (10 x {u16 style, i16 x0, y0, x1, y1}; rear
  8..12, viewfinder 14..18; 0.86 of the picture). The crops got the base's frame: at XPan rows 83..516 round a strip of
  rows 134..465. Now `cr_gvs` on that read and `cr_fst` give the crop its own style, and crop.py 4d reads the table from
  `cr_fss` with 6 rows more: rear XPan rows 157..441, 21:9 134..464, 5:4 columns 127..770; the viewfinder the same way.
  Tests `crop-focus-stacking-frame-in-the-strip` and `-in-the-viewfinder` (both fail without the fix). Whether the
  stacked picture is cut to exactly that frame at a crop is a camera question.
- **Of the 20 unsettled reads, 15 are settled** (reasons in `tools/test/aspect_reads.tsv`). One loses a detail and is left:
  Grid Settings > Color of Preset draws the ratio's faint edge lines behind the colour boxes (0x611f9182, style list
  0x61577154); 5..7 draw none.
- **Still `check`, 5 reads:** 0x61124e2e (aspect icon code), 0x611ca631 (`Digital_Shift_Viewer`), 0x611ebb74
  (`Lv_Control_Mode_Viewer`), 0x611f8a7d (screen picture 420), 0x612107d2 (screens 0x611cf971, 0x6128aa41). None ran
  while the items of the menu pages were opened in the emulator (not every page, one level deep). By the code a miss
  leaves a picture out or keeps a default; no crash path seen.
- **HDMI:** the emulator has no HDMI output, so only the read above was run. A camera on an HDMI screen has to show it.
- **Also seen right at XPan:** Keystone Comp. and the Image Aspect screen. Detailed Settings shows the 4:3 pixel count at
  every ratio, stock ones too.
- **Camera (owner, 2026-12-23, build `0.42-ia1`):** "dndt try hdmi cause i dont have it but eberything else worked well".
  The steps were: focus stacking's frame at XPan, 5:4 and 21:9 on the screen and in the viewfinder; the AF target with
  sequential shooting at XPan; Magnify after focusing off-center, viewfinder Style 1 / 2 too; 16:9 and 4:3 as before.
- **Known gap: HDMI is not tested** (the owner has no HDMI screen). Emulator only as well: the rear panel's position guide
  (0x611e429e, 0x611eabe5) and 0x611d5187, which no step asked for.
- **7 more places in the list (173 in all):** the scan did not know `add imm16,aN` (found in the review of the pull
  request). 0x60550213, 0x60554e4f, 0x60554f42, 0x60555042, 0x60555346, 0x605553db and 0x605555a1 add 269 to a pointer:
  offsets into a structure, not Image Aspect.
