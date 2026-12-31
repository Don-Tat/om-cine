---
date: 2026-12-31
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## The video submission packet uses its own plane layout

The recorder builds a video frame packet separately from the
[image-post task](2026-12-31-open-gate-recorder-output-pool.md).
Static analysis of the queue 0x200d pacing worker at 0x6047e655
shows its command 5 path calling the video submit fragment at
0x6047e8fb. The isolated replay in `devkit/om-cine/open-gate.mjs`
supplies a frame report using the first allocated recorder slot and the
codec descriptor selected by the stock development worker.

| Firmware 1.1 fragment | Inputs and observed behavior |
| --- | --- |
| 0x6046f323 | a0 frame report, a1 movie controls, d0 output, frame `[d2,d3,a2,a3],48`. Copies report +12 to output +0 and report +296 to output +24. It reads a codec descriptor at report +320 through 0x6045da2a and stores the codec at output +22. It calls 0x60470862 with d0 slot address and d1 mask 2. The replay preserves the existing mask 4, sees mask 6, then clears mask 2 with 0x604707e2. Returns zero in d0 for the seeded report. |
| 0x6046f60c | a0 frame block, d0 and d1 zero in the replay, frame `[d2,d3,a2,a3],84`. Prepares a command 24 envelope addressed to 0x2004 and calls the request builder and sender. Stops inside the sender before returning. |
| 0x60475dec | a0 envelope, a1 submission inputs, frame `[d2,d3,a2,a3],44`. Allocates 32 bytes through 0x60024068 and stores the request address and type 0x1005 in the envelope. Luma, chroma and byte pitch are at request offsets +20, +24 and +28. Returns zero in d0 for the tested selector. |
| 0x6047582f | a0 envelope, frame `[d2,d3,a2,a3],52`. Allocates a separate 16-byte copy through 0x60024068 and passes it to 0x605392aa. The tested branch in 0x6053923b hands a0 envelope, d0 mailbox ID 0xa01b and d1 length 16 to 0x60033c7b. With a modeled successful copy, it reaches 0x60035ee7 with d0 signal ID 0xa016 and d1 value 1. |

Treat d0, d1, a0, a1, flags and MDR as volatile. Assume all
registers volatile at the early stop. The lab models the two heap
allocations and the mailbox copy. It stops before signaling the receiver.

Selector 8 uses fixed stock UHD pitch and chroma offsets in this packet.
The native recorder descriptor builder has separate operands. With
only the descriptor path resized, all four 4:3 controls still send
the UHD offset, putting the chroma pointer inside the luma plane.
In a private firmware copy, the replay replaces only the active
selector-8 byte pitch and offset at 0x60475e48 and 0x60475e4b
for AVC or 0x60475e57 and 0x60475e5a for HEVC. The separate
DCI and FHD branches keep their stock operands.

| Codec | Output | Byte pitch | Chroma offset in bytes |
| --- | --- | ---: | ---: |
| AVC | 3840×2160 stock | 3,968 | 8,570,880 |
| AVC | 3840×2880 trial | 3,968 | 11,427,840 |
| AVC | 5184×3888 trial | 5,376 | 20,901,888 |
| HEVC | 3840×2160 stock | 5,248 | 11,335,680 |
| HEVC | 3840×2880 trial | 5,248 | 15,114,240 |
| HEVC | 5184×3888 trial | 7,040 | 27,371,520 |

The full `open-gate.mjs` replay checks both stock packets, the four
corrected trials and the four stock-layout controls, alongside the
prior sizing, register and completion checks. Encoder-side acceptance,
encoded video and full-height sensor capture remain unverified.
