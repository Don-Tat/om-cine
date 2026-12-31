---
date: 2026-12-31
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## The video receiver queues 4:3 input independently of encoder dimensions

The [video sender](2026-12-31-open-gate-video-submission-layout.md)
copies an envelope to mailbox 0xa01b and signals 0xa016. The task at
0x6053ad55 waits on that signal and reads that mailbox. The
open-gate.mjs replay feeds the captured envelope to the task after
modeling the wait and mailbox read. It exercises stock UHD and
3840×2880 on both codecs. The 5184×3888 case retains the earlier sender test.

| Firmware 1.1 fragment | Inputs and observed behavior |
| --- | --- |
| 0x6053ad55 | Task entry with its own prologue. Waits via 0x6053fe29 for signal 0xa016, then calls 0x6053fdf5 with d0 mailbox ID, d1 size 16, a0 destination and a1 timeout zero. The packet lands at 0xa32ed59c. The task copies it to the pending envelope array at 0xa32ed5f0 for the seeded first session. It brackets the copy with 0x6053fe5a and 0x6053fe77. |
| 0x60539917 | a0 envelope, frame [d2,d3,a2,a3],28. Looks up the active handle and reads luma address, chroma address and byte pitch through the request's nested pointer. In the single-frame mode tested it passes the three words and count 1 to the next call. Normal return is a status in d0. |
| 0x60534ffe | a0 handle, a1 input triplet array, d0 count, d1 timing field, frame [d2,d3,a2,a3],44. Checks handle readiness via 0x6053cd47. Allocates a 28-byte input per frame and a 48-byte command through 0x600240ea. Writes the two plane pointers and copies the same pitch to both plane entries. |
| 0x6053573c | a0 handle, a1 command, d0 command ID 4, d1 timing field, frame [d2,d3,a2,a3],44. Calls 0x60537bce to store the command in the pending-input queue, then 0x60535ccc to build the outgoing driver envelope. The replay stops at 0x6053fc5b with a0 envelope, d0 queue 0x901c, d1 signal 0x9022 and a1 signal value 1. |

The lab seeds an opened handle and models heap, scheduler waits, locks
and a clock sample. It skips diagnostic logging. Treat d0, d1, a0, a1,
flags and MDR as volatile, and all registers as volatile at the stop.

The setup follows a separate path. 0x6053a083 takes a0 setup request
and uses frame [d2,d3,a2,a3],20. It allocates a 148-byte settings block
at the pointer stored in 0xa32ee780. The test seeds the selector-8 size
code 6 and nominal 23.976 fps. 0x6053ea69 builds setup attributes at
its d0 output, calling 0x6053e5a7 for encoder geometry. The replay
reads the resulting width and height at attribute +120/+124. It also
checks the setup memory span (127,926,272 bytes) and the stream buffer
size (67,108,864 bytes), both unchanged across the tested cases.

| Input | AVC / HEVC byte pitch | AVC / HEVC chroma offset | Configured encode size |
| --- | --- | --- | --- |
| 3840×2160 stock | 3,968 / 5,248 | 8,570,880 / 11,335,680 | 3840×2160 |
| 3840×2880 corrected | 3,968 / 5,248 | 11,427,840 / 15,114,240 | 3840×2880 |
| 3840×2880 with stock encoder setup | 3,968 / 5,248 | 11,427,840 / 15,114,240 | 3840×2160 |
| 3840×2880 with stock packet layout | 3,968 / 5,248 | 8,570,880 / 11,335,680 | 3840×2880 |

All four layouts reach the same driver queue. The receiver uses the
supplied addresses and pitch without checking height or chroma placement
in this path. The stock encoder size still comes from the selector-8
setup operands at 0x6053e7bd and 0x6053e7c3. The replay verifies
submission and setup fields. Driver-side limits, required output
capacity, encoded pixels and camera capture remain open.

### Sensor path lead from static analysis

Stock E147's cam_seq_movie.c dispatcher at 0x601c6309 reads a
halfword command and uses the table at 0x602c9118. Kind 1 calls
0x601c64cf, which copies the primary 92-byte configuration into the
buffer held at 0x62a4d708 and posts a separate record to INFN. This
is an upstream lead for finding the mode programming. The sensor
mode ID and active height still need verification.
