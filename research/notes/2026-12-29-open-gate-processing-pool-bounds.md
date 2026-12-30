---
date: 2026-12-29
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Larger processing slots share stock memory with pool 7

In [open-gate.mjs](../../devkit/om-cine/open-gate.mjs), run the stock
startup pool initialization in a detached E147 1.1 image. The pool 92
setup at 0x60540fe8 uses 0x60543a54 with a0 pool object, d0 buffer base,
d1 bytes per slot, a1 pool ID shifted left eight bits and the slot
count at the caller's stack +4. Its frame is `[d2,a2],12` and it
returns the pool object in a0. The trial edits the count at 0x60540fc0
and slot size at 0x60540fdf. It also edits the byte count supplied to
the debug range registrar at 0x6046cbfa. All three edits check stock
operands before changing them. Pool 7 keeps its stock setup.

The test allocates individual handles through the same stock wrapper
used at 0x60460a34. The wrapper at 0x6046163c takes a0 handle output and
d0 pool ID shifted eight bits, frame `[d2,d3,a2,a3],72`. It returns
status in d0 and writes a halfword handle. 0x60458f3c takes the handle
in d0, frame `[d2,d3],52`, and returns an address in d0. Treat
d0/d1/a0/a1, flags and MDR as volatile on these calls. For every layout
the extra allocation returned 40199 with a zero handle. The stock
release freed its slot and the next allocation reused that handle and
address. The processing builder 0x6046cb9e reported the same base in
the processing record and debug range, and reported the trial byte
count in the latter.

The stock pools overlap. Pool 92 starts at 0xafd58180 and its four slots
span 71,884,800 bytes. Pool 7 starts at 0xb3717580 and all four of its
slots fit within the tail of pool 92. The isolated allocator granted
handles for both IDs simultaneously. The test read the addresses and
released the handles. It performed no image writes to those addresses.
Actual stock scheduling and whether the pools are ever active together
remain unknown.

| Layout | Slots in pool 92 | Bytes per slot | Bytes shared with pool 7 |
| --- | ---: | ---: | ---: |
| Stock | 4 | 17,971,200 | 11,332,608 |
| Trial at one byte per input sample | 3 | 20,968,320 | 2,352,768 |
| Trial at one byte per input sample | 2 | 20,968,320 | 0 |
| Trial at two bytes per input sample | 1 | 41,936,640 | 0 |

The sizing estimates use the 5360×3912 fields in the isolated format 1
record. Actual packing and pitch remain unknown. The stock pool 92
extent alone allows three slots in the one-byte trial, while keeping
clear of pool 7 allows two. The two-byte trial has one slot, so its
ability to sustain a movie depends on when the consumer releases it.
Sensor delivery, other memory occupants and data movement still need
verification. These layouts are emulator experiments.
