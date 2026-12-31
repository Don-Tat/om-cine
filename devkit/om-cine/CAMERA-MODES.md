# E147 v1.1 camera configuration and open gate

## What the emulator actually executed

The paired control runs used the same Caduceus image and card, no film grade and the same host HEVC encoder. Only the firmware codec selection changed. Each run set 2131 through the settings API and sampled 2131, 1361 and 1288 after 1.2 seconds of emulated time. The record phase spans REC press through the final preview hold before stop.

| Camera setting 2131 | Range 1361 | Rate choice 1288 | Rate sum input at 0x6053c32d | Hits during record |
| --- | ---: | ---: | ---: | ---: |
| 0, AVC | 0 | 9 | 100,000,000 | 98 |
| 1, HEVC | 254 | 9 | 75,000,000 | 98 |

Each row had 49 observations at each return address 0x60476185 and 0x6053c4d0. No hits at the encoder pair, geometry accessor or sensor selector in the instrumented interval. The first run with the native film picker also observed 100,000,000 at the rate sum. These results establish that the setting changes the firmware estimate. The exported video is encoded on the host. Its codec and bit depth cannot verify the camera encoder.

## Encoder configuration

[PR 51 research](https://github.com/buburun/caduceus-om3/blob/5bdbd26a4db7ada27060c7c468f00d832fdf4de9/research/NOTES.md#L5705-L5748) reports camera measurements from historical test builds, including Main 10 with Natural and a separate reduced-rate trial. Those are third-party observations. Color interpretation remains unresolved without a matched reference.

Read-only comparison of the pinned factory, Caduceus baseline and historical PR 51 images found identical rate arrays and geometry pairs. The [historical code](https://github.com/buburun/caduceus-om3/blob/5bdbd26a4db7ada27060c7c468f00d832fdf4de9/firmware/src/editor.s#L19087-L19160) instead changes consumers. Rate array rows are 40 bytes, followed by separate slow/quick data. Zero entries are preserved without assigning a meaning.

| Target | Interpretation |
| --- | --- |
| 0x605d24c8 and 0x605d2450 | Codec rule and picture-mode mapping. Baseline forces the H.265 range except for 255. Historical identity mapping retains standard choices. |
| 0x606df544 and 0x606df60c | AVC and HEVC base tables. First rows contain 200/100 and 150/75 million bps respectively. |
| 0x6053c32d | Record-rate calculation. The trace samples d3 before division. |
| 0x6053e6d8 | Encoder rate pair. The trace would read the first word at a3. No observed calls. |
| 0x611d01c7 | Separate GUI text path. Label changes alone cannot demonstrate a changed stream. |

Next compare source MOV video packet sizes over presentation time, SPS/VUI versus container metadata, dropped frames and matched chart exposures. Until the back end runs, an emulator-only bitrate change cannot establish sustainable camera throughput.

The isolated recorder replay maps selector 8 to a 3840×2160 encoder
request for both codecs. This matches the supplied AVC and Main 10
files. The encoder size code is distinct from the processing format ID.
The firmware handoff between the larger processing result and the
encoder remains open.

[Encoder size replay](../../research/notes/2026-12-28-movie-encoder-size.md)

## Open gate remains unproven

A static accessor at 0x604ad64b takes a byte index, substitutes zero for values at least 48 and returns a record at 0x60663674 plus 24 times the index. The last three pairs of interest are little-endian u16 fields at offsets 8, 12 and 16. Their exact pipeline roles are unknown. The block mixes conventional dimensions and high-resolution outputs, so it is insufficient evidence of native sensor timing.

| Index | Pair at +8 | Pair at +12 | Pair at +16 |
| --- | --- | --- | --- |
| 0, 10, 13 | 5360×3912 | 5208×3912 | 5184×3888 |
| 27 | 3968×2214 | 3848×2214 | 3840×2160 |
| 28 | 5248×2984 | 5192×2984 | 5184×2916 |
| 31 | 3904×2160 | 3840×2160 | 3840×2160 |
| 33 | 5248×2798 | 5192×2798 | 5184×2734 |
| 35 | 4160×2160 | 4096×2160 | 4096×2160 |

The 5184×3888 pair has 33.3% more pixels than 5184×2916. That is a geometric comparison only. None of the 48 final pairs is 3840×2880. The 4:3 pair 2880×2160 could be a crop of a widescreen recording and would not prove added vertical coverage.

The separate code at 0x603126d2 branches on d2. Values 0 and 1 lead to HSSC labels and 30 or 60 at stack offset 308. Value 9 selects an MSPD label. The neighboring shutter-speed strings suggest a diagnostic path. No trace tied it to production REC. The [emulated sensor path](https://github.com/flatpanda/om-emu/blob/80b77ccf67789dde791e4bc71c7c85ed1e370375/emu/src/lab/take.mjs#L45-L49) stands in for sensor operations.

The isolated movie request builder accepted full-height ID 1 on AVC and
HEVC. The downstream output-size builder returned 40197 for that ID.
All three tested size table pairs have zero output dimensions for ID 1.
The four-slot movie pool retained its 17,971,200-byte slot size. The
stock size builder therefore needs more than an ID change to produce
a full-height processing record. Sensor timing, pixel packing, recorder
limits and vertical field of view still need camera validation.

[Output buffer replay results](../../research/notes/2026-12-28-movie-output-buffer.md)

### Full-height sizing through the isolated recorder chain

`node open-gate.mjs "$EMU"` compares stock UHD, stock format 1, and two
4:3 candidates on both codecs. The candidate copies carry 3840×2880 and
5184×3888 from the native processing builder to its recorder frame
builder. Each case passes 1,440 complete descriptor builds with
modeled buffer completions. One record per case reaches the native
frame worker through a modeled queue transfer and passes stock software
development preparation. The separate encoder parameter and track
builders agree on the primary dimensions. The 5184×3888 AVC trial uses
the 5,376-sample pitch measured in the stock descriptor converter so
its allocation and plane layout agree with the worker's parameters.

The longer recorder slots fit in the stock DCI address span. Full-size
HEVC has three candidate slots. The stock allocator returns an occupied
address when the test holds every slot. An emulator guard rejects that
frame, and the stock error path frees its processing handles while
preserving the occupied recorder slots. The upstream processing pool can
use larger slots in a separate emulator test. It normally shares part of
its address span with pool 7. Keeping clear of pool 7 leaves two trial
slots at one byte per input sample or one at two bytes. The alternate
development path requests a separate 177,152-byte workspace. Its two
commands for either 4:3 size span 191,360 bytes in the emulator.
With that larger request the native pool reserves 283,392 bytes per
workspace and keeps them clear of the recorder ring. For the resized
cases, the emulator captures the auxiliary image processor's register
image and start command. The register image matches across both 4:3
sizes and codecs. A modeled completion bit runs the stock interrupt
handler, and the worker programs a second imaging device. Its registers
hold the requested full frame dimensions, the allocated processing and
recorder addresses, and the expected byte pitch for each codec. A
modeled completion then carries the same frame descriptor to the stock
recorder consumer. With the stock output pool initialized, the full-size
HEVC trial reserves both buffers and reaches the image-post task.
Its cleanup releases both buffers after a separate working-buffer
failure. A separate video submission replay shows that the native
frame packet still uses UHD offsets when the preceding stages have
larger 4:3 buffers. Adjusting the packet's pitch and chroma offset in
the emulator brings it into agreement with the buffers for both sizes
and codecs. At 3840×2880, the receiver copies the supplied plane
addresses and pitch into a native encoder input command for both
codecs. It queues that command even when the separate encoder setup
still specifies 3840×2160. The 5184×3888 test stops at the sender.
Encoded pixel output and full-height capture remain unverified.

[Sizing, bounds and allocator results](../../research/notes/2026-12-29-open-gate-recorder-sizing.md)
[Frame-worker handoff](../../research/notes/2026-12-30-open-gate-frame-worker-handoff.md)
[Development context and AVC pitch](../../research/notes/2026-12-30-open-gate-development-context.md)
[Alternate development workspace](../../research/notes/2026-12-30-open-gate-route-two-workspace.md)
[Native workspace pool and resize](../../research/notes/2026-12-30-open-gate-workspace-pool.md)
[Imaging register transfer](../../research/notes/2026-12-30-open-gate-imaging-register-transfer.md)
[Auxiliary imaging completion](../../research/notes/2026-12-30-open-gate-auxiliary-imaging-completion.md)
[Full-frame movie registers](../../research/notes/2026-12-30-open-gate-full-frame-registers.md)
[Movie completion handoff](../../research/notes/2026-12-30-open-gate-movie-completion-handoff.md)
[Recorder output pool](../../research/notes/2026-12-31-open-gate-recorder-output-pool.md)
[Video submission layout](../../research/notes/2026-12-31-open-gate-video-submission-layout.md)
[Video mailbox receiver](../../research/notes/2026-12-31-open-gate-video-mailbox-receiver.md)
[Full-ring cleanup](../../research/notes/2026-12-29-open-gate-full-ring-cleanup.md)
[Processing pool layouts](../../research/notes/2026-12-29-open-gate-processing-pool-bounds.md)

The supplied IMG_1638.ORF reports a 5220×3912 raw array with a 5184×3888
crop at (12,12) in LibRaw. The supplied OM-3 JPEG is also 5184×3888.
This corroborates the still output size of rows 0, 10 and 13 only. The raw
width differs from both earlier widths in those rows. Do not interpret
those fields as measured active sensor dimensions. The supplied UHD files
cannot distinguish row 27 from 31 by output size alone.

## Sensor mode request

`node sensor-mode.mjs "$EMU"` follows the stock kind-1 sequence
handoff. The requested mode and nominal rate are in a 64-byte companion
record. The primary 92-byte configuration can change which device
profile is selected. Mode 17 at rate 30 selects profile 106 when the
primary flag at +44 is 1. Its row contains 3912 in a timing term. The
two stock device builders copy 120 and 208 bytes per profile. Profiles
104 and 106 differ at six and five template words respectively. The
120-byte builder also writes the differing primary flag to +44. Local
`--dump-configs` output includes both templates and completed copies for
103, 104, 106, 108 and 111. The booted AVC and HEVC recorder controls
reached UHD selector 8. Their sensor configuration probes saw zero hits.
The active readout height and the profile selected by normal UHD REC
remain unverified.

[Sensor mode trace](../../research/notes/2026-12-31-trace-movie-sensor-mode-profiles.md)
[Device configuration comparison](../../research/notes/2026-12-31-dump-movie-sensor-device-configurations.md)

## Geometry consumers and candidate spans

On stock E147, native-stages.mjs directly called 0x604ad64b in a separate
emulator instance. All 48 returned pointers and 24-byte rows matched the
file. Inputs 48, 49 and 255 returned row zero. This is an isolated accessor
test. The movie session did not call this accessor during the observed REC
intervals.

The direct-call scan in modes.py found 14 candidate sites on stock 1.1.
Disassembly shows that 0x604a64fb, 0x60501db4 and 0x6050203c pair the words
at +0/+4 with bytes +22/+23. At 0x604ca612, 0x604cc577, 0x604ccc6d and
0x60515c50, the returned +8 width is tripled and compared with another
structure's halfword. That relationship alone does not identify a buffer
format. Addresses refer to CALL instructions.

Treating the two words as Q16 scale factors and the two bytes as axis
multipliers gives the following candidate spans. The calculation is
final dimension × word × multiplier / 65536 per axis.

| Rows | Final dimensions | Candidate span |
|---|---|---|
| 0, 10, 13 | 5184×3888 | 5184×3888 |
| 1 | 1728×1296 | 5184×3888 |
| 19, 20 | 2592×1458 | 5184×2916 |
| 27, 31 | 3840×2160 | 5183.44×2915.68 |
| 28 | 5184×2916 | 5184×2916 |
| 35 | 4096×2160 | 5184×2733.75 |

The two UHD rows converge on the same 16:9 area under this hypothesis.
Some low-resolution rows also map to a full 4:3 area, so a large inferred
span alone cannot prove full-detail readout. The units, selected record,
active line count, sensor timing and video routing still need independent
confirmation. No geometry values were changed.

## Stock scale calculation

[Direct calls and CPU read traces](../../research/notes/2026-12-27-movie-geometry-scale.md)
confirm the two word × byte products. A fallback path reads row 10
even with a UHD index in the descriptor. Width can also trigger extra
multipliers. The Q16 interpretation and actual sensor coverage remain
hypotheses. Neither AVC nor grouped HEVC reached this calculation in
the 30-frame booted controls.

## Format request comparison

[Stock format builders](../../research/notes/2026-12-27-movie-format-flag.md)
agree with the geometry accessor on three consecutive dimensions for
17 of 19 IDs. Format 13 matches UHD row 27 and format 14 matches the
5184×2916 row 28. Format 1 has a third field of 5220, so matching only
5360×3912 would overstate the evidence for a 4:3 path. The range flag
did not change any dimension in these isolated tests.
