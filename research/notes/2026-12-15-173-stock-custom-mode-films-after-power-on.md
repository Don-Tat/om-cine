---
date: 2026-12-15
status: emulator
areas: [films, custom-modes, bugs]
branch: fix/c-mode-film-star
issues: [173]
---

## #173: a custom mode saved on stock firmware lays its own Color Profile values over the films after a power-on (emulator only, camera test pending)
- **Report (htreguier, v0.41.1-sd, no debug log):** C1..C5 saved on stock 1.1 with OM-recipes Color Profile changes.
  After flashing, a power-on in C1..C5 showed some films (1, 2, 6, 7) with a '*' on Saturation and the recipe's
  saturation; a reset of the row lasted until the next power-off. A power-on in P/A/S/M, then a turn to a C mode:
  fine. They also say a film reset once in P/A/S/M cured it for good (not explained by the cause below).
- **Such a custom mode is untrusted (per-mode settings p1):** no films of ours (no OM3C flag), so `ss_post` puts the
  films on COLOR 1..4 back (`rc_put`, mask 0x0f) at every entry, over the camera's own recall of the mode's saved
  COLOR values. The camera recalls them at a live turn before `rc_go` (1440), so turns were always fine.
- **Power-on order (camera logs, k4 and DS1 #54):** the first look after a power-on runs while the mode's code still
  reads 0 (`cm_gnow` falls back to the dial, CADLOG "(dial position 7)", e.g. v0.41.1-sd test 1), i.e. before the
  camera has applied the mode (DS1: in that state the camera still holds the old mode's settings). om-emu instead
  reports the real code at once (its early load even reads P's code 1 with the dial on C1: `el_g` 5).
- **Cause (code + emulator):** the first look puts the films back, the camera's recall then lays C1's own values over
  them, and the look at the real code (1440, or none) found the same group (`cm_go`: nothing) and the same set
  (`ss_post`: `ss_cur` = group, mask 0): nothing was put back. COLOR k on a film whose saved C-mode values differ
  shows them with a '*' (only Saturation when only saturation was changed), until the next live turn.
- **Emulator set-up (om-emu 88e6502):** the camera's settings store holds COLOR k's saturation as words at
  0x629535a4 + 48k (live copy, halves, at 0x629599a2 + 24k; a poke of the halves alone does not last). A stock
  Assign = Assign before the first half-press on a blank camera (no films block yet, so `cm_rec` keeps no films). The
  power-on order is poked as `live_turn` does, plus `cm_init` 0: code 0, dial C1, a first look due, then `mode:7`.
  Stock firmware (decoded main) with the same NV file confirmed C1 keeps the poked values at Assign.
- **Fix:** at the end of a look whose code was the dial's (`cm_code` >= 0xC0, only a first look gets there) in an
  untrusted custom mode, `rc_go` sets `ss_cur` = 0xff, `rc_pend` (gx_map retries until the real code) and `rc_fb`;
  the look at the real code is then a new entry into the set: its films put back (`ss_post`, mask 0x0f), no switch
  (same group). While `rc_fb` the wait sets no `lv_hold` (the films shown are the mode's). `.ext12` +72 B (130000 of
  131072). Behaviour as documented for custom modes without films of ours (put back at every entry).
- **First try (b288972) did the second look for every set:** 25 suite FAILs (rows "kept over a power cycle", border
  band, Film ISO, film kept with no half-press). In om-emu the first look also often runs on the dial (no manager
  handle yet), and the second look's `ss_get` read a trusted set's kept rows over newer changes. Trusted sets (P
  group, custom modes with films of ours) hold their films' values in the camera, so they need no second look.
- **Test `stock-custom-mode-film-put-back-after-power-on`:** COLOR 1 saturation (made-up 2,1,0,-1,...) assigned to
  C1 the stock way, FILM 1 (Portra 400, red -1) on COLOR 1 in P, then the camera-order power-on: setting 928 = -1.
  `--without` main 1f343d8: `caught` (928 = 2). Fixed build: pass.
- **Camera-only:** whether the camera writes 1440 when its code arrives after a power-on (the retry covers both), how
  long the code stays 0, and the reporter's "reset once in P cures it" remark.
- **Camera (owner's OM-3, 2026-12-15, test build v0.42-cm1 = this branch + its name): "it works"** (camera-tested:
  power-ons and dial turns with the owner's custom modes saved with Caduceus, C1 Hold, C2 / C3 Reset, each its own
  film, no film with changes in the log). The fix's own case, custom modes saved on stock firmware, waits for the
  reporter's camera.
