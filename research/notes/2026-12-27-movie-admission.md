---
date: 2026-12-27
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Event admission and format-dependent descriptor field

Both standard-avc and group-standard boots passed 30 samples and
strict stop. The byte at 0x62a6a008 was 1 at all five checkpoints
per boot. This enables the tested event path but does not generate
events. With zero, kinds 10 and 11 hit the early return at 0x60702644.
0x603cf88e takes d0 kind and returns 1 for both.

In native-stages.mjs continue [dispatch](2026-12-27-movie-dispatch.md)
through 0x607025ed (a0 start, a1 primary +804, d0/d1 output pointers,
stack +4 pointer to controls pointer). Stop at 0x60702816 after the
native preparer. Correction to the previous handoff to 0x60702f9c,
a1 is primary +804 rather than primary itself. Observed d0 zero on
the first probe. The new test lets firmware pass the arguments.

Resume with the saved working registers after optional RAM ID change.
0x6070b65e (a0 controls, d0 zero) calls 0x60458a43 (a0 job, d0 zero).
Within that path 0x60465479 takes a0 job, indexes 0x60657290 with
byte +718 and writes a halfword at +706. Stop at 0x6047edf5. Running
further in the isolated harness encountered an unmapped execution
target. No inference about camera failure. The request builder is
still called separately. No CPU read of request +12 through +21
was observed inside that builder in the full-height AVC probe.

Replay 0x604639da until 0x60463a2d separately with sp+32 job,
sp+36 scratch destination and sp+44 synthetic pointer to job +4.
Verified job +706..709 copied to +640 and +384..399 to +248.
No return relied on for partial paths. All registers volatile across
segments, d0/d1/a0/a1/MDR volatile on leaf calls.

Across 7,582 dispatches in the two [height](2026-12-27-movie-height.md)
sweeps the copied halfword was 255 for IDs 13,14,18,19 and 0 for ID 1.
All previous reported fields matched. The meaning of this extra field
and the 5220 versus 5208 difference remain unresolved.
