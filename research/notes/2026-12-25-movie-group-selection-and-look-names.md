---
date: 2026-12-25
status: emulator
areas: [video]
branch: experiment/movie-reference
---

## Standard mode survives HEVC via a grouped setting

Setting 1361 has a type 6 descriptor. The emulator's scalar setter refuses
it. With HEVC selected, the supported set_group(1361,[0,254]) changed the
group readback from 254 to 0 and kept setting 2131 at 1. The three group
plans leave the range table alone. They still use Caduceus and the
emulator stop-only dial policy. All three 30-frame trials reached standby
with the selection retained, header +14 at 0, +44 at 1 and the REC estimate
at 75 Mbps. REC-start headers matched the earlier range-table trials.
This tests the API, not availability through an unmodified camera UI.

To identify the [MOV mode codes](2026-12-25-movie-recorder-fields-in-original-tags.md),
separate picker probes set group [1,value] after moving the creative dial
to position 2. Press S1, OK, OK and read the highlighted movie label.
These are menu observations only. The HLG option was grey in the AVC run.
The second group member is distinct from the composite getter.

| Second member | Group readback | Header +14 | Mode code | Picker |
|---:|---:|---:|---:|---|
| 252 | 252 | 4 | 20 | OM-Cinema1 |
| 251 | 251 | 5 | 21 | OM-Cinema2 |
| 253 | 255 | 3 | 19 | HLG |
| 254 | 253 | 1 | 15 | Flat |
| 255 | 254 | 2 | 16 | OM-Log400 |

The stock converter 0x6046ee51 takes d0 enable and d1 second member,
frame [d2],4. Low d0 is the header value. Assume d0,d1,a0,a1,MDR
clobbered. The separate recorder and serializer test varied +14 using
each converter output. It reproduced the table above. HEVC plus HLG
yielded codec field 18 instead of 14 in this synthetic case only.
Nothing here confirms camera recording or a change to pixel processing.
