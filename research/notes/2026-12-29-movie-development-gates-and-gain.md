---
date: 2026-12-29
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## The development gate and gain selector use different descriptors

The [native-stage replay](../../devkit/om-cine/native-stages.mjs)
extends the earlier [isolated Sharpness dispatcher](2026-12-29-movie-sharpness-path.md).
The caller fragments at 0x60495013 and 0x60495368 receive the same
kind of context in d2 and a3 respectively. Both call 0x60495440 with
a0 context and `[a2],4`, and test d0. The predicate reads a pointer
at context +20 and a halfword at that descriptor +16. Its high bits
admit classes 1 and 2 and skip class 0 in the tested cases.

Both admitted fragments call 0x604fe622 with a0 context and
`[d2,a2,a3],32`, then 0x60513115. The latter reads a different
pointer at context +4 and class field at request +36. This replay took
the stock configuration calls through the return from 0x60513115.
It observed the shared routine at 0x605196b4 and stopped before the
next job setup call at 0x60495030 or 0x60495382. For gate rejection the
stops were 0x60495038 and 0x6049538a. The preparer's register return
is unused. Assume all registers volatile at the fragment stops and
d0/d1/a0/a1/MDR and flags volatile on the calls.

Across 144 synthetic requests, outer classes 1 and 2 both let inner
class 1 write gains to output +8. The gain triplets for native input
−7, 0 and +2 were 0, 115 and 115 for COLOR key 11, and 0, 82 and 115
for key 2000. This held for request types 0 and 15. Inner class 2 kept
the sentinel in output +8 through the return and set the low three
bits of output +0 to 3 and seven bits at output +1188 to 127. Outer
class 0 skipped both paths. The emulator invoked the shared
development routine, which calls the stock matrix, gamma and luma
functions. This is a software-configuration replay with synthetic
descriptors.

The packaged AVC and HEVC Sharp Off and +2 takes observed neither
the new outer predicate nor the inner dispatcher. The active film
settings held through standby. Within each codec, the paired REC-start
payloads and display samples were identical.
Which values a real AVC or HEVC recording supplies, and their
relationship to fine texture, remain unverified.
