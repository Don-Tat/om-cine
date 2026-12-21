---
date: 2026-12-19
status: emulator
areas: [bugs, tone-colour, menus, tooling]
branch: feature/imaging-perf
issues: [216]
---

## A restart at a half-press from the Color Mix page (open), and the camera's curve page flashing there (fixed, emulator only)
- **Seen on a camera**, twice, on builds of this branch (`out-perf-9`, `out-perf-11`; never released): red hue and
  saturation turned up on the Color Mix page (M, COLOR 1), a half-press right after, and the camera restarted.
- **Not seen since:** about ten tries on the branch's base, and two sessions on `out-perf-12` (as 11, with the crash
  note below). om-emu does not show it on any build.
- **The cause is not known, and not shown to be this branch.** Both sessions that crashed have `ev0 live 0` in the log
  (the first half-press came before the Fn lever went live at the end of start-up) and "entries on the camera's own
  values 1". The sessions without a crash have `live 1` and 0, the base's too, so the base was not tried that way.
- **The crash note** (`crashnote.s`, diagnostic): the camera's NMI entry (0x60030000 -> 0x60030114) prints the registers
  on its serial port through 0x6005b592 and waits for the watchdog. `.hook_nmi` (0x600301a5) first copies them, and the
  stack's first 16 words that may be code, to scratch RAM at 0x6103ef80, which a restart keeps. The next debug log
  prints them after the LEVEL line as CRASH NOTE. om-emu: a made-up fault gives the right words. Not yet seen on a camera.
- **The flash** (camera, `out-perf-12`): at such a half-press the camera's own tone curve page showed for a moment. The
  half-press first changes the GUI state to 0x0104, with the page still on the screen. `cv_gx` turned `cv_on` off there,
  so anything drawn again before the next state (0x0008) was the camera's page. `cv_gx` now leaves `cv_on` at 0x0104 and
  turns it off at the state after. The released code has the same fault. Whether it has to do with the restart is open.
- **Test:** `curve-pages-stay-ours-during-the-half-press`. It fails on `out-perf-12`.
- **Also seen** (camera, `out-perf-12` and `-14`): right after switching on, Picture Mode hangs briefly as it opens and
  the down arrow is slow. Not compared with the base yet. One logged power-on (`-14`): the page done 50 ms after the key,
  one picture 562 ms after a down step.
- **Two restarts in a row** (camera, `out-perf-14`, SD card build): OK pressed right after switching on, no half-press.
  No crash note came back: it is printed at a half-press, and a power-off loses it.
- **A fault found there, in the SD card build's loader** (`firmware/sdcard/v41.s`, also in the released one): it put the
  hooks in whatever the GUI task was doing, and waited for the shutter button only. While a page opens, the GUI task (168,
  priority 55 over the loader's 56) stops inside its drawing for 10 to 30 ms at a time in om-emu (its stack 1612 bytes
  deep, 704 in its main loop), and the loader runs then: the rest of the drawing went on through our hooks. Now it looks
  at the task's block inside the lock, and tries again 10 ms later, for at most 1 s. om-emu does not restart on the old
  loader either, so **that this is what restarted the camera is a guess**.
- **SDLOAD.TXT:** the camera's "w" does not cut a longer file, so once it passed 6000 bytes every start was "start 1"
  and wrote over the last one's line. The rest is now filled with empty lines.
- **The crash note was in SDLOAD.TXT too** (diagnostic), 2 s after the hooks went in, with no half-press.
- **Tests** (`sdcard41_test.py`): `hooks-wait-for-a-page-being-drawn`, `a-full-sd-log-starts-again`. Both fail on
  `out-perf-14-sd`.
- **`out-perf-15` on a camera:** nine power-ons, OK pressed at once each time: no restart. In four of the nine the hooks were
  due while the GUI was drawing (held back 10 to 30 ms, stack 1612 or 992), so the old loader's fault does happen in use.
  In the others the GUI task was at its idle depth, as in om-emu.
- **Then the camera's own Picture Mode** (camera, `out-perf-15`, one power-on of the nine): no films, until a half-press
  closed it. Opened before the hooks went in, the page stays the camera's: the films load at a GUI state change, and there
  was none. Seen in om-emu on that build too. `cv_gx` now opens the page again, once, when no state change was seen since
  our code went in (`gx_one`). Test: `a-menu-open-before-the-hooks-is-opened-again`.
- **`out-perf-16` on a camera:** the page did open again, but only at the next key (down): with no key pressed the camera
  sends its GUI no event in Picture Mode, where om-emu sends 0x971d. The loader now posts one itself after the hooks are in,
  when Picture Mode is open (`k_wake`: OK's release 0x900d, through 0x610f48c3 and 0x610f48ef, as the camera's own post at
  0x6119a063). The test now asks for that event too. Emulator only so far.
- **The Color Mix wheel with no blue dot and no tints** (camera, `out-perf-16`, three times after an early open; a photo).
  Found and shown in om-emu: the camera sends the curve pages' palette (record 0x614a63e0, table 0x614a5fe0) to the screen
  when the control panel opens. OK before the hooks, Picture Mode after them: the stock palette, where our entries (29, 30,
  32..36) are unused fillers. Closing and opening the menu sends the patched table. `cv_tset` now sends entries 29..36
  itself at the first curve page. Test: `a-control-panel-open-before-the-hooks-has-our-colors`.
- **Opening again was not complete** (om-emu, `out-perf-17`): from 0x0418 straight to 0x0418 the screen number does not
  change between two draws, so the camera keeps the screen's objects, made from the stock layout (the guide picture at x
  360, y 528 and not 163, 458). `out-perf-17` to `-19` went to the control panel (0x0403) and back, with two events.
- **The control panel flashed** in that switch (camera, `out-perf-19`). Now the page opens again in one step, with one event.
  Picture Mode's update (0x611d02a9) shows its panel only when the panel asked for last (u16 0x6037a360, read at 0x611d04ec)
  is not its own, 500. `cv_pu`, our hook there, clears that number once after `cv_gx` opened the page again. The stock code
  then shows the panel anew itself (ShowPanelEx 0x61296e8e, at 0x611d05a2), and the swap (0x611208f8) frees the old one.
  - Clearing the number in `cv_gx` is too early: the screen's constructor (0x611c76db) sets it to the panel on the screen.
  - om-emu, `out-perf-21`: 500 is the only panel asked for, and the page and the Color Mix wheel are the same pixel for
    pixel as after a normal opening. The old guide objects (x 360) stay in freed memory until the next opening uses it.
  - The page stays open for more than 24 s and closes before 33 s, as after a normal opening.
- **The menu closing after the stock 8 s** in that path (camera, `out-perf-16`) is not seen in om-emu: every key there
  sets the timer to 30 s, and the page stays open that long. om-emu has no caches. Two faults in the loader's order could
  leave stock code in use: it let other tasks run before its last FLUSH, and it never wrote 16 to 0x98100008, which the
  start-up code does after emptying the caches (0x60021046; the other CPUs at + 0x400, 0x800, 0x1000). Both are now done
  inside the lock, before the instruction cache is emptied. **That this is the cause is a guess**, for the time-out and for
  the restarts.
  `k_icinv` now also waits for the cache to be idle before it empties it, as the stock data cache flush does.
- **Stock code reused** (firmware 1.1; for the stock-reuse index). What each clobbers is not known beyond the convention, so
  d0, d1, a0, a1 and MDR are taken as lost:
  - GPISetPalette 0x610f717b, `calls`: d0 the first entry, d1 how many, a0 a layer object ((72) -> the layer number), a1
    the ARGB words. It is pointed at the camera's own table 0x614a5fe0. Its stock loader is not called for this: it sends
    all 256 entries through the screen's layer object, which our page code does not have.
  - GUI message builder 0x610f48c3, `[d2,d3,a2,a3],44`: d0 the event, d1 its parameter, a0 = a1 = 0, (4,sp) where the 7
    words go. Sender 0x610f48ef, `[d2,d3,a2,a3],24`: d0 0, the 7 words at (4,sp).
  - The screens are made and freed by the camera's own state change (dispatcher 0x610f5f88, the next state in d0 at
    0x610f6016: 0x0403 the control panel, 0x0418 Picture Mode).
  - FLUSH 0x60070e69, `[d2,d3],16`, no arguments: the data cache written back and emptied, this CPU's. LOCK 0x60075f73 /
    UNLOCK 0x60075fbc, `[d2],8`.
- **New code, and why:** `k_icinv`. Every stock access to cache control (0x8070) was looked at: the start-up code and FLUSH
  only, and FLUSH leaves the instruction cache alone.
- **`out-perf-21` on a camera:** no restart, no curve page flash and no early close. The old menu did not come up in that
  session, so the switch itself and its time-out have not been seen on a camera in this build.
- **Why the page closed early after the switch** (camera, `out-perf-19`) was not found.
- **The diagnostics are out again:** the crash note (`.hook_nmi`), the Picture Mode timing and `tm_scan` (which state,
  event and idle timer closed Picture Mode). They are in commit c258c4d: `firmware/src/crashnote.s`, `tmmacro.s`, `v41.s`.
