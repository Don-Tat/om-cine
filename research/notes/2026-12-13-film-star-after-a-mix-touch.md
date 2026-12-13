---
date: 2026-12-13
status: camera-tested
areas: [films, bugs]
branch: fix/film-star-mismatch
---

## Film '*' only while the film is not picked: fl_fch compared the wrong bytes after cv_jset

Owner, camera, v0.41.1 SD card build (2026-12-13): in the Picture Mode list FILM 1 showed "FILM 1*" while FILM 2 was
on, and no '*' once FILM 1 was picked. The debug log on FILM 1: "following its film's built-in: curves yes, mix no",
the mix values the same as the film's built-in. So the film's colour mix had been changed and changed back.

**Cause (emulator, a probe build):** `fl_fch` (editor.s) decides a film's '*'. On its COLOR it asks `fl_live`; off it,
it reads the film's saved changes (the EDITS image at P+TORG+TWO, in a1), then `nf_cur`, then `cv_jset` (rgb-curves:
saved curves / mix that differ from the film's built-in), then compares the saved record's bytes 0..62 with the film
as built. `cv_jset` (`ck_jset`) calls `ck_cmp`, which moves a1, and `fl_fch` went on to add record j's offset to that
a1: the 63 bytes it compared were not the saved record. `ck_cmp` runs only for a part that does not follow the film's
built-in, so a film whose mix (or curves) was touched got a '*' whenever the bytes there differed, which they do for
a film with its own curves, mix and grain (the owner's films; the probe saw byte 0: 5 where the film has 0). The
standard films without curves happened to compare equal, so earlier tests never saw it.

**Fix:** after `cv_jset`, a1 = P+TORG+TWO again (2 instructions). Test `film-mix-touched-back-no-star`: FILM 1 with
built-in curves, mix and grain (CURVES_F1, made-up values), a Mix click and back, then FILM 2: the list's FILM 1
cell has no '*'. Without the fix: caught (the star's box has ink). The debug log's "Films with changes" line said
"none" in both builds, so the test checks the screen.

Camera-tested 2026-12-13 (owner, SD card build film-star-1, the loader log "2c939271"): "it works".
