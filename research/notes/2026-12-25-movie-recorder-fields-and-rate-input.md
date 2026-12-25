---
date: 2026-12-25
status: emulator
areas: [video]
branch: experiment/movie-reference
---

## Recorder fields and rate calculation under both codec selections

After the [header replay](2026-12-25-movie-mode-and-codec-header.md),
native-stages.mjs runs two independent stock functions. These are direct
calls with synthetic inputs. Neither proves which task consumes the output.

- 0x6047009f takes a0 zeroed 472-byte destination, a1 copied 168-byte
  input, d0 blank 324-byte auxiliary area, frame [d2,d3,a2,a3],148.
  Return unused. In the output, +196 was 2 or 3 for the standard pair
  and 9 for COLOR, +444 was 1 for AVC or 14 for HEVC, and +352 was
  signed Noise Filter. Changing just +10 between 2 and 3 changed only
  +196. Flipping +44 changed only +444. Changing +160 between -2 and
  1 changed only +352 and +353. The helper at 0x6046fc06 takes a0
  input and a1 scratch, frame [d2,d3,a2,a3],44. Return unused.
- 0x6046efba takes a0 scratch and a1 copied packet, frame [d2,d3,a2,a3],128.
  Stop at 0x6053c36d, a0 rate request. CPU read watchpoints up to this
  stop covered +44 and skipped +10 and +160. Request +11 tracked +44.
  In isolated HLE the lookup returned 65535. In four booted controls the
  return at 0x6053c378 was 2. The first 14 request bytes matched across
  environments for the same codec. Bytes 14 and 15 differed (1,1 versus
  140,96), so the requests are not established to be identical.
- Independently call 0x6053c1bd with a0 pointing to a fresh 32-byte
  area initialized with the isolated request, frame [d2,d3,a2,a3],24.
  At 0x6053c32d d3 matched the booted estimates of 100 and 75 Mbps.
  Treat d0,d1,a0,a1,MDR as clobbered on return and all registers as
  clobbered at early stops.

A synthetic command 22 after command 21 produced an error response
(40198) with the recorder context uninitialized. Neither direct call
above was reached through that command. Pixel effects remain unknown.
