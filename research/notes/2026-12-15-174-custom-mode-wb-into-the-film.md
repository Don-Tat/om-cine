---
date: 2026-12-15
status: emulator
areas: [films, custom-modes, bugs]
branch: fix/c-mode-film-star
issues: [174]
---

## #174: a custom mode's own WB went into the film on screen at a turn (emulator only, camera test pending)
- **Report (htreguier, v0.41.1 / -sd, no debug log; same camera as #173):** C1..C4 saved on stock 1.1 with WB Sunny
  5300K. In C1, on FILM 1 (WB Auto), a turn to C2 gave FILM 1 Sunny and a '*'; it stayed in every C mode, not in
  P/A/S/M. Films 1..5 only: on a film of COLOR 2..4 a turn brought the camera back to COLOR 1 (FILM 5), the mode's own
  picture mode (the camera sets it at a turn with no 901 write, #54 DS3d).
- **Cause (code + om-emu):** a custom mode without films of ours is put back at every entry by `rc_put`: the 18
  Color Profile settings only. The camera's recall also brings the mode's WB (1578 / 107), and nothing gave the film
  its own WB back (only `fl_set` -> `fw_apply` at a pick, and `fw_nf` for a new film set). The film then ran with
  the mode's WB (the live '*', `ex_live`), and the next pick away saved that WB into the film's EDITS record
  (`fw_keep` -> `fl_sw`). P/A/S/M show it clean: the P group's own EDITS image (`ss_ed`), as in #173.
- **om-emu (88e6502) shows it without pokes for the turn:** WB mode is setting 1578, its store word at 0x62953fcc
  (the store is a flat u32 table: setting N at 0x62952724 + 4N; 107 Custom WB K at 0x629528d0 read 5400). Sunny = 6
  (table 0x615d1944 index 1). C1 assigned the stock way (before the first half-press, `cm_rec` keeps no films) with
  the word poked to 6, P back to 0; FILM 1 in P; `mode:7`: main 1f343d8 left 1578 = 6 under FILM 1, and a pick away
  and back gave "Films with changes: 1".
- **Fix (with #173's, branch fix/c-mode-film-star):** `rc_go` notes the COLORs `rc_put` put back (`rc_wbm`) and then
  calls `fw_nf` with them: when the camera is on one, that film's WB (slot +34..+37) goes to the camera
  (`fw_apply`, manager handle `rc_in`), as at a pick. Trusted sets (P group, custom modes with films of ours) are not
  put back and keep the WB the camera recalls (theirs is the film's already). `.ext12` 130048 of 131072.
- **Behaviour change from v0.41.1 (owner, 2026-12-15: "Yes, film's own WB"):** on a film, a custom mode without films of ours now shows the
  film's WB, not the WB saved in the mode. COLOR k on its own settings keeps the mode's WB, as before.
- **Test `stock-custom-mode-film-keeps-its-wb-after-a-turn`:** after the turn 1578 reads 0 (Auto), and a pick away
  and back leaves no film with changes; WB line "Auto".
- **Camera-only:** the camera's own picture-mode change at a turn (om-emu keeps the picture mode), the WB screen's
  look after the write.
- **Camera (owner's OM-3, 2026-12-15, test build v0.42-cm1 = this branch + its name): "it works"** (camera-tested:
  power-ons and dial turns with the owner's custom modes saved with Caduceus, C1 Hold, C2 / C3 Reset, each its own
  film, no film with changes in the log). The fix's own case, custom modes saved on stock firmware, waits for the
  reporter's camera.
