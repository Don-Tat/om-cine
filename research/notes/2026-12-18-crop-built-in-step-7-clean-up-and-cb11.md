---
date: 2026-12-18
status: camera-tested
areas: [crop]
branch: feature/crop-built-in
issues: [204, 214]
---

## Crop modes built-in, step 7 (cb11): clean-up, main merged, camera-tested
- **Owner, 2026-12-18:** "Start step 7". Nothing to remove: every crop.s label is still read (checked one by one
  against firmware/, crop.py, build.py, editor.ld, emu_test.py). The labels keep borrowing stock slots (cr_gvl /
  cr_ic): it works, and own slots would change nothing visible. Docs: USING.md "Crop modes", ROADMAP.md,
  DEVELOPER_NOTES.md, the area summary `areas/crop.md`. `firmware/VERSION` back to main's (50003d92). Full suite on
  50003d92: 451 pass, 0 FAIL.
- **main merged in** (a063a949: #200, #211, #212). `hooks.json`: 0x61551108 dropped (the column update switch entry's
  new pointer 0x60f50aec has the stock's low byte ec; d29d1cdb). `border-preview-grid-read-asks-only-what-it-needs`
  counted 27 reads, not 26, on the merged build only (main alone 26, the branch before the merge 26), even with the
  fixed wait; probes: idle 30 on all three, a longer menu window 39 vs 38 (one more screen update in the window; the
  bug the test guards against gives 52). Owner: "allow 26 or 27": `expect:count:PC=N..M` in session_ed1.mjs
  (0ef9adb4). Full suite on 0ef9adb4 (firmware of a063a949): 478 pass, 0 known, 0 FAIL.
- **cb11** (0ef9adb4's firmware, VERSION "v0.42-cb11" for the package only; firmware, GUIDES.BIN and its own CODE.BIN:
  cb1..cb10 had no CODE.BIN, the card kept the one there). **Camera (owner): "Yes, all good"**: the crops in live view,
  frame lines, the focus target, XPan after a restart, the Border band only over live view (#207 merged in); XPan shot
  tagged "XPan", its RAW developed to 21:9 tagged "21:9".
- **Found on cb11 (not fixed here):** that 21:9 development with a film's Border got the band at XPan's edges (about
  152 rows in): `cr_bdc` sizes the painted area from Image Aspect (CR_A1), not the development's aspect (510 / 511).
  So since crop round 7 (2026-11-18), for the stock ratios too; shading uses cr_bdc as well. Owner: "pass the border
  fix to cad to open as a new issue in github. I will fix it later." Opened as #214.
