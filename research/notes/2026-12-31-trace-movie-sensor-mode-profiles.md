---
date: 2026-12-31
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Movie sequence keeps its sensor mode in a companion record

The [receiver trace](2026-12-31-open-gate-video-mailbox-receiver.md)
identified the sensor sequence's kind-1 dispatcher at 0x601c6309.
Sender 0x60182184 takes a0 camera request, d0 kind and a1 completion
callback with frame [d2,d3,a2,a3],28. It sends a 136-byte envelope to
the dispatcher. Kind 1 reaches 0x601c64cf with a0 envelope and frame
[d2,d3,a2,a3],60. That routine makes two 92-byte configuration copies
and one 64-byte copy. Their pointers are stored at 0x62a4d708,
0x62a4d70c and 0x62a4d710 respectively.

The routine also posts a shared envelope to INFN and SQMV via
0x6017e0dc. It attaches a 60-byte record containing the three original
configuration pointers at +0, +4 and +8. In the replay the driver lookup
updates the companion reached through the attached record. The separate
64-byte saved copy keeps its original contents.

| Field | Observed role |
| --- | --- |
| Companion +0, word | Requested mode ID. EXP's 0x6057ebbb takes it from input +0. 0x6057eee1 copies it into the companion record. |
| Companion +20, halfword | Nominal rate. EXP takes input +12, or the lower of +12 and +14 for modes gated by 0x6058173d. |
| Primary +44, halfword | Secondary lookup key for modes 17, 18 and 30. Values 0 and 1 can select different profiles at the same mode and rate. |
| Primary +32, word | A nonzero pointer selects the alternate rate-independent lookup for mode 17. |
| Companion +60, word | Resulting profile ID, written by 0x601ba26e. Base lookup is 0x601b9fb2 via table 0x602c7cb4. The alternate lookup is 0x601ba208. |

The producer frames are [d2,a2,a3],16 for 0x6057ebbb (a0 input,
a1 intermediate, d0 auxiliary) and [d2,d3,a2,a3],40 for 0x6057eee1
(a0 input, a1 intermediate, d0 companion output). 0x601ba26e takes
a0 front-end request with frame [d2,d3,a2,a3],20. Its +12 pointer
supplies the three configuration pointers. 0x601ad917 takes d0
profile with frame [d2],16 and returns the physical index in d0.
0x601addbb takes the same profile with frame [],4 and returns the
timing row in a0. Treat d0, d1, a0, a1, flags and MDR as volatile.
The lab models allocation, queue posts, locking and diagnostics.

| Mode | Rate | Primary +44 | Alternate lookup | Profile | Table row | Timing halfword |
| ---: | ---: | ---: | --- | ---: | ---: | ---: |
| 15 | 15 | 0 | No | 99 | 0, fallback | 4821 |
| 17 | 60 | 0 | No | 103 | 96 | 3715 |
| 17 | 60 | 0 | Yes | 104 | 97 | 3715 |
| 17 | 30 | 0 | No | 104 | 97 | 3715 |
| 17 | 30 | 1 | No | 106 | 99 | 3912 |
| 18 | 60 | 0 | No | 108 | 101 | 7771 |
| 18 | 30 | 1 | No | 111 | 104 | 7996 |

Run `node sensor-mode.mjs "$EMU"` from devkit/om-cine. The replay
checks the two queue posts, the three copies, the profile lookup,
and the physical index. The tested index switch rejects profile 99,
reports diagnostic 866 and falls back to row zero. Profile 106 reaches
physical row 99.

### Timing and active height

The halfword at timing row +34 is the upper part of a packed word read
at 0x601ab901. The firmware masks it to 15 bits and adds it in
timing arithmetic. The value 3912 therefore identifies a timing term.
The active height, the configuration selected in normal UHD REC and
the camera's readout coverage remain unverified.

Static device builders 0x601b6edc and 0x601b6f2d consume companion
+60 to select two separate configurations. In the mode-34 path,
0x601ba3af reads companion +8, rounds odd values up and clamps the result
to 454–1146 before 0x601ac0bb writes device configuration +10. The
physical meaning of this mode-specific field remains open.
