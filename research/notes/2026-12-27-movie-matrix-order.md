---
date: 2026-12-27
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Matrix order changes both film mixes

native-stages.mjs ran the original E147 1.1 builder in isolation with key
11 and five zero stack words. The selector lookup returned pointers for
1–4, 145–152, 161–168 and 177–184. These are lookup inputs, with no
established correspondence to a particular movie mode. Read the matrices
from the local image at runtime. No firmware tables exported.

After deduplicating the Portra and Ektar mixes from booted AVC and HEVC
runs and adding identity and a stress mix, 116 builder cases matched the
integer model in native-color.mjs (28 selectors and zero × four inputs).
The builder left-multiplies the input by the selected adjustment. For
the film order specified by firmware/src/colourmix.inc we separately
called multiply with the film on the left and the selected matrix on
the right, then row scaling. All 112 results matched. Reversing order
changed 84 normalized results, every nonidentity case. Also checked
five synthetic rows covering zero sums, signed division and clipping.

Calling conventions, with d0/d1/a0/a1 and MDR treated as volatile:

- 0x60514687 d0 selector byte returns a0 matrix pointer or null, [],0.
- 0x605147a2 a0 output (20 bytes), a1 input, d0 key, d1 selector,
  [d2,d3,a2,a3],84. Result in memory, final halfword zero.
- 0x60514290 a0 output, a1 left and d0 right Q8 matrices, [d2,d3,a2,a3],116.
- 0x605144ef a0 output, a1 input, [d2,d3,a2,a3],20. Result in memory,
  off-diagonals truncated toward zero and limited to ±511, diagonal
  restores row sum 128.

These tests supply the coefficients as synthetic input. No movie REC
call to the builder was observed. The photo-only guard remains intact.
Do not apply a second stock matrix to already developed camera footage.
