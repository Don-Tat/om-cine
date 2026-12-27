---
date: 2026-12-27
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Which geometry row supplies the two scales?

On stock E147 1.1, native-stages.mjs calls 0x60501d7c with a0 pointing to
a synthetic context and the descriptor pointer at +4. The result is two
words at +164 and +168. No register return used. Allow d0/d1/a0/a1/MDR
to change, call frame [d2,d3,a2,a3],20. The nested 0x604ad64b takes the
low byte of d0 and returns a0 into 0x60663674, changing d0/d1. Indices
48 and up default to zero.

1,377 calls checked both output words and watched CPU reads of the table.
Descriptor byte +16 equal to 0 takes the index from +1585, 3 takes +1095,
and 1 reads row 10 despite UHD indices in both fields. Each scale starts
as the corresponding word at +0/+4 times the byte at +22/+23. For kinds
0 and 3 a halfword at descriptor +38 equal to 3 or 5 times row width
(+8) multiplies Y by that ratio. In this case kind 0 also multiplies X by
one plus twice the upper three bits of byte +56. Tested bit values 0,1,7.
No proof of physical scale units.

Analysis of byte stores (d0 low byte, no register result) gives possible
upstream sources. 0x604b0b75 copies +499 and 0x604b7217 copies +416 into
+1585. 0x604b76a4 copies +416 from a 480-byte array element into +1095.
0x604c6ff8 and 0x604c81c6 store constant 10 into +1095. Shared offsets
do not establish the identity of the descriptor across call paths.

With the pinned Caduceus build, standard-avc and group-standard passed
verify_live.py --strict-stop (30 frames each). Neither trace hit any
of the five stores, scale routine, accessor or sensor selector from
pre-switch idle through standby. Rate and noise probes fired in both.
A row 10 read alone cannot demonstrate full-height movie capture.
