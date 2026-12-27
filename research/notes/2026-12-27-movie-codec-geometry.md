---
date: 2026-12-27
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Codec selects different candidate formats below a threshold

In native-stages.mjs --gamma-trace, replay the two range sweeps.
The stock preparer reads the second formatter's output at +90/+91
and writes job +384/+385. This removes the earlier manual range copy.
It also reads codec +92 for descriptor +12. Picture mode +386 still
comes from the observed header, prefilled by the harness.

E147 1.1 0x60702f9c takes a0 controls (job begins at +56), a1 primary
request, d0 zero, d1 formatted record, [d2,d3,a2,a3],68. It calls
0x604594b2 with a0 descriptor, [d2],24. d0 returns the format ID,
stored at 0x60703241 into job +718. Treat d0/d1/a0/a1/MDR as volatile.
Invoke the [format caller](2026-12-27-movie-format-caller.md) separately
on the same buffers using route 1, then use the prepared job as the
stock cache source. Between the preparer and caller there is no host
format write in the baseline.

Controls +24 and +14 are synthetic. +14 feeds descriptor +8 and
resembles a rate, but the units and the camera-selected inputs are
unconfirmed. Other branches include descriptor +6 equal to 140,
+10 nonzero or +11 equal to 1. The following only covers the tested
defaults. Across 22 records × two kinds × six values, the expected
geometry, codec, selector, range and gamma key checks passed.

| +24 | +14 | AVC format and request | HEVC format and request |
|---|---|---|---|
| 10 | 24, 25, 30 | 13, 3968×2214 | 14, 5248×2984 |
| 10 | 31, 50, 60 | 13, 3968×2214 | 13, 3968×2214 |
| 11 | 24, 25, 30 | 18, 4224×2240 | 19, 5248×2798 |
| 11 | 31, 50, 60 | 18, 4224×2240 | 18, 4224×2240 |

In 60 additional AVC cases at 24/25/30, changing only job +718 to
14 or 19 in emulator RAM produced the larger request. Codec, selector,
range, +58 flag and downstream key matched the AVC controls. No flash
changes. The booted standard-avc and group-standard controls passed
strict stop and held route 1, with no selector or builder hits.
The test does not establish sensor sampling, buffer capacity, thermal
limits, output sharpness or open gate.
