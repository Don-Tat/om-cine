---
date: 2026-12-27
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Event 1 uses the primary request tail as the control source

E147 1.1 native-stages.mjs runs two setup fragments. 0x607017e3 up
to 0x60701876 builds a table at sp+68. 0x60705f7f with a1 that table
through queue initialization (stop before 0x607062c7) registers
0x6070606b at 0x62a6a634 and 0x60701c9e at 0x62a6a538.

0x60706408 with a0 start, d1 event 1 takes the primary pointer from
start +48. It passes primary +804 in a1 through slot selection and
both callbacks, with a0 pointing to a stack result and d0 the sequence
at primary +844. Stop before allocation at 0x60701caa. a2 now holds
the formatted record pointer from primary +812. Resume at 0x60701cb1
with a0 harness controls and the saved stack and a2. Stop before
0x60701df3 as in [control replay](2026-12-27-movie-control-globals.md).
Kind and rate therefore come from primary +804 and +820. All fragments
are partial, no return assumed, treat all registers and MDR as volatile.
Slot completion and release are outside this replay.

324 synthetic dispatches from the two gamma sweeps preserved all prior
results including 60 AVC trials. The primary fields and sequence are
harness inputs. Both fresh standard-avc and group-standard boots passed
30 samples and strict stop. All five checkpoints per boot matched the
registered pointers, but event history at 0x62a6a5ac, initial request
kind and rate at 0x62a699e0 and 0x62a699f0 and six slot pointers at
0x62a6a680 + 400*i + 392 were zero. Fixed initial request observations
cannot exclude a later replacement of the primary pointer. No active
recording format inferred. Trace the producer of the request tail next.
