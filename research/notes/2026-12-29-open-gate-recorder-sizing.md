---
date: 2026-12-29
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Full-height processing and recorder descriptors agree in the isolated chain

The [open-gate experiment](../../devkit/om-cine/open-gate.mjs) uses a
detached copy of the pinned E147 1.1 image. The stock controls run the
same chain at UHD and return a 3840×2160 frame for each codec. Format 1
with the stock size tables returns 40197 before reserving a recorder
frame slot. In the candidate copy, one processing table column and the
format 1 half-size row now carry dimensions. The selected geometry row
retains 5360, 5208 and 3912 as its input fields. The intermediate
half-size fields are 2592×1944 for all four candidates.

The test allocates the stock processing pool via 0x6070b65e and retains
its handle. It then supplies the codec, recorder family and dimensions
in a synthetic context. Stock 0x6046c1f8 takes a0 processing job,
a1 auxiliary settings and d0 output record, frame `[d2,d3,a2,a3],16`.
The fixture gives job +236 a nonzero scale value, and places the output
at job +800. In this layout the test supplies the processing settings
after the native descriptor lookup so the lookup can read its own key.
The routine calls the processing builder and the frame builder in one
invocation. The harness checks status at 0x6046c3ed, immediately after
0x6046d0e3. The later dispatch remains outside the test.

The emulator copy carries 3840×2880 and 5184×3888 in the UHD recorder
family. The native key path accepts the size at 0x60488fc9 and 0x60488fd2.
The frame routine writes the width and height at 0x6046d280 and
0x6046d30a. Both retain the codec's own plane offsets. A separate call
to the encoder parameter and track builders yields the same primary
width and height. The stock secondary parameter still reads 4096×2160.

Each row ran 1,440 native descriptor builds while the harness modeled
completions before the ring filled. The allocations stayed below
0xe0527400, the end of the stock DCI ring and the start of the fixed
destination observed earlier. All slots could be held at once, and
releasing one made that slot available again. The pitch and plane layout
at 5184 are extrapolations from stock sample packing and padding.

| Codec | Output | Slots | Bytes per slot | Total ring bytes |
| --- | --- | ---: | ---: | ---: |
| AVC | 3840×2880 | 9 | 17,141,760 | 154,275,840 |
| HEVC | 3840×2880 | 7 | 22,671,360 | 158,699,520 |
| AVC | 5184×3888 | 5 | 30,979,584 | 154,897,920 |
| HEVC | 5184×3888 | 3 | 41,057,280 | 123,171,840 |

The [development context replay](2026-12-30-open-gate-development-context.md)
supersedes the 5184×3888 AVC row. It uses the converter's measured pitch
and fits five 31,352,832-byte slots in 156,764,160 bytes.

Calling the stock slot picker at 0x604706bd with all slots marked held
returned an already-held address in both controls and all candidates.
The harness stopped at the allocator result for this case. The record
path still needs a way to wait, drop or otherwise handle a full ring
before asking for another frame. Processing pool 92 still reports
17,971,200 bytes per slot. A full 5184×3888 output contains 20,155,392
pixels, so a one-byte-per-pixel output would already exceed that slot.
Actual DMA packing, sensor timing, secondary-buffer use and successful
physical encoding remain unverified.
