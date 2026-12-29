---
date: 2026-12-29
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Movie Sharpness stops short of the observed REC start request

Paired trials in the compiled Movie emulator image changed one byte in
film 1's private LOOKS record. Sharp Off (−5) and +2 both reached the
active COLOR slot and held through standby. AVC and HEVC each recorded
two 30-sample takes. All four passed strict stop and their four live
card checkpoints. Within each codec, both the 64-byte source request and
168-byte start packet matched byte for byte, and all 30 live display
center digests matched. The observers saw no read of property 0x8119 at
the two known callers or hit at the observed gain and development sites.
The [trial procedure](../../devkit/om-cine/DETAIL.md) keeps host grading
disabled. The emulator display and codec use host frames.

The isolated stock development dispatcher at 0x60513115 takes a0
context, with the request pointer at +4 and output at +12. Its frame is
`[a2],8`. For request types 0 and 15 at request +16, it branches on the
halfword at request +36 shifted right by ten. Class 1 calls 0x60519e3c,
which calls the gain builder 0x60513dbd with a0 context and
`[d2,d3,a2,a3],32`. Class 2 calls 0x60519e63 and leaves the edge word
untouched. Both reach the shared development routine at 0x605196b4.
The trial stops there and asserts the caller. Neither dispatcher path
returned to the harness. Treat d0/d1/a0/a1, flags and MDR as volatile.

With an isolated request and the signed Sharpness input at request
+1624+100, class 1 packed these gains into the high half of output +8.
Class 2 retained the supplied sentinel word in every replay.

| Picture key | Native Sharp Off input (−7) | 0 | +2 |
| --- | ---: | ---: | ---: |
| COLOR (11) | 0 | 115 | 115 |
| Key 2000 | 0 | 82 | 115 |

The extra request fields observed at 0x605163f8 were type 0 and format
1031 for 42 Movie-entry lookups per codec. The lookup helper at
0x60517647 allocates its own request, sets 1031 at 0x605176c4 and frees
it after the lookup. That value describes the helper's lookup input.
The production recorder's dispatch class remains unknown.

## Six originals share the OM-Log400 setting

Four selected AVC originals (PC251494 through PC251497) and both HEVC
originals are tagged OM-Log400 with the same Noise Filter fields. The
[right-rail comparison](../../devkit/om-cine/DETAIL.md) found narrower
8-bit edge transitions even after dividing by the separation of the
two rail edges. Texture in the center of the glass generally has lower
high-frequency contrast in the 8-bit takes. Focus, changing illumination,
framing and the different color signaling remain uncontrolled. These
results keep edge emphasis and fine texture separate when evaluating
a camera-side change.
