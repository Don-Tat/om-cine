---
date: 2026-12-28
status: emulator
areas: [video, stock-reuse, tone-colour]
branch: experiment/movie-reference
---

## Natural and Muted share gamma but select different luminance tables

After replaying the [movie job key](2026-12-27-movie-gamma-selector.md)
and RGB gamma, set context +60 to 0x4134063e and call stock E147 1.1
0x60518db2 with a0 context and [d2,d3,a2,a3],176. The builder refers to
request +4 and output +12 through the context. Read the table pointer
from output +3828. No register return used. Treat d0/d1/a0/a1/MDR as
volatile. This is the separate [luminance stage](2026-12-12-highlight-shadow-measured-over-usb.md).
It produces 256 u16 entries in 10-bit units.

With range zero and variant zero, mode 2 Natural selected 0x6068cd08,
an identity table for the tested interpolation. Mode 3 Muted selected
0x6068d308. The three RGB gamma hashes agreed across those two modes,
while the luminance hash differed. For each tested standard mode and
codec pair, 1,440 isolated firmware requests retained the same
luminance and RGB gamma hashes. The variant and other request fields
are synthetic. Actual REC has a stand-in for the sensor and encoder.

The optional native-stages.mjs mode takes an instrumented pipeline.json
with a standard-range recorder header and verified mode, then accepts
even-sized full-range yuv420p10le frames on stdin. The replay checks
the luminance hash before applying that table. The host interpolates
the curve on luma samples and passes through chroma. The chosen
spacing uses identity anchors at multiples of four through 1016 and
a final anchor at 1023. That interpolation is a host approximation.
Stock tables remain in local process memory. Only aggregate hashes
are reported. The RGB gamma curves are verified but omitted from the
display-referred preview to avoid a second input transfer curve.

For the silent 640×360 previews, FFmpeg looped each supplied source at
24000/1001 and sent 1,440 samples to the native-stage runner. The AVC pair
used PC251490.MOV, and the Main 10 pair used PC251503.MOV. Within each
pair the source input digest matched between modes. The previews isolate
a tone stage on already-developed input. The Main 10 preview keeps the
source tags and has no OM-Log400 conversion. The previews do not establish
camera look fidelity, a working film pipeline, or actual sharpness changes.

All four encoded files independently decoded to 1,440 silent frames
with matching presentation times within each pair and duration 60.06 s.
Natural preserved every input frame before compression. Muted changed
all 1,440 per codec. The median per-frame mean absolute luma difference
after decoding was 3.34 AVC code values and 13.32 Main 10 values. These
measurements use different source clips across the two codec pairs.

Example from devkit/om-cine (use a matching verified capture for
`$CAPTURE` and a private output path for `$OUTPUT`).

```sh
ffmpeg -v error -nostdin -stream_loop -1 -i "$SOURCE" -map 0:v:0 -an \
  -frames:v 1440 -vf 'scale=640:360:flags=area:in_range=pc:out_range=pc,format=yuv420p10le' -f rawvideo - |
  node native-stages.mjs "$EMU" --tone-preview "$CAPTURE" 640 360 |
  ffmpeg -v error -nostdin -n -f rawvideo -pix_fmt yuv420p10le -s 640x360 -r 24000/1001 -i - \
    -c:v libx264 -pix_fmt yuv420p -color_range pc -colorspace bt709 -color_trc bt709 \
    -color_primaries bt709 -movflags +faststart "$OUTPUT"
```
