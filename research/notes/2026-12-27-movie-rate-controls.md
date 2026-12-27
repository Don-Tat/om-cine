---
date: 2026-12-27
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Stock conversion before movie format selection

E147 1.1 native-stages.mjs replays 0x60701dcc up to (excluding)
0x60701df3 with sp+24 pointing to controls, sp+28 pointing to a
synthetic record and d3 pointing to its +16 rate halfword. The block
writes controls +8 (raw rate), +14 (converted rate), +24 (kind).
Treat d0/d1/a0/a1/MDR as volatile. No return from this partial block.

0x60703817 maps d0 record code to d0 kind. Codes 1,5,7 become
0,4,6. 0x607037dd takes the original d0 code and d1 rate, returns
the integer rate in d0 using dispatch table 0x607166fc. Codes
1,5,7,40 divide by 6,4,3,2 respectively. Other tested values
pass through. Both calls use the volatile set above.

All 41 codes passed at 24,30,60,120,121,240. Feeding the stock writes
into [format selection](2026-12-27-movie-codec-geometry.md) for codes
10 and 11 reproduced every previous sweep result. Neither code changes
the rate. Controls +1394 remains separately seeded. No live record
connects these codes or integer rates to the supplied MOVs yet.
