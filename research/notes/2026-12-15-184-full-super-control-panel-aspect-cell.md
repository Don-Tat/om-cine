---
date: 2026-12-15
status: emulator
areas: [crop, bugs]
branch: fix/issue-184-aspect-scp
issues: [184]
---

## #184: the full Super Control Panel's Image Aspect cell empty at 5:4 / XPan / 21:9 (emulator; camera test pending)
- **Issue #184 (htreguier, v0.41.1):** with one of the new ratios set, after a half-press the Image Aspect box of the
  Super Control Panel on the rear screen is empty; in the viewfinder the panel shows the ratio. No log or settings.
  The owner could not reproduce it on their camera.
- **Which panel.** The OM-3 has two: the **LV Super Control Panel** (OK during live view, rear screen or viewfinder;
  GUI state SS_MENU_LV/ID_ST_MENU_DTL_SCP) and the **full Super Control Panel** that the rear screen shows instead of
  live view in "viewfinder photography" (the manual's p. 88; the camera's default with the monitor closed against the
  body, switched with the LV button: MODE_LV_STATE, setting 452). The full panel is drawn on the shooting screen
  (SS_COMMON/ID_ST_CA_REQ_DISP); OK on it opens the LV panel's cursor. So the reporter's "rear screen" panel is the
  full one, and a camera kept on live view on the rear screen (as the owner's) never shows it.
- **Cause (analysis, then emulator).** The LV panel's aspect cell (0x611d8456) reads 269 at 0x611d8467, one of
  crop.py's GV_SITES, through cr_gvl (5 -> 1:1's slot, 6 -> 16:9's, 7 -> 3:2's), and cr_ic shows our picture in the
  slot. The full panel's cell is another function, 0x611e26e4 (registered from 0x611df7dd): it reads 269 through the
  settings object (`call 0x60b8696a`, then `mov 269,d0; calls (a2)` at 0x611e2702) and looks the value up in a list
  of its own, 0x615582b4 (5 x {u32 value, u32 slot}: 1->1, 2->2, 9->3, 4->4, 3->5), with 0x611c776b
  (`mov 0x615582b4,a1` at 0x611e270d, `mov 5,d1` at 0x611e2713). 5 / 6 / 7 are not in the list, so the cell draws
  nothing. The list's only other copy is the LV panel's 0x61553c48 (a byte search for the five pairs).
- **om-emu.** om-emu's monitor sits at the selfie position (its A-MONPINS-1: pins 0x2403 / 0x2402 / 0x2401 at
  0 / 1 / 0), where the rear screen shows live view. `sw:fw_2403=1` (new session_ed1.mjs token: one of om-emu's
  switches set) before the first wait puts it in the normal position, and the rear screen shows the full panel.
  There, on main 0773555f's build: XPan picked through OK, then a half-press: the cell empty (pcdump at 0x611e2707:
  the read gives 6); with the cursor open it shows XPan (the LV panel's code).
- **Fix (data only, no new code or hook).** `cr_spt` (.ext12, 64 B): the stock five pairs plus 5 -> 4, 6 -> 5,
  7 -> 2 (1:1's, 16:9's, 3:2's slots, as cr_gvl answers); crop.py points 0x611e270f at it and sets the count byte
  0x611e2714 to 8. cr_ic then swaps the slot's picture for ours as on the LV panel (GUI class 1). Patch sites
  0x611e270f:4 and 0x611e2714:1 added to tools/test/hooks.json; static_check all pass (section-order: the function is
  in section 7, the list in section 6). Before the start-up restore (cr_on 0) a crop value would show the borrowed
  slot's stock label (16:9 at XPan) instead of an empty cell; the restore runs at the first GUI state change, so this
  is not expected to be seen.
- **Test** `crop-full-scp-cell-shows-crop-label`: full panel, XPan / 21:9 / 5:4 picked in turn and a half-press after
  each, a label in the cell (`expect:ink:460,460,670,520`, between the row lines at y 455 / 525); then 16:9 after XPan
  (the slot XPan borrows) draws a label and the frame differs from XPan's. Passes on the fix; on main's build it
  fails at the first check (`caught`). Emulator screenshots of the fixed panel: XPan, 21:9, 5:4, 16:9 each in the cell.
- **Open:** the owner's camera test with the monitor closed (full panel on the rear screen).
