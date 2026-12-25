---
date: 2026-12-25
status: emulator
areas: [video]
branch: experiment/movie-reference
---

## The lab acknowledges MOV_COMMAND before CPU 2 handles it

In each of the four Noise Filter runs, the parameter pointer sent by the
firmware matched exactly one outgoing TAKE_FUNC request between dispatch and
return. It was synchronous MOV_COMMAND 16 on queue 0x2001. The pinned
om-emu src/lab/take.mjs sync_request records TAKE_FUNC_IMDFUNC and
answers status 0 itself. The cross-core send described in the earlier
[trace](2026-12-25-movie-noise-filter-command-trace.md) is a stock code
path inferred by analysis. These runs stopped at the emulator hook.

Static analysis of 1.1 puts CPU 2 task 0x2002 MVR_MAIN at 0x60483bfe.
Flag 4 selects the queue at 0x60043622. The receiver at 0x6047ddc6
selects entry zero of 0x6065a784, pointing at 0x604841d9. That wrapper
decodes the command before calling 0x60484211.

Separately, native-stages.mjs calls the stock decoder at 0x60483f46
with d0 queue, d1 command and a0 pointing at a scratch word. The call
frame saves d2,d3,a2,a3 with 48 bytes. Treat d0,d1,a0,a1 and MDR as
clobbered. Both calls returned d0 low half zero. Command 16 wrote 2
and command 17 wrote 4. This tests translation only. How the downstream
state machine uses the Noise Filter field remains open.
