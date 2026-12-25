---
date: 2026-12-25
status: emulator
areas: [video]
branch: experiment/movie-reference
---

## Replay booted settings after the movie packet copy

The [packet test](2026-12-25-movie-filter-packet-second-task.md) stops
before a selector check. Its isolated property store supplies selector
zero, which the stock branch rejects. To check the booted lab instead,
the four Noise Filter trials read 0x60063380 with d0 key, d1 bank,
a0 zero, frame [d2,d3],12. Use low d0 and assume d0,d1,a0,a1,MDR
clobbered. Key 0xf021 at bank zero gave 1. At bank 1, keys 0xf031,
0xf041 and 0xf061 gave 8, 8 and 30. All five checkpoints agreed in
each run. These numbers do not distinguish AVC and HEVC.

The second isolated run writes those four values at +45, +0, +4 and
+6 (halfword), respectively, before handing the packet to MVR_MOVIE.
Remaining fields still come from the isolated lab. In states 4 and 6
with receiver state zero, 0x6046f94a returned low d0 zero at 0x60489adc
for both filter values. A separate call with a0 pointing at the copied
packet, frame [d2,d3,a2],60, stopped at 0x608be278 with d0,d1,a0,a1
equal to 0,8,4,3 in every case. The first argument comes from +40 and
remains synthetic. Assume all registers clobbered at the early stop.

This selector path does not explain the Noise Filter effect. A longer
run reached an SCPU command and trapped before the next send. No pixel
processing or in-camera recording is demonstrated.
