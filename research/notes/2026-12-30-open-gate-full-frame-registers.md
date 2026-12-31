---
date: 2026-12-30
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## The movie pipeline programs both 4:3 frame sizes

The [open-gate replay](../../devkit/om-cine/open-gate.mjs) follows
the stock worker after the [modeled auxiliary completion](2026-12-30-open-gate-auxiliary-imaging-completion.md).
The stock emulator's image device implements particular still-image
programs. At the first movie register write, 0x604a2b97, the replay
uses a passive register file for the second device at 0x9c200000.
The firmware executes the register writes and the replay checks the
program as the start write happens.

| Frame | AVC pitch in bytes | HEVC pitch in bytes |
| --- | ---: | ---: |
| 3840×2160 | 3,968 | 5,248 |
| 3840×2880 | 3,968 | 5,248 |
| 5184×3888 | 5,376 | 7,040 |

The driver writes the requested height and width as a pair of halfwords
at 0x9c20c1a0. In each case, 0x9c20c150 holds the processing buffer
address divided by 16, and 0x9c20c160 and 0x9c20c174 hold the two
recorder plane addresses in the same units. 0x9c2090ac holds the byte
pitch divided by 16. The pitch times the height matches the allocated
offset between the planes in the AVC and HEVC trials. The driver writes
the addresses and frame size in the loop at 0x604a440e, with d2 data
and a1 register address. The pitch write at 0x604a43f6 uses d2 data
and a3 register address.

All six cases write bit 23 to 0x9c2001b4 at 0x604a326e and to the
start register 0x9c2000e8 at 0x604a32da. Both use d0. The harness
leaves the movie device unsignaled. The second wait uses event 290 and
mask 0x80000000 again, returns -25 at 0x604b0192 and becomes 40648
at 0x604b01e8. The request wrapper still reports zero at 0x604cac36.
The worker releases the auxiliary workspace and the pool returns
the same address on the next allocation. All register inspection
sites are observations, so treat registers as volatile there.

This verifies what the firmware programs for a full output frame.
The passive device produces no image samples. The movie completion
interrupt, pixel processing, actual sensor input and camera recording
remain open.
