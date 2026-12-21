---
date: 2026-12-19
status: camera-tested
areas: [films, bugs, tooling]
branch: feature/imaging-perf
issues: [216]
---

## A film reset saved the film's settings as the COLOR's own (fixed, camera-tested)
- **Seen on a camera** (build `out-perf-9` of this branch, never released): FILM 1 reset with OK held, then COLOR 1 had
  FILM 1's settings.
- **Cause:** `livetone.s` had `.set TW_LEN, 512`. `editor.s` already has `TW_LEN`, 1648 (the EDITS image). Each use in
  the assembler gets the value above it, but `build.py` reads the symbol table, which holds only the last one, and
  hands it to the card's code block. There `xb_lkh` sets the "no capture" flag at the image + `TW_LEN` + 1 before a film
  reset. It wrote into the image instead, so `fl_sw` saved the film's values as COLOR k's own.
- **What else it wrote:** image + 512 and + 513 = record 7 (FILM 8), Lightness entries 8 and 9, set to 1. A FILM 8 with
  saved changes keeps that +1 until it is reset.
- **Fix:** the names in `livetone.s` are now `TWT_*`. `static:set-names` fails on a name with two values.
  `film-reset-keeps-the-colors-own-settings` fails on the old build and passes on the new one.
- **Camera (`out-perf-21`):** FILM 1 reset leaves COLOR 1's settings alone.
- **Not explained by this:** a camera restarted at a half-press from the Color Mix page:
  `2026-12-19-half-press-restart-from-the-color-mix-page.md`.
