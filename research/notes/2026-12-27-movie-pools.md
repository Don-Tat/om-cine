---
date: 2026-12-27
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Stock pool allocation and picture mode now run before format building

The [admission](2026-12-27-movie-admission.md) trap started with a
null method at 0x6054244a. The isolated E147 1.1 lab had not run
pool initialization. Run the first eight startup entries at 0x60718770
in order (no arguments, own prologues, ignore results). No fabricated
allocator results. Resume 0x60702816 through 0x6070293b after the
native builder call, preserving a2/a3/d2/d3 and stack. This removes
the manual jump from ID mapping to request building for event trials.
The standalone predicate sweep still calls the builder separately.

0x60471cc9 takes a0 output, [a2],8. With source 1 at 0xa32e7f9c,
0x60471bc3 reads the byte pointed at by 0xa32e7fd8 into d0.
The first result byte reaches job +386 via 0x60464ecb in this test.
live.mjs queries the reader separately beside REC. Its first byte
matched the movie header at all five checkpoints per boot on standard
AVC, group-standard and group-picker HEVC, and all 11 gamma sweep
records. The isolated lab supplies that byte via a scratch setting
pointer, no longer by writing job +386. The independent setting pointer
at 0xa32e8030 points to zero. 0x6045cd8d sets the processing state
from d0 (zero between independent selector cases). Switching selector
without resetting returned early at 0x60702824. No seamless switching
claim. Treat d0/d1/a0/a1/MDR as volatile, all registers on fragments.

Job +10 through +18 contains five halfword handles, third unused here.
Pool object pointer is at 0x606e21a4 plus eight times the high byte.
Check allocation mask +4, slot spacing +12, free count +20 and total
+24. After each request call 0x60541de6 with d0 handle, a0 null,
[d2,d3,a2,a3],40. Require d0 zero, cleared mask and full count.
Reset event slots separately. There is no simultaneous consumer.

| Pool | Slots | Bytes per slot | Observed selection |
|---|---:|---:|---|
| 7 | 4 | 2833152 | selector 0 |
| 92 | 4 | 17971200 | selector 1 |
| 45 | 19 | 67584 | both |
| 113 | 18 | 16896 | both |
| 114 | 18 | 691712 | both |

native-stages.mjs on the two gamma sweeps passed 7582 dispatches.
The three standard-range boots supplied mode/codec for another 10125,
including 1440 stock requests each for Natural AVC, Natural HEVC and
Muted HEVC with synthetic selector 1 and kind 10 at 24000/1001.
All 70828 release checks passed. ID 1 did not grow pool 92. Its slot
is smaller than even one byte per 5360×3912 sample. Pool purpose,
packing, sensor output and concurrent load remain unknown. These
calls do not prove full-height recording or rendered look fidelity.
