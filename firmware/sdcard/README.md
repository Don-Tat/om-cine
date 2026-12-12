# Caduceus from the SD card (work in progress)

The card version of Caduceus flashes only a small loader into the official OM-3 1.1 firmware; everything else is on
the card. The method is OMKit's (github.com/necrostaz/omkit, for the OM-5 Mark II, Apache-2.0): one hook at the end
of the fast start-up makes a task that waits for the camera, reads `OM3MOD/CORE.BIN`, checks it and runs it. Our
code is our own, written for the OM-3. Thanks to OMKit.

| File | What |
|---|---|
| `loader.s` | Everything flashed: the hook at FastEndCb, the loader task, its state (`sl_info`). CORE.BIN's format is in its header. |
| `probe.s` | Step 1's card body: writes one line per start to `OM3MOD/SDPROBE.TXT`, changes nothing in the camera. |
| `build_sd.py` | Stock firmware file in; `E1479999.BIN` (stock + loader), `main-emu.bin` (for om-emu), `CORE.BIN` out. |

Build: `python3 firmware/sdcard/build_sd.py --stock $OM3_STOCK --toolchain $OM3_TOOLCHAIN --out DIR`.
Tests: `OM3_EMU=... python3 tools/test/sdload_test.py DIR`.

Status and plan: `research/notes/2026-12-11-sd-card-loader-probe-1-and-plan.md`. Without a card the camera is a stock
camera. (The loader built with `--ok-skip`, as in the v0.41 SD tests, also skips the card while OK is held at
switch-on; the default loader does not: owner, 2026-12-12.)

## sl2: v0.41 from the card (v41.s)

`build_sd.py ... --body firmware/sdcard/v41.s --v041 V041_BUILD/main.bin` also writes `CADUCEUS.BIN` (v0.41's main
block as blocks + a checked patch list over the camera's image), `CADUCEUS-emu.BIN` (the same against main-emu.bin,
om-emu only) and `SDFULL.BIN` (the switch: on the card = v0.41's hooks go in; without it the card code only loads the
blocks and tests the memory). Emulator: `tools/test/sdcard41_test.py BUILD V041_BUILD`. Details:
`research/notes/2026-12-12-sd-card-v0-41-from-the-card-sl2.md`.

## The installer (patch.py --sd)

`sdcard.py` (pure Python, shared with `firmware/patch.py`) makes the SD card build's files from the official firmware:
the loader firmware, `CORE.BIN` (its table of the firmware functions' first bytes filled in from the official file)
and `CADUCEUS.BIN` (from the release's main block, which patch.py makes from `patch.json`). A release publishes only
`releases/vX/sd.json`: the loader's own bytes, CORE.BIN with that table zeroed, and the sha256 of every file, which
patch.py checks. `build_sd.py --v041` writes `sd.json`; `static_check.py release-rebuild` runs `patch.py --sd` too.
