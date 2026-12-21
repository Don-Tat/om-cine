---
date: 2026-12-21
status: emulator
areas: [film-rolls, stock-reuse]
branch: feature/remove-film-rolls
---

## Film Rolls taken out of main: the firmware, its card file, its tests and LookLab's part (emulator only, camera test pending)
- **Why:** the owner no longer uses Film Rolls (2026-12-21: "we don't use that feature anymore"; "lets work on taking
  film rolls out"). It had been out of the releases since v0.41-beta5 and only switched on with its card files in
  `OM3MOD/FILMROLL/`. It was also in the way: in the merged layout of #215 and #222 our flashed picture getter `ic_get`
  lands 12 bytes into a 16-byte cache line, and the card block's `fb_hook` refused its 5-byte jump there (result 3), so
  `film-roll-end-slip` and `film-roll-no-film-window-during-a-roll` failed and would have blocked every pull request
  after them.
- **Removed from the firmware:** `firmware/src/frcard.s` (the flashed part: the `FILMROLL.BIN` loader `fc_load`, the
  stubs `fc_hp`, `fc_fix`, `fc_idle`, `fc_upd`, `fc_shot`, `fc_lk`, `fc_txt`, `fc_rel`, `rl_vg`, and their data in
  `.ext4` / `.ext15`), `firmware/src/frblock.s` (the card file), and its makers `firmware/mkrollpath.py`
  (`ROLLART.BIN`), `firmware/mkscreens.py` (`SCREENS.BIN`), `firmware/mkwindow.py` (`WINDOW.BIN`). Their call sites:
  `lg_pr` (through `pi_fchp`, which now calls `pk_hp` then `pi_hp`), `lg_wk`, `lg_now` (now calls `pi_txt` itself),
  `sx_set` (the film / ISO lock for settings 901 and 6), `ex_hook`, `rc_go`, and the jump to `fc_upd` at the end of the
  shooting screen's updater chain (`pk_si` now ends with the 6 bytes `.hook_si` replaced and `si_back`). Linker symbols
  only the card file used went too (`pk_gate`, `gp_ret`, `gui_disp`, `gd_ret`, `mx_ret`, `pk_ret`, `rel_ok`, `FRTAG`,
  `rlv_back`); the OpenVG entries in `editor.ld` stay (level.s and hvbars.s use them).
- **Hooks back to stock:** `.hook_rv` (0x610cd5c4, the GUI variable setter's start, 7 B `92fca0e4f63660`) and
  `.hook_rel` (0x60b0cdad, ctrlRelease's call of isCtrlReleaseEnable, 7 B `dda6defdff000c`). The new build has the
  stock bytes at both. `tools/test/hooks.json` lost its two entries, edited by hand (removals only, no new hook or
  patch site), and `static_check.py` passes. The card block's own run-time hooks (`fb_htab`: the key handler
  0x610beb1a, the Color Creator renderer 0x610507ba, the table post 0x6119a06b, `ic_get` and others) never were
  flashed, so nothing of them is left.
- **Space freed:** `.ext4` 1720 -> 1308 B, `.ext11` -16, `.ext12` -32, `.ext13` -64, `.ext15` 130816 -> 130688 B (main
  01953210 against this branch's build). `ic_get` stays at 0x60f4afc0 here.
- **Kept:** Film ISO (`isocard.s`, `isoblock.s`, `CODE.BIN`). Its card code still includes `frsyms.inc` (FV0, NF), which
  `build.py` now writes just before linking `CODE.BIN`; the shared `link_block` stays. The debug log keeps peaking's and
  Film ISO's lines; only the "Film Roll card file (1 = loaded)" line and the block's own lines are gone.
- **Tests:** the 31 `film-roll-*` boot tests and the three direct ones (`film-roll-number-only-on-the-shooting-screen`,
  `film-roll-log-line-at-the-rewind`, `film-roll-burst-stops-at-the-roll-end`) removed with their helpers and card
  fixtures; nothing added to `KNOWN_FAILURES`. Static checks and the related tests (Film ISO, peaking's PEAK icon,
  screen info, the debug log) pass on this branch's build; the full suite's result is in the pull request.
- **LookLab:** the Export › Film Rolls switch, each film's Film Roll section, the shelf, the `ROLLART.BIN` export and
  the canister code (`roll.ts`, `rollart.ts`, `rollshelf.ts`, `scripts/rollglyphs.py`, `data/rollglyphs.json`, their
  tests) removed; a saved look's old `roll` field is ignored when read.
- **Docs:** `FILM-ROLLS-ROADMAP.md` removed; `ROADMAP.md`, `docs/FILM_SIMULATION_ROADMAP.md`, `docs/USING.md` (an old
  `FILMROLL` folder can be deleted), `docs/FORMATS.md`, `docs/DESIGN.md` and `research/TESTING.md` updated.
- **Where the old code is:** `main`'s history up to 01953210 (the last commit with Film Rolls), the released
  v0.41-beta2 to beta4 packages (`releases/v0.41-beta2..4`, whose card files and `patch.json` are unchanged, so
  `patch.py --release` still rebuilds them), and the research entries tagged `film-rolls`. A comeback would be a new
  pull request, with its own hook review.
