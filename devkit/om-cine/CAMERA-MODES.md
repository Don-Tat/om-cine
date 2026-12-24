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

Next establish which geometry consumers feed the recording path versus stills and display, trace active sensor lines and frame timing, and check ISP stride, buffer allocation, stabilization margins and encoder input limits. Require a fixed-lens field-of-view comparison to confirm added vertical coverage. No open-gate mode or safe hardware parameters have been established.
