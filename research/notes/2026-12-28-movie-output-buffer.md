---
date: 2026-12-28
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## The full-height request fails downstream output size selection

E147 1.1 native-stages.mjs calls 0x6046cb9e on the allocated job.
Arguments are a0 job, a1 auxiliary record, d0 destination, frame
[d2,d3,a2,a3],36. d0 is status. In this replay destination +102 and
+138 are supplied explicitly. The latter is a candidate geometry row.
The active row source during camera REC remains unknown.

The builder copies the allocated buffer address into destination +180
and registers it via 0x6045a91a with a0 address, d0 index zero and d1
17971200. No register result. These are debug registration tables,
consistent with the older [grain study](2026-11-05-grain-on-color-own-grain.md).
The recorded length matches pool 92 slot spacing. Pixel packing and
actual bytes written remain unknown.

0x60461533 takes a0 output, d0 format, returns two halfwords via a0
by halving the pair from table 0x606572c2 (stock calls ABI from its
caller). The stock builder placed this pair at destination +204/+206.
The nested 0x6046cc55 takes a0 job, a1 auxiliary record and d0 destination,
frame [d2,d3,a2,a3],52. It chooses an output size by job +400, format
ID and a column derived by 0x6046a18e (d0 setting, d1 level, a0 column
output, d0 status, [d2],4). All calls treat d0/d1/a0/a1/MDR as volatile.

| Job +400 | Width table | Height table | Maximum height in 24×5 entries |
|---|---|---|---:|
| 0 | 0x60657c88 | 0x60657d78 | 2916 |
| 5, 21 | 0x60657e68 | 0x60657f58 | 2449 |
| 6 | 0x60658048 | 0x60658138 | 2916 |

ID 1 has zero half-size and zero output width/height for all five
columns in all three tables. With ID 1 and row 0, the builder first
writes the 5184×3888 pair from that row, then returns 40197
(0x9d05) before accepting an output size. This explains why seeing
the full-height geometry fields in memory was insufficient.
IDs 13, 14, 18 and 19 passed the size subroutine with the supplied
rows 27, 28, 32 and 33. In the job +400 equal to 0 branch they
produce respectively 3840×2160, 5184×2916, 4146×2186 and 5184×2734.
These pairs belong to the processing record. The recorded MOV
dimensions are a separate encoder choice. The outer 0x6046c1f8
probe also returned 65328 for widescreen with the synthetic context.
Further processing and encoder admission remain unverified.

For each replayed standard picture mode/codec combination, the probe
held four native allocations from 0x6070b65e (a0 controls, d0 zero,
d0 status, [a2,a3],24). An additional call returned 1 with zero handles.
After releasing a non-head buffer via the existing release check,
the next call returned the same buffer address and handles. The three
other buffers remained held. All four allocations were then released
and availability verified. This tests pool exhaustion and recovery.
Scheduling, DMA and encoder throughput still require validation.
