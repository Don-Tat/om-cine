---
date: 2026-12-27
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Full-height request versus selectable movie formats

E147 1.1 native-stages.mjs exercised 0x604594b2 with 20 non-error
kinds and 128 combinations of descriptor +4, +6, +8 and +10 through
+13. Of the 19 regular entries, only ID 1 never appeared. Two additional
results, 16 and 20, use a different builder.

0x604595d0 takes d0 kind and d1 formatted selector, returns d0 gate
([d2,d3,a2],36). Its predicate 0x6047196e takes a0 record, [],0.
Across 128 cases it returned the state at +16 when that word was 1
or 2, word +0 and byte +4 were 1, kind +8 was 10 or 11, and word
+12 had bit 2 set. Otherwise d0 was zero. Isolated getter calls for
both kinds and selector 1 returned zero at all five checkpoints of
both fresh standard-avc and group-standard boots (30 samples each).
These are explicit queries, not observations of automatic dispatch.

Job +704 carries the gate. For nonzero gate the wrapper calls
0x6070d283 with a0 request, a1 temporary record, d0 ID, frame
[d2,d3,a2,a3],24, no return used. Both gates gave request +16/+18/+20
of 3904/2160/3840 for kind 10 ID 16 and 4160/2160/4096 for kind 11
ID 20. This supports UHD versus DCI as a hypothesis for these kinds.
Treat d0/d1/a0/a1/MDR as volatile on all calls.

Two additional [cadence trials](2026-12-27-movie-cadence.md) replaced
job +718 with ID 1 in isolated RAM for kind 10 from the first request.
Both AVC and HEVC held 5360/3912/5220 over 1,440 requests each with
the standard gamma curves unchanged. The third field differs from
5208 in the full-height geometry rows. No proof of a compatible stride,
sensor mode, vertical field of view, pixel processing or encoding.
