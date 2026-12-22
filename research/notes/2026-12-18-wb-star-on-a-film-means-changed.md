---
date: 2026-12-18
status: camera-tested
areas: [tone-colour, bugs]
branch: feature/wb-star-208
issues: [208]
---

## The WB '*' on a film means changed (camera-tested)
- **Report (#208):** the WB screens show a '*' whether or not a shift was changed, also on Natural.
- **Cause on a film (om-emu):** the camera has no "changed" flag. It draws the '*' when a mode's A-B or G-M is not 0,
  and `fw_get` gives a film's one shift for all 13 modes. The panel and the shooting screen do not read through
  `fw_get`: they read display values 39 (A-B) and 132 (G-M), the camera's own shift. So they showed no '*' on a changed
  film, and one on an unchanged film when the camera's own shift was not 0.
- **Natural (om-emu):** no fault found. With its own shifts at 0 there is no '*', also straight after a film. With its
  own Auto at A1, only Auto has one. `gr_flag` is clear after the WB Compensation row is left by MENU, OK, half-press
  and Creative Dial. A '*' there is a stored value, likely from v0.40.1 to v0.40.3-beta3. The FAQ says how to clear it.
- **Fix:** `fw_dif` compares the slot's shift with the film's record (with 0 without a film; off counts as 0).
  `fw_star` adds "only the mode in use" (1578). The camera's own checks still pick the glyph: they take A-B or G-M, so
  the A-B read answers for both and the G-M read is 0.
  - WB menu, the list: `fw_get` answers with `fw_star` when the reader's own return address is 0x611d2234, 0x611d223f,
    0x611d238d or 0x611d2398. The same readers (MDR 0x611d2876, 0x611d28c2) also give the values shown.
  - WB menu, the WB row on the left: `.hook_wbt`, 12 bytes at 0x611d1efd, to `fw_ttl`.
  - Panel (0x611d7c69, 0x611d7c76) and shooting screen (0x61234e87, 0x61234e94): the reads of 39 and 132 go to `fw_dst`.
    It gives the stock read in video and until the films are in (`cm_init`, or `el_hold` after the early load).
  - By analysis only, not seen running: the same reads at 0x611d38d7, 0x611d38e4, 0x611dd3ea, 0x611dd3f7, and the icon
    builders' reads that return to 0x612ce53e, 0x612ce579, 0x612d0115, 0x612d0150, 0x6120093d, 0x61200951.
- **Left as stock:** the title of the fine-tune screen ("WB Auto* B5, 0", scene 498, glyphs 11223 / 11240). The code
  that picks the glyph was not found. The values are read with MDR 0x611b2139.
- **Seen, not changed:** in om-emu's video position the WB menu uses the stills ids, so a shift changed there on a COLOR
  goes into the COLOR's slot. The build without this fix does the same.
- **Start-up:** a first version ran `fw_dst` while the films loaded at the first half-press.
  `film-wb-code-waits-for-the-first-look` caught it, and the `cm_init` check came from that.
- **Tests:** the seven `wb-star-*` tests. Five fail on main f3858b3. `wb-star-none-on-natural-after-films` and
  `wb-star-on-the-video-panel-as-stock` pass there too: they guard what stays as it was.
- **Camera 2026-12-19, SD card build (package 24a8ee2d…03bb):** all as intended. An unchanged film has no '*' on the
  shooting screen, the panel, the WB menu or in the viewfinder. One step stars the mode in use only, and a step back
  clears it. A COLOR without a film does the same. A starred mode on Natural loses its '*' at 0, 0. Start-up at the rear
  screen and at the viewfinder, video, and a photo on a film with a strong shift were as before.
- **Camera 2026-12-21, flashed build (`v0.42-c3`):** no '*' after one step on FILM 1 (G-M -1, WB Auto).
- **Likely cause (emulator only):** the flashed build loads the films from camera memory at the power-on and sets
  `el_hold` until the first shutter event. `fw_dst` gave the stock read all that time, so a shift changed before a
  half-press got its '*' in the WB menu only, not on the panel or the shooting screen. After a half-press all had it.
- **Fix:** `fw_dst` answers as soon as the films are in, also while `el_hold` is set. It only reads, in the task that
  made the early load. Test `wb-star-before-the-first-half-press`: caught on the build before it. Camera test pending.
- **Debug log:** NOW has a line while on a COLOR: `WB star: A-B -4, G-M 0; film A-B -5, G-M 0; changed yes; last on a
  screen: yes`. The first pair is the slot's shift, `changed` is `fw_dif`, and the last field is `fw_dst`'s last answer
  (`camera's own`, `no`, `yes`).
