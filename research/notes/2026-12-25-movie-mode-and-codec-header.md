---
date: 2026-12-25
status: emulator
areas: [video]
branch: experiment/movie-reference
---

## Picture mode and codec survive together in a recorder header

In four 30-frame ungraded E147 trials, setting 898 was 1 (recalled)
or 2 (Muted via picker) and setting 2131 was 0 or 1. HEVC still uses
the experimental range mapping. At selection, REC start, last frame
and standby, only two bytes of the 56-byte header differed across
the four controls. Offset 10 was 2 or 3 respectively and offset 44
was 0 or 1 respectively. These are observations for two modes only.
Four additional film 1 trials had 11 at offset 10 with either codec.

live.mjs calls 0x60487516 separately in each booted session with a0
pointing to 64 zero bytes and a1 to a guarded 168-byte scratch area.
Frame [d2,d3,a2,a3],36. Return unused. Assume d0,d1,a0,a1,MDR
clobbered. The input and guards remained intact. This is a direct call,
not a capture of a CPU 2 task running during REC.

The [previous trap](2026-12-25-movie-selector-replay-after-packet-copy.md)
followed a clock read. In the isolated emulator, 0x60070b4c with d0
42 and frame [],0 initializes the emulated clock signature. Return
unused, assume volatile registers clobbered. This allows the clock
reader to take the default-date path (status 10501). The synthetic
test uses the observed header and retains the synthetic packet tail.
At +8 all observed headers have zero. With receiver state 0 the wrapper
entered at 0x6048981e returned status zero and advanced to state 1,
without a queue write. Synthetic +8 of 30 instead reached a queue write.
The state transition proves neither encoding nor an effect on pixels.
