---
date: 2026-12-30
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## The alternate development path sends an auxiliary register image

The [open-gate replay](../../devkit/om-cine/open-gate.mjs) follows the
alternate route after the [workspace check](2026-12-30-open-gate-workspace-pool.md).
Both codecs run stock UHD and the two 4:3 sizes with the larger
workspace. The undersized 4:3 controls still stop at the clock gate.
The replay gives the emulator a register file at just the addresses
used by the driver. It supplies no completion interrupt or image data.

0x6048ed7d passes a0 request into 0x604a256e (a0 destination, a1 request,
frame `[d2,a2,a3],16`). 0x6052fb83 takes that destination in a0, frame
`[d2,d3,a2,a3],72`, and returns zero before the driver starts.
0x60530188 takes a0 driver record, frame `[d2,a2],12`. It calls
0x604a1aa3 with no inputs, frame `[],0`, which raises clock bit 17 at
0x98800344. The driver writes 1 to 0x9c500004 and reads it back. A
second clock write at 0x98800364 sets bit 3. The driver passes the
register image at record +8 to 0x605302d5.

0x605302d5 takes a0 device base 0x9c500000 and a1 register image,
frame `[d2,d3,a2,a3],32`. The observed mode writes one word at device
+0x400 and 213 words at +0x418 through +0x768. Bit 12 of image word
+28 is set, so the driver skips the banks at +0x1800 through +0x2c00.
Mode 1 copies a separate 1,024-word table from the pointer at image
+2788 to +0x3000 through +0x3ffc. The replay observes each write and
reads the same data back from the register file. Raw register images
are kept local to the replay.

0x605301fa runs with no inputs and frame `[],4`, then writes 1 to
0x9c50000c and 0x9c500018 in that order. The worker later enters
0x60530240 from 0x605303c6 and the replay stops at 0x6053024a before
it writes to 0x9c500020. Treat d0/d1/a0/a1, flags and MDR as volatile
on complete calls and all registers as volatile at stops.

The register image's first region is 43×33 for UHD and 43×31 for
each 4:3 trial, matching the first auxiliary region from the workspace
trace. All 214 configuration words and 1,024 table words match across
codecs for UHD. They also match across both sizes and codecs for the
4:3 inputs, with a difference from UHD. The main recorder dimensions
remain correct in the earlier engine context. This transaction shows
the auxiliary request reaching its start write. It leaves the full
frame's processing, device completion and sensor activity unverified.
