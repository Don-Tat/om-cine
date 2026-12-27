---
date: 2026-12-27
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Zero is accepted by the movie format predicate

Fresh gamma-sweep-avc and gamma-sweep boots each passed 30 samples.
At configured, selected, started, lastFrame, standby and all 11 range
checkpoints, the halfword at 0x62a6a0f6 was zero and 0x62a6a230 and
0x62a6a232 both held 100. These could still be initialization values.
Do not infer recording fps from them.

Extend the [control replay](2026-12-27-movie-rate-controls.md) back
to 0x60701cbc with a0 and d0 controls, a2 formatted record or null.
Same stack inputs and stop, d3 now set internally. Treat all working
registers and MDR as volatile across this partial block. It copies
the globals into +1394 and +1384/+1386 respectively. 0x60701b6b
takes d0 selector, d1 first value, a0 second, returns second in d0
only for selector 1, otherwise first (low halfwords). Confirmed +1432
with unequal synthetic values and +1431 with the formatted codec.

0x603cf8ef stores d0 low halfword to 0x62a6a0f6. Replay calls this
setter, writes the pair directly and restores all three. Static only,
0x60705e97 stores d0/d1 to the pair under synchronization. Neither
setter needs a return value here. Assume d0/d1/a0/a1/MDR volatile.

The dispatch at 0x605b2894 in 0x603cf8f8 accepts 0,1,2,3,6,8,12,15,
24,25,30,50,60. Tested 0 through 61 across 19 formats, 22 records and
two routes (51,832 caller checks). With observed zero, replay still
flags formats 11/12 for selector 1 with member 255 on both codecs,
252/251 on AVC and 253 on HEVC. Standard stays clear. No evidence
yet of the active format ID or the flag's effect on recorded pixels.
