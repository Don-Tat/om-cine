---
date: 2026-12-28
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Encoder size uses a code separate from the processing format ID

The [command 21 replay](2026-12-25-movie-recorder-fields-and-rate-input.md)
feeds the observed header through 0x6046efba. At 0x6053c36d the stock
setup passes a request with a size code at +10, a rate halfword at +4,
and codec at +11. Packet +0 supplies the selector from which the setup
derives the size code. 0x604761a3 maps selector 8 to code 6 and 9 to 5.
The older capture field called format at packet +4 is separate.

In native-stages.mjs the harness copies those observed fields into a
separate encoder context for 0x6053e5a7, a0 context, a1 output,
[d2,d3,a2,a3],40. The context offsets are +36 size code, +40 rate code,
+44 secondary rate, +65 mode byte from setup +1, +71 codec, and +74
the byte from setup +8. No register return used. Output +0 is the
requested bit rate, +8 the rate field, +16/+20 the selected dimensions,
and +24/+28 a separate pair fixed at 4096×2160 in these tests.
Its role is unverified.

0x6053ea69 takes a0 context, a1 track, d0 attribute buffer,
[d2,d3,a2,a3],28. The harness supplies the selected size in context
+92/+96. Firmware copies those dimensions to track +8/+12 and calls
0x6053e5a7 natively to fill attributes +104. The parameter bytes match
the direct call. Treat d0/d1/a0/a1/MDR as volatile. Hardware submission
and the production context handoff are outside this replay.

The three standard-range boot captures (Natural AVC, Natural HEVC and
Muted HEVC) all supplied selector 8 and nominal 30. Their replay built
3840×2160 on both codecs, at 100 Mbps AVC and 75 Mbps HEVC.
Holding the other packet fields fixed and using rate code 23 at
packet +6 exercised these paths on both codecs.

| Packet selector | Encoder code | Dimensions |
|---|---:|---|
| 3 | 2 | 1280×720 |
| 6 | 1 | 1920×1080 |
| 8 | 6 | 3840×2160 |
| 9 | 5 | 4096×2160 |

The rate-code trial mapped 23 to setup value 2398, then to encoder rate
field 2397. The four original MOV streams are all 3840×2160 and have
an exact average rate of 24000/1001. The inferred code is consistent
with those files. The actual camera context and exact encoder time base
remain unverified.

The UHD encoder result is compatible in principle with a larger
[processing request](2026-12-28-movie-output-buffer.md) and the same
delivery size. No end-to-end data flow from the larger processing
record to the encoder has been demonstrated. A full-height request
will additionally need a supported encoder size beyond the built-in
UHD and DCI choices checked here.
