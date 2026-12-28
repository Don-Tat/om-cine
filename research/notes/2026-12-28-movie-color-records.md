---
date: 2026-12-28
status: emulator
areas: [video, stock-reuse, tone-colour]
branch: experiment/movie-reference
---

## Native color records follow the selected film on both codecs

E147 1.1 0x60518573 takes a0 development context
([d2,d3,a2,a3],28), with request and output pointers at +4 and +12.
The fixture supplies the mode key at context +48 and request +10,
mask 0x4134063e at context +60, and signed saturation steps at
request +1739 in UI order. Twelve records at output +836 follow the
two rings in order 0,2,4,6,8,10,1,3,5,7,9,11. No register result
used. Treat d0/d1/a0/a1/MDR as volatile.

With the standard-range keys from the [luminance replay](2026-12-28-movie-native-luminance.md),
stock Natural and Muted wrote different color records as well as
different luminance tables. The color hash was stable over each
1,440-request standard-mode replay. For key 11, 0x60518573 calls
0x60518381 at 0x60518615 with a0 stock seed table 0x606ba608,
a1 request +1739, d0 halfword from 0x606bb1d8 and d1 output,
[d2,d3,a2,a3],96. The output saturation amount is at +20 within each
24-byte record. All 132 single-sector steps from -5 through +5 matched
the native factor from 0x606d413c and gain at seed +14. No other
record byte changed in those cases.

The optional `colorRecords` live plan invokes the stage in the booted
Caduceus emulator with the observed COLOR key and current profile's
saturation. The Caduceus hook fills hue +18 and lightness +22 from
the active slot. Portra 400 and Ektar 100 each passed a short REC
with AVC and HEVC. At selection and start, the observed records
matched across codecs for each film and differed between films.
The isolated call supplied the context and saturation. No automatic
0x60518573 call was observed inside these recordings.

The recorder replay also corrected the mode tag for COLOR slots.
0x6046fc06 reads header +12 for key 11. The paths starting at
0x6046fd08 produce tags 9, 10, 11, 17 for slots 1 through 4.
Portra 400 in slot 1 and Ektar 100 in slot 2 supplied the first two
values. Replaying all four synthetic slot values left the codec tag
unchanged.

For the minute tests, set `colorRecords` true in group-minute.json
for HEVC. For AVC use model-avc.json with `colorRecords`, `loop` and
`requireFull` true and `frames` 900. Each test looped one supplied clip
at 640×360 and 15 fps with the existing host film model and encoder.
The AVC run used PC251490.MOV and decoded all 900 frames with 43
verified in-recording checkpoints. The Main 10 run used PC251503.MOV
and verified all 900 frames with 42 checkpoints. Both passed
verify_live.py --minute, held the same color records from selection
through standby, and logged 60.56 s of emulated REC.

The native stage probes produce color parameters. The exported clips
use the existing host renderer and omit automatic firmware delivery of
those records to the encoder. Physical camera behavior stays unverified.
