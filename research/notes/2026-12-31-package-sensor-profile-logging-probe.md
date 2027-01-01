---
date: 2026-12-31
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## A local sensor probe logs after the stock profile write

The two [camera test packages](../../devkit/om-cine/CAMERA-TEST.md) start
from the same SHA-pinned Caduceus macOS arm64 baseline. Package A is a
fresh build of the [December 29 H.265 test](2026-12-29-movie-standard-test-package.md).
Two rebuilds agreed with that note's `E1479999.BIN` SHA-256 and with one
another's manifests. Package B applies only `build_sensor_log.py`, which
checks the baseline main, container and paired card files before applying
its overlay. Both builders reparse and verify the final container and
compare the other components byte for byte. The manifest records the
hashes of the local files.

### Hook, storage and debug writer

The sensor lookup at 0x601ba26e stores the chosen profile at companion
`+60` on its normal return path. The 6-byte span at 0x601ba35d is
`f8 10 3c df f0 14` in both official 1.1 and the pinned baseline. It is
the store and `ret [d2,d3,a2,a3],20`. The overlay replaces it with
`dc e7 4b 16 00 cb`, a jump to the probe plus padding. The probe performs
the original store and returns through the same frame. At entry `a0`
points to the companion, `d0` is the profile, and `a3` points to the
request's pointer to the set of configuration pointers. That set has
the primary pointer at `+0`. The probe reads companion mode `+0` (u32),
rate `+20` (u16) and primary flag `+44` (u16, `ffff` for an absent
primary). It saves incoming `d1` and PSW in `d2` and `d3` under the
original frame, keeps `d0` and `a0`, and restores `a1` from its added
8-byte scratch when the ring is ready. It makes no calls, leaves MDR
alone and touches the request only through the stock store. Early
returns for absent companion data are outside the hook.

The entry at 0x6031ef44 is in the same loaded section 1 as the hook.
The ready word at 0xa32de58c must have section 6's bit set before the
entry accesses ring data. There are no new loader changes. Both section
6 spans are within the previously camera-tested extension. All three
new code and data spans replace only verified `ff` padding in the
pinned image and stay clear of the baseline extensions. The ring starts
on a 64-byte boundary at 0x60f59580 and occupies five full cache lines.
Accesses use 0xa0f59580, the uncached alias used for shared data by the
existing shutter and development code.

The stock sequence reaches the lookup at 0x601b7bed from 0x601b7b61,
entered from the camera sequence's 0x6019c40b. The probe uses that
sequence as the producer. The latest sequence number is in the first
cache line and 16 records of 16 bytes follow at `+64`. The producer
invalidates the slot stamp, stores the three payload words, publishes
the odd stamp and then the latest sequence. The CADLOG reader checks
the expected stamp before and after copying a slot. The index uses the
low four bits of the sequence. The 32-bit counter rolls over with the
validity bit intact. The emulator models shared memory. Visibility
and timing on the camera's CPUs remain part of the physical test.

The existing background CADLOG task calls `fwrite` at 0x60f891b9.
The pinned call is `dd f0 bb 94 ff f0 18` and is replaced by
`dd 87 fb fe ff f0 28`. Its new 40-byte frame supplies scratch and
preserved registers for the report appender. The appender has no static
output buffer. It writes bounded text into the task's private report
copy and calls the same stock 0x608d4da9 with `a0` buffer, `a1` file
handle, `d0` element size 1 and `d1` count 9856, frame
`[d2,d3,a2,a3],24`. It returns the stock `d0` result and treats
`d0`, `d1`, `a0`, `a1`, flags and MDR as volatile. The standard writer
only uses the original file handle at its next instruction. Its
allocation immediate changes at 0x60f8906a from `00 24 00 00` to
`80 26 00 00`. The first 9216 bytes of the report are preserved.
Unused space at the end is filled with spaces on every write because the
stock open mode can leave old bytes. The standard direct write fallback
can still write a regular report if the background task fails to start.

| Package B region | Start | Span | Bytes changed |
| --- | --- | ---: | ---: |
| Stock lookup return | 0x601ba35d | 6 | 6 |
| Probe entry | 0x6031ef44 | 107 | 104 |
| Zero-initialized ring | 0x60f59580 | 320 | 320 |
| CADLOG appender | 0x60f78d40 | 235 | 229 |
| Existing report allocation operand | 0x60f8906a | 4 | 2 |
| Existing CADLOG writer call | 0x60f891b9 | 7 | 4 |

The audit totals 665 decoded-byte changes. There are no changes to
codec selection, image dimensions, buffer layout or sensor settings.

### Verification

`sensor-log-check.mjs` compares both images across the seven published
profile cases. Every request byte and observed return register matches
the baseline. It checks the section-ready gate, missing primary, ring
guards, 38 consecutive lookups and 32-bit counter rollover. The booted
probe enters Movie REC, runs the real lookup on supplied fixtures, stops,
switches back to Photo and half-presses and releases the shutter. The
actual CADLOG task writes the 16 newest records in order to the detached
virtual card. There are no writes at the instrumented site during REC
or while the photo half-press is held. This exercises the export and
mode transition with emulator-supplied capture. It leaves the physical
camera's UHD, C4K, high-frame-rate and still profiles open.

The isolated writer test checks the 9216 original report bytes, both
output guards and the padding for empty and partially filled rings.
Both B rebuilds produced identical manifests. The existing sensor and
open-gate replays, 41 Python tests and 16 Node tests passed. All 14
repository static checks passed on the pinned baseline. The overlays
use their own byte audits against that baseline.
