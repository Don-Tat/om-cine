---
date: 2026-12-18
status: camera-tested
areas: [borders, bugs]
branch: feature/border-207
issues: [207]
---

## Border band only where the live picture shows (camera-tested)
- **Report (#207, v0.41.1 SD card build):** the band shows on the Device Connection screen.
- **Reproduced (om-emu):** on the rear super control panel with the monitor in its normal position (`sw:fw_2403=1`).
  Its GUI state is live view's own 0x0108. Its left grid line is an index-125 rect at least half the band's height,
  so `bl_band` took it for the frame line and drew the band over the panel.
- **Camera 2026-12-18, the first build (a583ff5):** Device Connection on a camera already set up for a phone shows a
  pink band: left, top and right, the text and the button bar over it. The fix did not work there.
- **Pink is the band's own white.** The page loads the menu color's palette (kind 8, palette 86 for pink), where the
  band's index 6 is the menu color. Index 127 is clear in every palette from 57 on, so the clears were not the cause.
- **Device Connection reproduced (om-emu):** the set-up camera's page is GUI page 159, panel 447. The first-time page
  (156, panel 444) is the only one om-emu opens by itself. With the choice at 0x6128074b / 0x6128079f / 0x612807dd
  patched to 159, and the state set to 0x0108 as panel 447 opens, the picture matches the camera's, on the build
  without the fix too.
- **Cause:** stock clears layer 0 as the page opens, and `bl_band` puts the band back after a layer-0 clear at state
  0x0108 (`bz_lvt`, for the viewfinder after a power-on). At state 0x0104 the band stays in the buffer stock does not
  clear. That the camera opens the page at 0x0108 is inferred from the match, not read from it. A set-up camera goes
  0x0c08 -> 0x0104 and then waits for the Wi-Fi chip (om-emu, the branch at 0x612807ea forced).
- **The panel on screen** is the u16 at 0x6037e8cc, set by the panel switch 0x61296e8e before its draws. Seen: 10
  live view, 11 recording, 329 menu, 444 Connection Setup, 447 Device Connection, 467 super control panel, 491 direct
  settings, 496 the WB strip, 500 Picture Mode.
- **Fix:** `bl_band` asks `bz_scr` at each rect. Panels 10 and 11 may have the band, 467 may not. Any other panel goes by
  the GUI state: parents 2 and 4 may, except 0x0403. Parent 1 is not enough, as the first build had it: the camera opens
  Device Connection there. On any other screen the band is not drawn and the rect runs as stock. `bz_off` first clears
  live view's band (`bz_lst`) and the page's (`bp_b`) from both buffers through the RECT port: stock clears only one, so
  the band live view left would stay in the other. The code is in `.ext15`.
- **Why not at the state change (`gx_map`):** the RECT port draws nothing outside the screen's own drawing, and a CPU
  clear there could run before a band draw still in the queue.
- **Sweep (om-emu, Border 0 / +3 / -3):** menu tabs, Wireless Shutter Setting, Connection Setup, Monitor Adjust, the
  super control panel, WB strip and playback with no picture, then back to live view. Every screen without the live
  picture matches Border 0, but for the '*' after COLOR 1. Against the build before, only the rear control panel changed. The
  viewfinder at Style 3 (Border 0 / +3): the same.
- **As before:** the WB strip (0x0417) shows no band, though the live picture is behind it.
- **Tests:** `border-band-not-on-the-rear-control-panel` (caught on the build before) and
  `border-band-not-on-device-connection` (caught on the build before and on a583ff5).
  `border-band-back-after-the-rear-control-panel`, `border-band-not-on-connection-setup`, `border-band-not-on-playback`
  and `border-band-on-the-direct-settings` are guards: they pass on both builds.
- **Camera 2026-12-18, the second build (8775695): passed.** No band on Device Connection (from the live view icon and
  from the menu), the rear control panel, a menu or photo playback. The band shows as before in live view and on the
  COLOR page. Viewfinder Styles 1 and 2 are fine too.
