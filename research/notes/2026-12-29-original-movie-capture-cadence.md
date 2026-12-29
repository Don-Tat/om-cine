---
date: 2026-12-29
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## E147 serializes the S&Q capture rate separately from playback

On a clean stock E147 emulator boot, the isolated stock packer at
0x604664f6 ran beside each REC start using the actual 64-byte input
from command 16. It takes a0 source and a1 packet output with
`[d2,d3,a2,a3],36`. Memory holds the result. Treat d0/d1/a0/a1, flags
and MDR as volatile. The second REC press stopped each take. The native
camera settings selected Movie or one of two S&Q sets.

| Mode | Packet +6 nominal playback | Packet +8 nominal capture override | Emulated recording rate |
|---|---:|---:|---:|
| Movie | 30 | 0 | 29.970 |
| S&Q set 4 | 30 | 60 | 59.940 |
| S&Q set 10 | 30 | 15 | 14.985 |

In the [stock serializer replay](2026-12-25-movie-recorder-fields-in-original-tags.md),
varying the halfword at packet +8 through 0, 15, 50, 60 and 120 wrote
0, 1500, 5000, 6000 and 12000 to recorder +446. The emitter wrote the
same values as a big-endian halfword at OMDS +521. The replay passed for
both codecs. The `packet_audit.py` reader now reports the field in fps.

Five originals have capture override 50 and delivery at exactly
24000/1001 fps. These are PC251496, PC251497, PC251498, PC251499 and
PC251503. The other five originals have a zero capture override. The
file tags describe the chosen rates. Sensor timing and frame uniqueness
were outside this check.

This divides the [shared OM-Log400 and Noise Filter comparison](../../devkit/om-cine/DETAIL.md)
into two groups. Ordinary cadence pairs AVC 1494/1495 with HEVC 1502.
Nominal 50 fps capture pairs AVC 1496/1497 with HEVC 1503. Both groups
have narrower 8-bit rail transitions. The normalized texture metric is
lower in the ordinary AVC takes and overlaps in the 50 fps group.
Framing, focus, illumination and color signaling vary across these takes.
