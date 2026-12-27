---
date: 2026-12-27
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Format ID alone did not refresh an unchanged request

Extend [event dispatch](2026-12-27-movie-dispatch.md) from the allocator
substitution through callback return to 0x6070657d. First slot +392
receives controls +836. Reset slots with 0x607073dd (no arguments,
no result) between events. This skips consumer processing and release.

E147 1.1 calls 0x603cf7ef with d0 kind, d1/a0/a1 byte settings,
stack +4 nominal rate, +8 record field 84, +12 field 2 predicate,
+16 codec and +20 effective value. d0 returns 1 on a difference from
the cache at 0x62a6a240, 0 if equal. The callback writes that result
to controls +0 and updates the cache. Independent trials seed only
the cached kind with the initialization sentinel -1. Repeated trials
retain the first 804 bytes of the preceding primary request.

0x60701f0a takes a0 controls and d0 source +4, writes phase to controls
+1360, no return used. It divides controls +16 by +18 and calls
0x60704128 which rounds d0 up to 15/30/60/120/240 in d0 for inputs
through 240. Assume d0/d1/a0/a1/MDR volatile for these calls and all
registers volatile across partial dispatch.

native-stages.mjs --gamma-trace with gamma-sweep and gamma-sweep-avc
passed 4,702 dispatches. All 60 late AVC overrides retained stock
geometry. All 60 independent overrides produced larger requests.
The ID is absent from the comparison. Other rebuild gates exist.

Standard group off, selector 1, synthetic kind 10 and nominal 24,
source +18/+20 set to 24000/1001 from the four 3840×2160 MOVs.
Three 1,440-request runs (60.06 s of input timing) held stock AVC
3968×2214, stock HEVC 5248×2984 and overridden AVC 5248×2984.
Each had phase 0 then steps of 8 modulo 240, stable codec, range,
job key and variant 0 gamma curves. A switch to nominal 25 with no
override rebuilt stock AVC geometry on the retained request.

These are isolated firmware calls with host handoffs. The rational
input layout is inferred. Neither actual camera kind nor the live
request producer is established. No sensor, pixel render or encoder
validation follows from this timing test.
