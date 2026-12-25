---
date: 2026-12-25
status: emulator
areas: [video]
branch: experiment/movie-reference
---

## Movie filter settings survive the handoff to MVR_MOVIE

The [decoder test](2026-12-25-movie-command-reply-and-decoder.md) now
continues through two stock wrappers in native-stages.mjs. Synthetic
states and envelopes isolate the routing. Only the three signed fields
at +52 match the filter trials. Other input bytes are zero. Emulator
base stubs supply memory operations. No scheduler or sensor runs here.

1. Enter MVR_MAIN at 0x604841de after the prologue with a0 pointing to
   {queue, command, message, request, context}, five little-endian words.
   Frame mask 0x20, size 12. Queue 0x2001 command 16 writes index 2 at
   context+35. State 3 calls 0x60486c8c and caches all 64 bytes at
   0x62f57a78. Stop at 0x604843b7 after the handler.
2. States 4 and 6 enter 0x60486fef. The packer 0x60487516 takes a0 input
   and a1 output. It moves six bytes from +52 to +160. Stop at the
   queue write 0x6004d171 before delivery. d0 is 0x2003 and a0 points
   to a message pointer and length 16. The message names reply queue
   0x2002, command 21 and the 168-byte block. Only bytes 160 and 161
   differ between Off and High in each pair.
3. Manually rewrap that message for MVR_MOVIE at 0x6048981e, a0 as above,
   frame mask 0x30, size 16. With receiver state 0, context+20 becomes 1.
   Stop at 0x60489ac7 in handler 0x60489a89. All 168 bytes match at
   0xa32e9178 after prefilling the destination with a distinct sentinel.

Both calls stop early. No return values observed. Assume all registers
clobbered. Actual recording states, downstream filtering and any change
to encoded pixels remain unknown. The next call is 0x6046f94a.
