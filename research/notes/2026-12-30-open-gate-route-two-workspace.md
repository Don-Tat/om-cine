---
date: 2026-12-30
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## The alternate development route reaches a device clock write

The [open-gate replay](../../devkit/om-cine/open-gate.mjs) adds one
alternate-route frame per codec and size. All six cases use Natural
(job +386 = 2, startup halfword +10 = 2). The harness sets job +52 to
1, leaves job +377 at zero, and retains the native handle at job +12.
0x6046c251 then writes route value 2 at frame +2664. Job +672 is seeded
to zero so the worker follows 0x6048213d after the engine returns.
The replay uses the stock UHD size and the same two 4:3 emulator
layouts as the [software preparation test](2026-12-30-open-gate-development-context.md).
These input flags are synthetic.

0x6046de7e calls 0x6046ad0c with a0 pointing to frame +180 and d0
from job +364. The latter, frame `[a2],8`, calls 0x60465a73 with a0
pointing to the output pair, d0 pool selector, frame `[d2,d3,a2],56`.
With selector 1 it requests 177,152 bytes from pool 5 via 0x604765ab
and 0x605434a9. The harness supplies that allocation and models the
allocator semaphore calls at 0x6047373e and 0x60473754. The firmware
writes the pointer and size at frame +2712 and +2716. In the frame
worker, 0x6047ca26 carries the pointer into the development context
at +8496. The context still has the chosen frame dimensions and
recorder plane pointers at the [previously traced fields](2026-12-30-open-gate-development-context.md).

0x604c991a reads context byte +8752. The native copy at 0x6047c8ac
puts the frame's route value there. The engine records 2 at state
byte +5383 and returns success after preparing that route. The
worker proceeds through 0x60481cc4, 0x6046b00d and 0x6047a226.
0x604b4a00 takes d0 context and d1 stage limit (65,535 from this
caller), frame `[d2,d3,a2,a3],28`. It invokes the installed callbacks.
The list at context +9100 contains 0x604cb324, 0x604cb341, and
0x604cb3b4 in that order. The second callback runs through
0x604c9efb, which builds commands 18 and 19 for 0x604af7d8.

0x604af7d8 takes d0 command, a0 development context, a1 pointer to
buffer arguments, and d1 stage record, frame `[d2,d3,a2,a3],96`.
In a1 the low and high words of the address are followed by the
byte quantity the caller calculated at 0x604ca12f and 0x604ca178.
The worker issues command 19 only after command 18 passes its slot
check. The command layouts were identical across codecs at each size.

| Output | Command 18 offset / bytes | Command 19 offset / bytes | Span implied by commands |
| --- | ---: | ---: | ---: |
| 3840×2160 | 0 / 4,224 | 4,224 / 17,408 | 21,632 bytes |
| 3840×2880 | 0 / 3,968 | 3,968 / 187,392 | 191,360 bytes |
| 5184×3888 | 0 / 3,968 | 3,968 / 187,392 | 191,360 bytes |

The 4:3 command span exceeds the requested workspace by 14,208 bytes.
That is a separate bound from the recorder ring and pool 92. The test
stops before 0x604a1ab6 writes 0x00020000 to clock register 0x98800344.
It records the argument mismatch without running hardware or assuming
that hardware writes the full span. The 4:3 route needs workspace and
device validation before camera use. Treat d0/d1/a0/a1, flags and MDR
as volatile on complete calls, and all registers as volatile at stops.

The [native allocator follow-up](2026-12-30-open-gate-workspace-pool.md)
measures the rounded extent and verifies a larger request in the emulator.
