---
date: 2026-12-12
status: camera-tested
areas: [start-up, code-space]
branch: feature/sd-card-loader
---

## SD-card sl2: the released v0.41 put into memory from the card (load only / full), emulator 7 pass

Owner, 2026-12-12: "Since this is an sd card build, lets go full beans. Test the .41 code on the card". So sl2 (memory)
and the hooks in one step, behind a card switch. Commit a11d524. The flashed firmware is sl1's loader, unchanged
(`dd17db5c…`): no new flash.

**What v0.41 changes (analysis, its main block against stock 1.1):** 513,217 bytes. Section 4 loaded to 0x60aa0000
and section 6 to 0x60fbd000 (end words 0x60045e94 / 0x60045e9c), 482 KB of new code and data there; the tails ext1..
ext10; 590 runs over the firmware's own bytes (3,746 B: hooks, call targets, tables), 160 of them across a 16-byte
cache line. Component 2 too (frames.py, the white Frame layers): not done from the card.

**CADUCEUS.BIN** (build_sd.py `--v041`, from v0.41's own main.bin; sha of the v0.41 release main checked): the two
blocks whole (stock's end to v0.41's, with v0.41's FF and zero bytes: on a stock camera that RAM is not loaded),
the tails as records written whatever is there (.ext1 / .ext4 hold the loader's code and record, written whole),
and every place where the camera's image (stock + loader) differs from v0.41 as a checked record: the bytes the
camera must have, then v0.41's. So the loader's own hook at FastEndCb is one record back to stock. The builder checks
camera image + file = v0.41 byte for byte (all but the two end words). 560,656 B.

**v41.s** (CORE.BIN, 4,784 B): checks 13 firmware functions' first bytes; reads the blocks straight into place
through the uncached view (64 KiB freads) and their sums back from memory; the patch list (19,888 B) into 0xa0fbd000
(v0.41's scratch RAM, unused by stock: the camera's malloc gives at most ~16 KiB); then
- no `OM3MOD/SDFULL.BIN`: **load only**: nothing else; the task stays as a memory test (the blocks' sums every 10 s,
  16 KiB at a time with 2 ms waits; a line at checks 1, 6, 30, every 30th and on a change);
- `SDFULL.BIN`: **full**: every checked record compared with memory (one differs: nothing written); FLUSH; the tails;
  under LOCK the records (first byte last), then this CPU's instruction cache emptied (cache control 0x8070: off +
  0x10, then on, as the start-up's 0x30 / 3 and FLUSH's data-cache sequence at 0x60070e69 suggest; new, never run on a
  camera); FLUSH; the task ends itself (its caller's code in .ext1 is v0.41's now).
One line per start in `OM3MOD/SDLOAD.TXT` with the loader's times, the load time and the result.

**Emulator (om-emu cafd92d, `tools/test/sdcard41_test.py`, 7 pass):** main-emu.bin (the loader on the shutter
handler) with CADUCEUS-emu.BIN (the same file made against that image). Full: memory equals v0.41 over every block,
tail and record right after the load (only v0.41's own variables differ once its code runs: gr_oid, bf_pool), and
on a second start; v0.41's debug log is written at the next half-presses, so v0.41's code runs from the card. Load
only: every record place as booted. A changed camera byte, a damaged block, a file for another firmware, no
CADUCEUS.BIN, OK held: none of the camera's own bytes written. Driver additions: several `OM_WORKER_ENTRY`s,
`DUMPMEM` / `DUMPOUT`, `CFLUSH_ANY` (om-emu lists the cache flush's callers; the card code runs from the heap).
Not run: the v0.41 suite on the card version (in om-emu the load comes at the first half-press, not at start-up).

**Camera only:** the load time; the instruction-cache step; CPUs 1 and 2 (no way to empty their caches: a record
across two lines may be seen half old, half new by a CPU holding one of them, until the line is reloaded); v0.41
starting at ~1 s (what it does at power-on, e.g. films at switch-on #56, crops at start-up #83, happens at the first
half-press instead, as v0.41's own fallbacks do). Package `test-builds/2026-12-12-sd-v041-1` (step A load only,
step B full).

**Camera (2026-12-12), package `test-builds/2026-12-12-sd-v041-1`, firmware = sl1's loader (`dd17db5c…`) only:**
- Step A (load only, one 30 s switch-on): the hook at 1058 ms, CADUCEUS.BIN opened at 1096 ms, the 540,672 B of
  blocks in by 1375 ms (278 ms), read back and checked, done at 1937 ms; the memory test's check at 12 s: unchanged.
  The camera stock.
- Step B (full, two switch-ons): both "v0.41 hooks in", at 3092 ms (CORE.BIN on the loader's second try) and at
  **1682 ms** (blocks in 179 ms). **v0.41 ran from the card:** its own debug log ("Build: v0.41", shutter event 23,
  2 photos with a film on, the editor opened, the films block in camera memory valid and saved twice, card files
  matching, peaking and Film ISO hooks in, a grain tile made, "Look at: nothing unusual").
- Owner: "everything worked like normal, no lag". Still open: the white Frame layers (component 2), what v0.41
  does in the first ~1.7 s, CPUs 1 / 2 and records across a cache line (no fault seen), the memory test past 12 s.
- Owner, 2026-12-12, on the white Frame layers (component 2, frames.py; only the camera's own Art Filter "Frame"
  effect shows them, ~1.7 MB of pictures, the reader not found yet, camera-only to test): "I dont need that". Not done
  for the SD version; the slower start is the owner's choice too ("you trade speed for safety": a note for the
  download page).
- Owner, 2026-12-12: future releases come as **both** a firmware build and an SD-card build (same code, one source
  tree; the SD files made by the patcher from each person's own firmware file, as E1479999.BIN is).

**The installer (owner, 2026-12-12: "yes, start on the installer"):** `firmware/patch.py --sd` (the wizard asks
"Which build?", Enter = firmware) makes the SD card build on each person's computer: `firmware/sdcard/sdcard.py` (pure
Python, shared with build_sd.py) builds the loader firmware, fills CORE.BIN's function table from the official file
and makes CADUCEUS.BIN from the release's main block (patch.json). Published: `releases/v0.41/sd.json` only (the
loader's 764 bytes, none equal to a stock byte that is not FF; CORE.BIN with the table zeroed; every file's sha256).
From the official file it makes the camera-tested files byte for byte (dd17db5c, 08a3e90f, 4b3aaa5d) in 0.5 s;
`static_check.py` (release-rebuild) now runs it too: all 8 checks pass on the v0.41 build. docs/INSTALL.md: "The
SD card build" section. Left: the stray " ms" on the memory test's line (a CORE.BIN change: with the next build).

**v0.41.1 SD card build (owner via cad, 2026-12-12: "two releases: a flash firmware release (the usual) and a new
release called SD card release"):** branch `release/v0.41.1-sd` (from `release/v0.41.1` f9185f8). build_sd.py takes
any release build (`--release-main`, its build.json checks the main block and names it); v41.s prints the release's
name from CADUCEUS.BIN, reads the patch list just past the release's own section-6 block, and loses the memory
test's stray " ms" (CORE.BIN `66a2cc90…`). v0.41.1: CADUCEUS.BIN `b7da1588…` (section 4 to 0x60aa0800), loader
unchanged (`dd17db5c…`); om-emu 88e6502: sdcard41 7 pass (v0.41.1 runs from the card, its debug log "Build:
v0.41.1"), sdload 11 pass. Package `test-builds/2026-12-12-v0411-sd-1`. A release folder named `vX-sd` (sd.json +
vX's patch.json + card files) is its own release page: patch.py makes only the SD card build from it, releases.yml
titles it "…, SD card release" and never marks it Latest (8fc06a0).
- Owner, 2026-12-12: "only write it when DEBUG.TXT is on the card": v41.s looks for OM3MOD/DEBUG.TXT once at
  switch-on (the debug log's switch); without it no SDLOAD.TXT is read or written (6571b40, CORE.BIN `0947bbda…`;
  sdcard41 8 pass with the new `no-debug-txt-no-sd-log`). Camera package `test-builds/2026-12-12-v0411-sd-2`.
  v0.41.1 SD test 1 on the camera: loaded and hooks in at 1966 ms; the Fn lever kept C1's and P's Subject Detection
  apart from the card (CADLOG "#31 modes").
- Owner, 2026-12-12: "remove the hold ok at launch to go back to stock": loader.s reads the key only when built with
  OKSKIP=1 (`build_sd.py --ok-skip`, the v0.41 SD tests' `dd17db5c…` byte for byte); the default loader (`822767b8…`)
  reads the card whatever is held. The way back to stock is the card out (or SDFULL.BIN off it). build.json /
  sd.json carry `loader_ok_skip` / `ok_skip`; releases/v0.41/sd.json stays as camera-tested (the OK-skip loader).
  d03b965; sdcard41 8 pass, sdload 11 pass. Camera package `test-builds/2026-12-12-v0411-sd-3` (one flash).
- **v0.41.1 SD test 3 on the camera (2026-12-12): a boot loop.** The first start after the flash worked; the retest
  looped at a normal switch-on (not OK held; without the card: stock, fine). Isolation: load only (no SDFULL.BIN),
  two starts fine; full again, three starts fine (one in C1). Owner: the loop comes from "half pressing the shutter
  too quickly after starting the camera": the hooks go in at 1.4..2.0 s, and switching the camera's code over while
  a shutter event is under way crashed it (with the button still held through the restart: again at every start).
  Fix (4a7162a): v41.s waits until S1 / S2 (key_state 0x601780e5, codes 0x100 / 0x101 as the camera's own callers)
  have been released for 300 ms before the hooks go in; held 60 s: no hooks (stock); the wait is logged. New
  emulator test `hooks-wait-for-the-shutter-button` (fails on the previous CORE.BIN, passes now); sdcard41 9 pass.
  Camera package `test-builds/2026-12-12-v0411-sd-4` (CORE.BIN `7f0c50cc…`, no flash).
- Tests 4 / 5 (camera): still restarts. Test 5's log: the two starts with the half-press held switched over at
  3.1 s and ran fine; the owner: "still reboots if i dont halfpress", and those starts left no line (it was written
  after the switch-over). So: **the switch-over at 1.5..2.5 s, while the camera is still starting, restarts it**
  (the half-press only helped by delaying it). Meanwhile added (17158d2): 128 KiB of nops run through the cached
  view right after the records (this CPU's instruction cache replaced for sure; 15 hook jumps cross a 16-byte line).
  Fix (7e9ea81): no switch-over before 5 s after power-on; the start's line written before the switch-over and
  "  hooks in at T ms" after it (appended: the camera's "w" does not cut a file shorter). Package
  `test-builds/2026-12-12-v0411-sd-6` (CORE.BIN `210b3b39…`).
- Tests 7 / 8 (breadcrumbs at 0xa103ef00, kept over a restart, not over a power-off): after a power-on the camera
  restarts right after the whole switch-over, as soon as the camera's own code runs again (step 10 / 11: all 600
  records, the cache steps; the card write after it removed in test 8 changed nothing); the start after a restart is
  fine. A/B next (`test-builds/2026-12-12-v041-sd-ab`): v0.41's CADUCEUS.BIN (camera-tested, never restarted) with the
  same card code and loader, to tell v0.41.1's new code (#148) from the switch-over. Found on the way: build_sd.py
  takes the label's version from the worktree's VERSION when the release build folder has none.
- A/B and tests 9 / 10 (camera): v0.41's CADUCEUS.BIN restarts the same way (so not #148's code); the data cache
  flushed inside the lock and whole-word stores: no change; without the 15 hook jumps that cross a cache line
  (`--skip-crossing-jumps`): no change. No hook has a call that returns into changed bytes (3 return into nops).
- **Read together:** every logged switch-over at 1.4..3.1 s after power-on ran (v0.41 morning x2, v0.41.1 test 1,
  step 2 x3, test 4 x3, test 5 x2); with the 5 s wait (test 6 on) every cold start restarted right after it, and
  the start after such a restart ran. The 5 s wait was the wrong turn (taken from test 5's unlogged failures).
  Which of these it is, is open: the lock held too long once live view / stabilisation run (our heap code runs
  uncached: tens of ms with interrupts off), the other CPUs' cached lines once they run the patched code, or v0.41
  needing to be in before the screens are built. All three say: early, and short.
- **Test 11 (6d71dbc):** no wait (CADUCEUS.BIN opened first, the mode after the load, the log 2 s after the
  switch-over); CADUCEUS.BIN format 2 with a word table {uncached address, word} (tails, then records, first word
  last) stored under the lock by `kf_apply`, 14 bytes run from cached scratch RAM (0x60fe0000; `kf_sum` there too:
  the blocks' sums in ms instead of ~0.35 s); the tails under the lock too (nothing of the camera's written before
  it); the shutter button looked at through the load. Emulator: lock ~0.1 ms, sdcard41 9 pass. Package
  `test-builds/2026-12-12-v0411-sd-11`.
- **The published v0.41 SD card build (releases/v0.41/sd.json, #149) has the same risk** (a half-press right at
  switch-on while the hooks go in; the long lock): tell the owner; fix or pull once test 11's result is in.
- **Test 11 on the camera (2026-12-12): no restarts** (owner: "No reboots!"; switch-ons untouched and with a
  half-press right away). The switch-over at 1.20 / 1.27 s after power-on, the lock held 0.8 / 3.1 ms (was tens of
  ms), 3009 words; alive until switched off (52 heartbeats). **Camera-tested: the early, fast switch-over works; a
  switch-over at 5 s restarts the camera.** Which of the three reasons it was stays open (not needed now).
  Left: the start count in SDLOAD.TXT resets when the old file cannot be read 2 s after the switch-over (cosmetic).
- **Release candidate 1 on the camera (2026-12-12):** test 11's build + the log's three read tries (CORE.BIN
  `81920a76…`): five starts "hooks in" at 1.20..1.36 s, the lock 0.5..3.1 ms, photos and a video, the Fn lever's sets
  per mode, OK held = Caduceus still starts; without DEBUG.TXT no SDLOAD.TXT. Owner: "looks good. lets go ahead and
  update everything". `releases/v0.41.1-sd` now holds these files (re-issued: the first ones, released and then hidden
  by the main chat the same day, could restart the camera); `releases/v0.41/sd.json` removed (its SD build switched
  over the slow way); the pages' SD sections back, with the start time (~1.5 s) and without the OK way out.
