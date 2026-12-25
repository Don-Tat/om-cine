---
date: 2026-12-25
status: emulator
areas: [video]
branch: experiment/movie-reference
---

## The 472-byte recorder block feeds MOV metadata

In the [recorder field test](2026-12-25-movie-recorder-fields-and-rate-input.md)
the stock E147 serializer at 0x6053f05d takes a0 pointing to the 472-byte
block, a1 scratch and d0 zero, frame [d2,d3,a2,a3],64. Stop at 0x6053f53e
before thumbnail handling. No return observed, assume all registers
clobbered. The pointer at sp+24 leads to OMDS and the 519-byte prms box.
The emulator test checks each of the independently varied inputs against
the corresponding output field. Relative to OMDS, mode +282 matches
block +196, codec +520 matches +444 and three big-endian signed halfwords
at +431 match little-endian values at +352.

In all four original camera movies, OMDS is 16 bytes into the payload of
moov/udta/TAGS. The codec codes match the video streams. All four filter
triples match the Off trial. The AVC mode codes differ from each other
and from both HEVC clips. No mode names inferred. This establishes a
metadata consumer. It does not establish a pixel-processing consumer.
See [the comparison](../../devkit/om-cine/DETAIL.md).
