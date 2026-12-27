---
date: 2026-12-27
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## A codec-dependent decision using the live range settings

gamma-sweep-avc.json and gamma-sweep.json exercise AVC and HEVC with
the standard dial position. The AVC sweep omits the grey HLG choice.
At each selection live.mjs separately calls the stock settings reader
twice with d0 selectors 0 and 1. Its 148-byte output at +72, +76,
+137 and +138 gave selector, codec (property 27697, also recorder +44)
and the same two range settings read separately by the recorder.
The host tags these calls as isolated. Both runs restored standard
before REC and passed strict stop with 30 samples and four checkpoints.

Replay these four fields with the remaining bytes zero, in bank zero.
The first stock formatter copies the range pair into +33/+34 of its
output and the codec into +3. The next writes selector, enable, member
and codec at +89..92. Selector 0 clears enable. Keep +92 separate from
the picture mode. Their positions differ in the [job setup](2026-12-27-movie-range-writer.md).
The two middle bytes are handed to job setup manually. The sweep
does not demonstrate an automatic copy to the cached job.

With selector 1 and synthetic controls +718 set to 11 or 12 and +1394
set to 24, 30 or 60, a separate stock predicate gave these results.

| Selection | AVC | HEVC |
|---|---|---|
| Standard | 0 | 0 |
| Flat | 0 | 0 |
| OM-Log400 | 1 | 1 |
| HLG | untested | 1 |
| OM-Cinema1 and OM-Cinema2 | 1 | 0 |

Selector 0, control 2 at +718, or 23 or 61 at +1394 yielded zero.
330 calls in total. These are input values, not proven frame rates.
The return value's effect is unknown. No proof of feature availability,
detail loss or movie pixel processing.

E147 1.1 emulator calls, d0/d1/a0/a1/MDR volatile. Only the last call
uses a register result.

- 0x605a9019 a0 output, d0 selector, [d2,d3,a2,a3],44. Observe pair at 0x605a98ab.
- 0x6059ac07 a0 scratch, a1 destination, [d2,d3,a2,a3],60. Observe pair at 0x6059acc9.
- 0x6057f9ed a0 first record base (formatter destination minus 8),
  a1 blank auxiliary, d0/d1 zero, stack +4 auxiliary and +8 destination,
  [d2,d3,a2,a3],28.
- 0x603cf8f8 a0/a1 control blocks, d0 second destination, [a2],4, d0 boolean.
- 0x60458784 observed only at entry for a0 job. No hits, return unknown.
