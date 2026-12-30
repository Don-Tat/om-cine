---
date: 2026-12-29
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## The recorder can release a rejected frame's processing buffers

The [open-gate replay](../../devkit/om-cine/open-gate.mjs) fills every
recorder slot with mark 4. The stock picker returns a held slot, as
in the [sizing experiment](2026-12-29-open-gate-recorder-sizing.md).
The test now intercepts 0x6046d12f after the picker returns d0 and
before the caller writes the chosen address or marks its slot. This
interception runs entirely in the emulator harness.

When the returned slot has a nonzero mark, the test clears the release
address at record +160, sets d3 to 40199, and takes the frame builder's
stock error path at 0x6046d3cc. The stock processing builder returns
40199 and leaves the frame descriptor empty. Every existing mark
survives. Releasing one slot lets the next request reuse it, and the
ordinary success path still builds all 1,440 descriptors for each
candidate.

The test also enters the native frame caller at 0x604829be with its
existing frame `[d2,d3,a2,a3],128` and synthetic output and job
pointers at stack +12 and +16. It observes 40199 at 0x604829ce. The
error path calls 0x6047e519 with a0 job, frame `[d2,a2],12`. This
routine releases the job's processing handles and returns cleanup
status in low d0. The test verifies the returned slots in pools 92,
45, 113, and 114. At 0x60482af6 the native call to 0x604707e2 sees
d0 zero and d1 mask 4. That address leaves every occupied recorder
slot marked. Treat volatile registers and MDR as clobbered, with no
register guarantees at the fragment boundaries.

The caller logs the error. The harness sinks the diagnostic UART byte
call at 0x600213f3 because the isolated emulator has no UART at that
address. The replay stops at 0x60482afd before freeing the parent job
record, which was supplied by the harness. The full path ran in stock
UHD AVC and HEVC and in both 4:3 sizes on each codec.

Live recording continuity, timestamp handling for a dropped frame,
and ownership of free slots across concurrent producers need
verification before translating the emulator guard to firmware.
