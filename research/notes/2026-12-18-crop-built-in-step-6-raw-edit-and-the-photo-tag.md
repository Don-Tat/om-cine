---
date: 2026-12-18
status: camera-tested
areas: [crop]
branch: feature/crop-built-in
issues: [204]
---

## Crop modes built-in, step 6 (cb9): RAW Data Edit offers the crops; the crop named in the photo (camera-tested, cb9 + cb10)
- **Owner, 2026-12-17 / 18:** RAW Data Edit offers the crops ("yes"); a tag other apps can read ("Do it"). The phone
  app's live view (crops shown in 4:3's shape) left as it is for now.
- **RAW Data Edit / JPEG Edit.** Their aspect settings are 510 and 511. Validator records 0x6061c50c / 0x6061c520 have
  269's layout ({u16 sid, 0x80, list, ..., u16 count at +12}; stock list 0x60616aa8 = 1, 3, 2, 4, 9, count 5); no rule
  set names them. The edit menus draw the value from picture lists {u32 0x12, sid, list, count}: 82 x 62 at 0x616462e8
  (records 0x61646760 / 0x61646808), 100 x 76 at 0x61647330 (0x61647618 / 0x616476c0); 5 x {u32 value, u32 picture},
  values 1, 3, 2, 9, 4. crop.py points both validators at cr_vlist (1, 3, 2, 4, 9, 5, 6, 7, count 8) and the four
  records at copies with 5 / 6 / 7 added (cr_rl0 / cr_rl1, .ext12): 82 x 62 our labels CR_IC2 0x7d40 + 0..2
  (mkicons crop_raw_edit_streams, cr_ent 9..11, descriptors and streams in .ext15, written by crop.apply_ext15 after
  .ext15 is placed), 100 x 76 the strip's CR_IC0 + 0..2. Picture ids 0x7f60.. were taken (rgbcurves CVI0); 0x7d40 is
  free among picture ids (0x7d00..0x7d5f are also setting ids: another space). 8 patch sites, no hook.
  Not traced: the edit's own development path (0x618e4946 / 0x618e786e) with a crop picked; camera test.
- **The photo tag.** The code block is full (GUIDES.BIN 16428 / 16448), so the field is written by flashed code:
  cr_xmp (.ext15), `call cr_xmp,[d2,d3,a2,a3],28` from editor.s s_xmp after the block's xb_xmp (also with no block),
  d2 = the JPEG's packet copy. With CR_A1 5 / 6 / 7: finds `xmp:Rating="` (first 600 B) and the tail
  `/>\n </rdf:RDF>\n</x:xmpmeta>\n` before the end marker, writes ` cad:Crop="5:4"` / `"XPan"` / `"21:9"` in front of
  the tail, with the namespace first when the tail follows the Rating directly (no look fields), and moves the tail
  right over the blank padding; nothing when the padding is short or the packet is not one it knows. Log: "; photos
  tagged N". crop.py checks cr_xns against docs/xmp-fields.json's namespace. Not a field of the look's set (no version
  change); docs/FORMATS.md "The crop (cad:Crop)". LookLab: a packet whose only cad: field is Crop has no look.
- **Tests:** crop-raw-edit-offers-the-crops (the validators, the four lists, the labels as drawn through ar_ic),
  crop-tag-in-the-photo (direct calls: 5:4 / XPan / 21:9 with and without a look, just enough padding; nothing for
  16:9 / 4:3, short padding, an unbuilt packet; one run of the writer's hook at XPan). Both caught --without cb8.
  cb9 (b0d31588 + VERSION 7e8c7070): 45 related tests pass, static 8 pass, two builds the same sha256, LookLab 276 pass.
- **Test tooling on macOS:** passing the test list through `xargs` drops DYLD_* variables (system binary),
  so Pillow loses raqm and the tests' own drawings (mkicons) differ from the build's: picture tests then FAIL with a
  few bytes' difference. Run emu_test.py directly.
- **Left as they are:** photo-info aspect code 0x60c04e42 (crops written as 4:3; nothing found that reads it), the
  playback labels (they work through cr_ic; a clean-up for step 7), the live histogram (trimmed since crop round 5;
  checked again on the camera).
- **Camera cb9 (2026-12-18, owner: "test worked!"):** RAW Data Edit offers the crops and develops them (no freeze);
  an XPan shot (5184 x 1920) is tagged `cad:Crop="XPan"` (exiftool: Crop XPan); the live histogram at XPan covers the
  strip (debug log "histogram area 800 x 600, trimmed 5"; cb8's showed 0 x 0). **Wrong:** that RAW developed to 21:9
  (5184 x 2224, maker note 7 7) was tagged "XPan": cr_xmp read Image Aspect, not the photo's.
- **cb10 (emulator only):** the crop is the photo's own. The XMP writer 0x60455cfa is called with a0 = the
  photo-info block its caller gave the Exif writer 0x60454b84 (callers 0x60558a64 shooting, 0x618e2b90 / 0x6191eff6
  the edits); the IFD writer 0x6045523d copies each tag from a0 + its table entry's offset, and the maker note's
  AspectRatio (0x1112, 2 bytes; entry 0x6062b8b0, in the ImageProcessing lists 0x6062cb14 / 0x6062d298 / 0x6062d8b4
  at 0x60454e1a) is at +0x1dc6. Hook .hook_crx at the writer's entry (stock `2c ff 00 f0 51` -> cr_xsv, .ext1, keeps
  a0 in cr_xsp); cr_xmp reads +0x1dc6 / +0x1dc7, both must be 5 / 6 / 7 and the same. crop-tag-in-the-photo: the
  cases now set Image Aspect apart from the photo's bytes (developed 21:9 / 16:9 at XPan, bytes that differ, no
  block), plus the entry's run (keeps a0) and the hook site's (21:9 at XPan); om-emu does not step the ROM copy
  0x50002909 inside the writer, so the two halves run apart. Caught --without cb9; 45 related pass, static 8 pass.
- **Camera cb10 (2026-12-18, owner: "test worked!"):** an XPan shot tagged "XPan"; the same RAW developed to 21:9
  (5184 x 2224) tagged "21:9". Step 6 camera-tested. (A development to 16:9, no tag: emulator only.)
