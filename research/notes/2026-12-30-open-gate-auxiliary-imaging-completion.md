---
date: 2026-12-30
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## The stock completion handler lets the movie worker reach a second imaging device

The [open-gate replay](../../devkit/om-cine/open-gate.mjs) continues
after the [auxiliary register transfer](2026-12-30-open-gate-imaging-register-transfer.md).
The native code arms the device and waits on event flag 290 with mask
0x80000000, OR mode and a 1,000-tick timeout. The call to 0x60038ea5
at 0x604b018b passes the event in d0, the mask in d1, the result word
pointer in a0, the mode in a1 and the timeout at caller SP+4. Its
frame is `[d2,d3,a2,a3],40` and its return status is in d0 at
0x604b0192.

The emulator supplies bit 0 in the device's write-one-to-clear
status register at 0x9c500020. It runs the body of the stock
handler for interrupt 298, registered at 0x604ae1d8. The handler
starts at 0x604ada01. Its body at 0x604ada06 uses the live device
state and a separate emulator stack with frame `[d2,d3,a2,a3],24`.
The handler combines status with the enable word at 0x9c50002c,
checks the core, acknowledges the bit and clears its enable. The
replay observes the handler's completion path call the kernel
event-post wrapper at 0x6004cd97 with d0=290 and d1=0x80000000.
The emulator models the kernel post and releases the wait only
after observing that exact event. Both interrupt registers read
zero after the acknowledgment. Treat d0, d1, a0, a1, flags and MDR
as volatile across calls.

With the modeled event, the auxiliary callback returns zero in d2
at 0x604ca1ed. The worker enters the third callback at 0x604cb3b4
with the same development context in a0. That stage calls 0x604b5d3e
at 0x604cac2f. The observed inputs are a0 context, a1 zero, d0 mode
1 and d1 a pointer to the request output slot. The frame is
`[d2,d3,a2,a3],24`. The request dispatches command 23 in d0
at 0x604b5e26 and reaches 0x604a2b97. That instruction would write
d0 to a different imaging device, at 0x9c20000c. The replay stops
before the write. The word is 0x980d1 for UHD and 0x982d1 for both
4:3 sizes, with each result matching between AVC and HEVC.

With the same UHD AVC input and no modeled event, the kernel wait
returns -25 in the isolated emulator. The auxiliary callback records
40648 and the third callback is skipped, even though the outer
worker returns zero. The native pool can immediately reallocate the
released auxiliary workspace. The emulator supplies no pixels and
stops before the second device runs. The meaning of the changed
register bit, full-frame image output and sensor readout remain
unverified.
