---
date: 2026-12-18
status: camera-tested
areas: [buttons-dials, menus]
branch: feature/arrow-hold-functions
issues: [213]
---

## The arrows get their release and long press; Keystone Comp., Flicker Scan and REC leave the arrow list
- **Cause (om-emu, the key record in the debug log):** an arrow's release and long press (up 0x100000b / 0x100000c) do
  arrive in the button functions' states (0x59xx). Most of those states list no entry for them, or one without a
  handler, so nothing ran: Focus Stacking's state 0x5933, Multiple Exposure's 0x593e, AE BKT's 0x5929, CP's 0x593c.
  AF-ON's entries (0x1000033 / 0x1000034) are there. The 2026-11-21 entry's "the long-press event itself is never
  made" holds only for Keystone's own screen.
- **Change:** `dl_look` (the state walk's end, already Delete's way to AF-ON's entries) does the same for the arrows in
  0x59xx. Only for the arrow that opened the function (`ak_op`), so an arrow pressed while another button is held
  changes nothing. Not in 0x5916, where the arrows have a use of their own.
- **The seven copied event blocks are gone** (`ar_blk`, build.py's `REFS`: up / left releases for 0x5900, 0x5911, 0x5917,
  0x591b, 0x5927, 0x5936, 0x593a): the same handlers are reached by `dl_look`. `.ext12` is 3248 B smaller.
- **Off the arrow list** (`ar_list` 48 to 45 entries): Keystone Comp. (682), Flicker Scan (3428) and REC (44). Keystone's
  screen takes the arrows' presses for its own adjustment (0x5914), so an arrow cannot turn it off, with the change above
  too (om-emu; the same on the camera before it, #101). Record start accepts only the full-button list `0x612f45c8`. A
  stored one of the three reads as Off (`ar_rd`, from `sl_get`, which a press reads through too). The stored value stays.
- **Flicker Scan on up (camera, the build with the change):** it starts with a silent drive in S or M (OM's manual; the
  camera's help text names only S or M). A press or a hold of up does not end it. Delete does. Its screen uses arrows for
  the shutter speed (manual). om-emu shows no Flicker Scan screen in P or M.
- **Camera, the first build with the change (before the copied blocks went):** up = Focus Stacking and up = Multiple
  Exposure: a press turns it on, a second press off, a long press opens the settings. Up = AE BKT: held with a dial
  turned, the release closes the choices. Down = Focus Stacking: the long press works. Fn = ISO held, up tapped:
  nothing happens, and ISO's choices open on Fn's release.
- **Camera, the build without the copied blocks:** up = ISO: a press opens the choices, hold + dial changes the value (no
  choices shown, as on the base build). Up = Focus Stacking: the long press works.
- **Camera, before the change:** ISO, CP (press, and hold + dial) and Touch Lock work on up; REC does nothing; Focus
  Stacking's long press does nothing. Delete = Keystone: a press opens it, another closes it, a hold resets its values.
- **om-emu, up, the build with the change:** Multiple Exposure, Focus Stacking, ART, Focus and WB BKT: on, off, and
  settings on a long press. AE, FL and ISO BKT, CP, RAW, IS Mode: hold + dial follows the dial and closes on release.
  One-touch WB, Test Picture, Touch Lock: active while held. View Selection, Preview, AF-ON, Subject Selection: no
  visible effect there, not judged.
- **Codes, read from the Fn picker in om-emu (title and help text):** 1356 Focus Stacking, 266 Multiple Exposure, 2136
  Digital Tele-converter, 682 Keystone Comp., 1468 Fisheye Comp., 475 AE BKT, 90 WB BKT, 140 FL BKT, 216 ISO BKT, 404
  ART BKT, 856 Focus BKT, 69 AF-ON, 3462 CP, 157 IS Mode, 452 View Selection, 3279 Test Picture.
- **Open:** the functions the arrows never offered (High Res, Live ND, Live GND, HDR, Magnify, Multi Function) may work
  now, not tried.
- **Tests:** `arrow-long-press-opens-the-function-settings`, `arrow-release-ends-the-function-press`,
  `arrow-release-closes-the-dial-choices`, `arrow-with-a-removed-function-reads-off`, `static:arrow-lists`: pass, base
  `caught`. `arrow-release-ends-the-iso-press`, `arrow-press-during-a-held-button-changes-nothing`: pass, on the base too.
