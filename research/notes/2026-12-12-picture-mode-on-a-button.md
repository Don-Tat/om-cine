---
date: 2026-12-12
status: camera-tested
areas: [buttons-dials, menus]
branch: feature/button-color-profiles
issues: [137]
---

## #137 Picture Mode on a button: a Button Function choice that opens Picture Mode (camera-tested: AF-ON and the four arrows)
Issue #137 (beericee): a button (e.g. Fn) that opens the colour profiles, as the E-P7 could, instead of OK and the
control panel. Built as a new Button Function choice, "Picture Mode" (code 3991), right after Dial Swap in every
Button Function list. Code: `firmware/src/pmbtn.s` (its header has the design), `build.py` `dial_swap_menu` (now puts
3990 and 3991 after Off), `dialswap.s` `ds_val` (3991 -> action 0). The issue's second part (Fn lever / power switch)
is left out: crombach and the owner's brief (power-switch changes are too risky).

What was found (static + om-emu, base = main ceb743e):
- **No stock action opens a screen from a button.** The function table (`0x612f20a8`, 80 records; name id = action + 1
  in `0x612f17e0`) has no Picture Mode entry. Poking a stock code's action on Delete: MENU (85), LV_CTRL (87), 88 and
  COLOR_CREATOR (57) do nothing; TONE_CONTROL (56) opens SS_REC/ID_ST_SETVAL (not useful).
- **OK's own path, state machine side.** Every assignable button's press reaches the camera application's state
  machine as one event, `0x1000032` (release `0x1000033`): seen for |o| (raw `0x100003e`), +/- (`0x1000036`) and AEL
  (`0x1000042`). The button's own event is at the machine's +4 (+188 the state, +0 the event looked up; the walk's
  frame holds the machine at (40,sp)). Delete is looked up as itself (`0x1000026` / `0x1000027`, #37), with +4 = 0.
  In stills / movie live view (0x5100 / 0x5300; also 0x5400) the press runs `0x610a2407` (Delete: our `dl_lv`).
  OK's press `0x100001a` runs `0x6109faf7` in all three, which ends with next state 0x5911; there OK's release
  `{0x100001b, 1, 1, 0x6109fbec}` opens the control panel. The release handler checks the released key against the
  pressed one (`0x610842ca` on +0: key of the event vs `0x6036e7d8`, with `0x6036e7dc` = 2), so the shared
  `0x1000033` failed it (|o| reached 0x5911 and stopped there) until +0 got the button's own release.
- **The panel's request.** After the release handler returns (before the next walk; om-emu order: walk, handler,
  post), the camera application posts the GUI's "open screen" `0x9715` with 0 at `0x6119a06b` (Film Rolls' note of
  2026-11-25 has the handler `0x6124cf5d`: 4 or 14 = Picture Mode). Changing 0 to 4 there opens Picture Mode, with the
  camera application in its menu as for the panel (Film Rolls did this for OK at a roll's end, camera-tested
  2026-11-25).
- **Design.** `pm_look` sits before `dl_look` on `.hook_dl` (the walk's end `0x610ba015`): a found press with the
  button-function handler, in 0x5100 / 0x5300, of a button whose setting is 3991 (the dispatcher's own steps:
  `0x610830c9` then `0x610833b3`) runs OK's press handler instead and notes its release; that release, in 0x5911, runs
  OK's release handler (the walk's writes for that entry, +0 = the button's release) and sets `pm_req`; `pm_post`
  (new hook `.hook_pmp` at `0x6119a063`, stock `3e 22 24 4b 04 90 00 91`, just before the builder's call) turns the
  next 0x9715 / 0 into 4. `pm_req` is
  cleared by any later walk, so a refused OK never leaves it set. Anything else goes on to `dl_look` as before.
  Recording (0x5400), menus and playback: nothing changes. The first try hooked the call itself (`0x6119a06b`), which
  is Film Rolls' card-file hook site (`fb_tpost`): Film Rolls then refused its hooks and 4 film-roll tests failed, so
  the hook moved 8 bytes earlier and leaves that call free.
- Space: `.ext16` 67840 -> 72704 B (section 4's gap, GX5-proven to 0x60ad8000); `ds_buf` 12288 -> 16384 B for the
  longer list copies.

om-emu results (build of this branch): Delete or |o| set to Picture Mode -> one press opens
SS_MENU_LV/ID_ST_DIRECT_PICTUREMODE_ART, the same frame pixel for pixel as OK, OK; right steps COLOR 1 -> COLOR 2 there;
MENU goes to the menu and a half-press back to shooting, as from the panel; OK afterwards opens the panel as stock. The
picker shows "Picture Mode" after Dial Swap with its help line; the row reads "Picture Mode". Debug log line:
"Picture Mode button: presses N, opened M, panel turned to Picture Mode K".

Tests: `picture-mode-button-opens-picture-mode`, `-assignable-button` (|o|), `-keys-reach-picture-mode`,
`-ok-still-opens-the-panel`, `-not-assigned`.

Not covered by om-emu: Fn, L-Fn and the front buttons (not wired for the E147 in om-emu; they take the same shared
event as |o|), movie mode, the EVF, timing on a camera. A Multi Function entry (the issue's "even better") is not
built: Multi Function has its own list and screens, a bigger job.

## Camera tests 1 and 2 (2026-12-13), pm2 / pm3

Camera test 1 (e0be0ba, SD card build): the owner set ▼ (the Down arrow) to Picture Mode; "it doesnt work". Its log:
"presses 0". Camera test 2 (918f680, pm2: the log's key record) logged no button event of the shared family at all,
and BUTTONS AND DIALS read ▼ as code 69 (camera-tested: the picked value did not stay Picture Mode; om-emu stores
3991 for ▼ when Picture Mode is picked, so how ▼ came to 69 is open).

om-emu, pm3 work: the arrows are not the shared custom-button path. With ✥ on Direct Function, ▼'s press is
0x1000002 (key table keys 1..4: 0x1000000 / 02 / 04 / 0a, phase 0; +4 the event itself), and across three runs it
met three different states / handlers (0x5101 found 0x610aef37 at the release; 0x5800 handler 0; 0x5100 handler
0x610b9197, which opens SS_COMMON/ID_ST_CA_REQ_DISP for a function with action 0). So Picture Mode on an arrow is not
caught (pm3 leaves it out). |o| with ✥ on Direct Function (the owner's set-up: ▲ on Dial Swap needs it) still opens
Picture Mode in one press (state 0x5100, test `picture-mode-button-with-the-arrow-pad-on-direct-function`).

pm2 / pm3 also: the log's key record ("Picture Mode button keys": the last 8 key events 0x1000000..0x10000ff at the
walk's end, {event, machine +4, state, found, handler}) and "checked N" (presses that reached the button check); a
press whose +4 is empty uses the event itself (0x1000032 is also AF-ON's own press).

## Camera test 3 (2026-12-13, bae2570): camera-tested on AF-ON

AF-ON set to Picture Mode: the owner pressed it twice, the log reads "presses 2, opened 2, panel turned to Picture Mode
2" and Picture Mode opened (owner: "Yes, it opened"). The camera's key record for ▼ (also set to Picture Mode, not
caught): press 0x1000002 in state 0x5100, found, handler 0x610b9197; release 0x1000003 in state 0x5101, found (second
walk) with 0x610aef37 — the same pattern as om-emu run dn9.

## Arrows (pm4 attempt, 2026-12-13, emulator only, not committed)

- The arrows are not in the key table the dispatcher's lookup 0x610830c9 walks: for the arrow pad's event 0x1000002 it
  answers 3200 (no setting), so pm_is cannot ask it. The arrows' settings are sids ▲ 50, ◀ 52, ▶ 53, ▼ 51.
- om-emu sends 0x1000002 / 0x1000003 for every arrow token (up, down, left, right), and its arrow-pad mode (sid 158,
  0 Off / 1 [·:·] / 2 Direct Function) read 1 through the getter 0x61085dbb whichever choice the menu took, so
  om-emu cannot show an arrow's own route (as the 2026-11-09 arrow note says: om-emu stills keys are not faithful).
  The dispatcher (dialswap.s ds_val) was not asked about ▼ from the key handler before the walk in om-emu.
- 0x1000002 / 03 in state 0x5101: handler 0x610aef37 sets UI code 4 / 5, and on the release calls 0x610a6323
  (setting 15264), so 0x1000002 may be the arrow pad as a whole, its direction carried elsewhere.
- Next, on the camera: log the dispatcher's questions about a button set to Picture Mode (caller, event) to see
  whether an arrow's press is asked before the state walk, as Dial Swap on ▲ shows the key handler asks.

## Camera test 4 (2026-12-13, 1961920) and the pm5 attempt (emulator only, not committed)

- Camera log: AF-ON presses 1, opened 1. ▼ (3991) not caught. Arrow pad (sid 158) = 2 on the camera. The key handler's
  dispatcher lookups (callers 0x61084dc4 / 0x61084e5b) hold only AF-ON's (event 0x1000032, setting 1964, code 3991):
  the key handler never asks the dispatcher about ▼.
- pm5 (not committed): ▼'s own setting (sid 51) read through the getter 0x61085dbb, and its press 0x1000002 (state
  0x5100, handler 0x610b9197) given OK's press handler. om-emu (sid 158 stuck at 1, so 51 reads 85; a variant forcing
  the check): OK's press handler 0x6109faf7 refuses the arrow's press (presses counted, state never 0x5911), and the
  camera application posts GUI event 0x971e / 2 for the arrow (SS_COMMON/ID_ST_CA_REQ_DISP opens) — the arrows'
  direct functions open their own screen, not through OK's route. Swapping that post for 0x9715 / 4 would leave the
  camera application in the CA_REQ_DISP state with Picture Mode on screen: not tried (key routing unknown, om-emu
  cannot show it).

## Camera test 5 (2026-12-13, 0cf10d1): ▼ and ▶ camera-tested; ▲ / ◀ pickers blank on the SD card build

- ▼ and ▶ set to Picture Mode open it in one press (owner: "the down and right arrow work now!"; log presses 5,
  opened 5; last check ▶: event 0x1000016, arrow pad 2, setting 53, value 3991).
- ▲ / ◀: their Button Function pickers open blank on the camera (blank title, one empty cell, no choices). om-emu
  shows the same with the v0.41 SD card build made before Picture Mode, and normal pickers with the flashed build:
  an SD card build problem, not this feature. Likely (analysis): the validator records of 1957 / 572, renamed to
  50 / 52 by build.py's arrow pass, are hashed by sid at start-up (0x60405865 -> RAM 0x62a84970) before the SD loader
  puts the renamed records in, so lookups of 50 / 52 miss. Not fixed here.

## The SD build's blank ▲ / ◀ pickers: cause and fix (2026-12-13)

- Cause (code reading, then om-emu): the camera files its 1712 setting records (validator `0x6061912c`) by
  sid & 127 at start-up (`0x60405865`: buckets `0x62a84970`, nodes `0x62a84b70`), before the SD loader puts the
  card's records in. v0.41 renames three records: 1957 -> ▲ 50, 572 -> ◀ 52, 1967 -> 571 (the Creative Dial's CRT
  row). From the card they stay filed under 1957 / 572 / 1967, so lookups of 50 / 52 / 571 miss: blank pickers.
  om-emu showed it with the v0.41.1 SD build itself (before this branch).
- Fix: `firmware/sdcard/v41.s` kf_refile (at K_FAST + 0x80, run in the lock right after the words): every node whose
  record's sid is in another bucket goes to the front of its own bucket; pointers bounds-checked, at most 4096 steps.
  SDLOAD.TXT: "hooks in (locked N us; settings re-filed 3)". Only CORE.BIN changes; the flashed loader and
  CADUCEUS.BIN do not.
- Test `renamed-settings-are-found` (`tools/test/sdcard41_test.py`, dumps the hash): FAIL on the build before the fix
  (sids 50 / 52 / 571 filed under 37 / 60 / 47, not found), pass after; the SD suite 10 pass, 0 FAIL. om-emu: ▲'s
  and ◀'s pickers open with their choices. Camera: test 6.

## Camera test 6 (2026-12-13, dbeca33): passed

Owner: "it works!". ▲'s and ◀'s pickers open with their choices on the SD card build; both open Picture Mode
(log: presses 2, opened 2, last check ◀ setting 52 = 3991; Up set to Picture Mode). SDLOAD.TXT: "settings re-filed 3",
lock held 1713 us (480..834 us before the fix). ▲ ▼ ◀ ▶ and AF-ON are camera-tested.

### Camera test 8: on main with #152 / #163 (87f9e87, SD card build): passed

Owner: "It worked great". The branch with main merged in (#152 Picture Mode rows and pages, #163 row pages in the
camera's look): ◀ set to Picture Mode opens it (log: presses 2, opened 2; last check ◀, setting 52 = 3991);
SDLOAD.TXT "settings re-filed 3", the lock held 1782 µs. CORE.BIN unchanged from test 6 (b8d758b8…).
