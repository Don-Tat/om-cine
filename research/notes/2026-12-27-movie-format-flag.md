---
date: 2026-12-27
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## The range predicate feeds a format request flag

The [range predicate](2026-12-27-movie-range-records.md) uses control
+718 as a format ID in this caller. These IDs must be kept separate from
picture mode keys. Analysis of the caller places its halfword return at
stack +58, offset 22 in the temporary starting at +36. Replay hands
the result to the next routine explicitly. The enclosing task did not run.

Stock 1.1 emulator calls, d0/d1/a0/a1/MDR volatile. Only the lookup
returns a pointer. Other outputs below are read from memory.

- 0x6070c981 takes d0 format byte and returns a0 row or null, [d2],4.
- 0x60702d2f takes a0 request, a1 controls (+704 zero, +718 ID),
  d0 temporary, [a2,a3],16. It calls 0x6070c652 with a0 request, a1
  temporary, d0 ID with top bit set, d1 zero, stack +4 one,
  [d2,d3,a2,a3],48. Store at 0x6070c74e sets request +58 when temporary
  +22 equals one and the format row's halfword +36 is zero.
- Alternate caller branch 0x603eaaf2 takes the same arguments as
  0x6070c652, [d2,d3,a2,a3],48.

For all 19 IDs returned over 256 lookup inputs, both branches wrote the
same three dimension fields from row +6 to request +16. Changing only
the temporary halfword 0 to 1 changed just byte 58 of the first 1024
request bytes for 18 IDs via the wrapper (exception ID 1), and none via
the alternate branch. All 330 range-record cases also passed the
predicate value into the wrapper and matched the resulting flag.

17 IDs match at least one geometry row on all three fields. IDs 11 and
12 uniquely match rows 19 and 22. IDs 13, 14 and 19 uniquely match 27,
28 and 33. ID 1 has 5360 and 3912 but its third value 5220 differs from
5208, so it is not an exact full-height match. No active readout inferred.
The booted group-color and standard-avc 30-frame strict-stop controls
passed with no format lookup, builder, flag or predicate hits.
