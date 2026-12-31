---
date: 2026-12-31
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Stock startup makes pool 41 available to the image-post path

The [movie completion replay](2026-12-30-open-gate-movie-completion-handoff.md)
sets a recording flag on the isolated 5184×3888 HEVC job. With the
original reduced initialization, a 739,264-byte request for pool 41
returns 40199. The pool map at 0x606e26e0 points to 0xa31f9d74,
whose page size field is still zero. The replay keeps this case
as a control.

The stock startup entry at 0x6054336a includes a fragment from
0x60543427 to 0x60543446. The fragment takes no register arguments
with a frame of `[],8`. Its call to 0x6053fe94 uses a0 pool
control, d0 base 0x7f912a00, d1 size 183,500,800, a1 flags 0x110,
and 4,096 pages at caller SP+4. Running that fragment sets the
expected bounds and 44,800-byte page size. The recorder then makes
two successful allocations, 739,264 and 2,580,480 bytes, with
separate ranges inside the stock pool.

The recorder sends two messages to queue 0x200f, command 1 from
0x60481604 and command 2 from 0x6048167a. The replay supplies
separate emulator allocations for the message records requested at
0x604814f4 and 0x6048156c. It verifies that both messages contain
the same two pool addresses in their respective fields.

Queue 0x200f runs the image-post task at 0x6048b2b0. Its receiver
is entry 5 at 0x6065a784, pointing to 0x6048b2f7. The replay
calls the receiver body at 0x6048b2fc with a0 receive record and
frame `[d2,a2,a3],40` after the stock image-post initializer
0x6048b578 with frame `[],4`. Command 1 reaches 0x6047469c
with d2 zero, indicating a separate missing working buffer in
the isolated task. It returns 40199. Command 2 returns zero
and calls 0x60474622 for both addresses. That release takes d0
buffer selector, d1 address, a0 pool selector 1 and a1 mode 3
with frame `[d2,d3,a2,a3],60`. The replay verifies both addresses
can then be reallocated via 0x60474579, which takes d0 buffer
selector, d1 pool selector, a0 address output and a1 mode with the
same frame. Treat d0, d1, a0, a1, flags and MDR as volatile.

The pool failure was specific to omitted initialization in the
isolated replay. The image-post queue is distinct from queue 0x200e,
which the selector-3 recorder task at 0x604806ca listens to via
0x6004363c. The experiment verifies native pool use and cleanup.
Video encoder submission, pixel output and camera recording remain
unverified.
