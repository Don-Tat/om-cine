---
date: 2026-12-30
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## The recorder receives the completed 4:3 frame descriptor

The [open-gate replay](../../devkit/om-cine/open-gate.mjs) now models
completion after the [full-frame start write](2026-12-30-open-gate-full-frame-registers.md).
After the firmware arms bit 23 in 0x9c2001b4, the emulator sets
the corresponding status in 0x9c200128 and reports subunit success
in bit 0 of 0x9c20c07c. It does this only after the native start and
when the worker attempts the second wait.

The stock handler for interrupt 291 is registered at 0x604ae0f6.
The handler starts at 0x604ad7c5. The replay calls its body at
0x604ad7ca with a separate interrupt stack, no register arguments,
and frame `[d2,d3,a2,a3],24`. It acknowledges the status bit and
clears the enable. Its completion callback posts event 290 with
mask 0x80000000 via 0x6004cd97. The harness confirms the native post
before modeling a successful return from the wait. The second
image wait returns zero at 0x604b01e8. A 5184×3888 HEVC control
with the movie completion signal omitted returns 40648 at this
site and sends no completed-frame message.

The stock sender at 0x60481bec takes a0 job and d0 route, frame
`[d2,d3,a2,a3],96`. It requests a 4,124-byte copy through
0x60023fe6 and serializes the 4,096-byte job. A distinct emulator
allocation keeps this copy clear of the isolated development heap.
At 0x60481c78 the sender calls 0x60473650. The replay observes the
16-byte payload at the kernel send, addressed to queue 0x2018 with
command 1. The message contains the source queue 0x2017 and a
pointer to the copied job.

The replay delivers that payload to the stock queue wrapper body
at 0x604810a8, which takes a0 receive record with frame `[a2],12`.
Its route comes from entry 9 at 0x6065a784. The wrapper calls
the command handler from 0x6065a948, entry 0x604816b9. The handler
takes a0 receive-layer payload, d0 command metadata and a1 result
record, with frame `[d2,d3,a2,a3],48`. It reads the expected
recorder plane addresses, pitch and full dimensions for UHD and
both 4:3 cases with both codecs. The isolated normal fixture has
recording flags clear and yields eligibility result 44 at
0x604817d5. The consumer releases the frame slot and its workspace,
sends a 12-byte command 49 reply on queue 0x2002 and frees the
completion allocation via 0x60024018. The test reacquires the
same workspace address with the native allocator.

For a separate 5184×3888 HEVC case, the replay sets bit 1 at
copied job +370 to exercise the recording branch. Eligibility
returns zero. At 0x6045d2ec the firmware requests 739,264 bytes from
pool 41 via a0 request and d0 selector, frame `[d2,d3,a2,a3],20`.
The output-buffer check returns 40199 at 0x604814d3 in the isolated
fixture. The consumer cleans up rather than sending an encoder job.
Treat d0, d1, a0, a1, flags and MDR as volatile across calls.
This experiment checks the descriptor and control flow. The model
supplies no processed pixels, and encoder acceptance, sensor
delivery and camera recording remain unverified.
