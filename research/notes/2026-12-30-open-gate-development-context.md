---
date: 2026-12-30
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## The development converter rounds the full-size AVC pitch up

The [open-gate replay](../../devkit/om-cine/open-gate.mjs) now initializes
the development context and follows the native worker through its
software development path for one frame per case. The six cases are
stock UHD, 3840×2880, and 5184×3888, each with AVC and HEVC. The
harness supplies heap allocations and transfers the captured message.

0x6046bce0 takes a0 for a 60-byte output and a1 for the job, frame
`[d2,d3,a2,a3],40`. It builds the startup packet and returns zero in d0.
0x604b374b takes that packet in a0, a status halfword pointer in a1,
and d0 zero, with frame `[d2,d3,a2,a3],36`. The initializer returns an
allocated context in d0 and success via the status pointer. The harness
provides 0x60023fe6 with an isolated heap and installs the returned
context pointer at frame record +132 before the native sender runs.

At 0x604820cd the worker calls 0x6047a023 with a0 pointing to two
pointers (context, descriptor) and d0 zero, frame `[d2,d3,a2,a3],52`.
The worker enters 0x6047a1b7 with a0 pointing to the context pointer
and frame `[d2,d3],40`. It dereferences a0 and calls 0x604b3e06,
which takes the context pointer in d0 with frame `[d2,d3,a2,a3],112`.
At that entry the context retains the five geometry halfwords at +82,
source pointer at +64, two recorder plane pointers at +7508 and +7516,
and pitch, width and height at +7526. Both region conversions through
0x6052d50e ran. The engine returned zero at 0x6047a1c9, and the worker
reached 0x6048212e with zero after the wrapper. Treat d0/d1/a0/a1,
MDR and flags as volatile on complete calls, and all registers as
volatile at the fragment stops.

The earlier 5184×3888 AVC trial put 5,312 in the recorder descriptor.
The native converter rounded it up to 5,376. The independent replay
calls 0x6047b594 with a0 pointing to that old 76-byte descriptor, a1 to
the output, d0 = 4, d1 = 0, frame `[d2,d3,a2,a3],36`. It returns zero
and stores the rounded pitch at output +18. 0x6047d054 selects the
alignment for the descriptor, and 0x6047b5f5 stores the rounded pitch.
Without adjusting the plane layout, the second plane would start
248,832 bytes earlier than the full-height first plane implied by
the converted pitch under the candidate packing model.

The updated trial allocates with the rounded pitch. The plane boundary
is 20,901,888 bytes from the slot start, and five slots of 31,352,832
bytes fit in 156,764,160 bytes. The UHD, 3840×2880 and all HEVC test
pitches from the earlier replay already matched native conversion.
All four candidate layouts repeated 1,440 descriptor builds, holding
and releasing slots with modeled completions.

The isolated engine's backend selector stayed zero in every case
(the context +10276 points to state, byte +5383 in that state).
The zero status covers this software path. Actual backend dispatch,
sensor readout, buffer writes and H.264/H.265 encoding remain open.
