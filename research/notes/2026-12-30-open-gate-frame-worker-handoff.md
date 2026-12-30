---
date: 2026-12-30
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## The native frame worker receives both trial dimensions

The [open-gate replay](../../devkit/om-cine/open-gate.mjs) now runs
0x6046c1f8 to its return. Stock UHD and both 4:3 trials return zero for
AVC and HEVC. The stock format 1 rejection still returns 40197. All
1,440 builds per 4:3 case now finish this function with modeled buffer
completions.

0x6046dd87 takes a0 job and a1 output record, frame `[a2,a3],20`. It
gets four halfwords through 0x6047d58d (a0 output, `[a2],16`), which
calls 0x603efa5b and 0x607118c9. Those wrappers take a0 output and each
uses `[],4`. When 0xa33f3640 is zero, the last routine returns the
fallback 159, 119, 320 and 240 via memory. The movie setup maps these
to 2591, 5183, 1943 and 3887 at record +2848 in all six cases.
The fallback is shared by stock UHD and the 4:3 trials, so it gives
no evidence of sensor readout height.

The test hands one completed record per case to 0x6048254f. This takes
a0 envelope with the job pointer at +12, d0 route 1, frame
`[d2,d3,a2,a3],96`. The harness supplies a 4,124-byte allocation at
0x60023fe6. The stock sender copies 4,096 bytes in three ranges of
740, 60 and 3,296 bytes. The send wrapper 0x60473650 takes a0 message,
`[d2,d3,a2],32`. The replay stops at its call to 0x6004d171, with
d0 queue 0x2017, d1 timeout −1 and a0 send arguments containing the
message pointer and command 16. The copied record retains the
processing pointer, recorder slot and plane dimensions.

The table at 0x6065a784 sends receive index 8 to 0x60481ad1. The
harness supplies the receive-layer pointers and places the captured
message under them. It starts at 0x60481ad6 with a0 pointing to the
receive record and a frame of `[a2],12`. The stock dispatcher reads
route 1 and runs 0x60481d33. The replay stops at 0x604820cd before
0x6047a023, with d0 zero and a0 pointing to arguments whose +4 field
references the copied processing descriptor. The native worker state
at 0x62f5624c retains the recorder slot and the selected codec
descriptor. The handoff carries the 4:3 dimensions to this call.

Treat d0/d1/a0/a1, flags and MDR as volatile on the complete calls
and all registers as volatile at the fragment stops. Register results
from the geometry wrappers are unused. The queue transfer and
allocation are modeled, and native frame processing, sensor output,
and encoder acceptance still require verification.
