---
date: 2026-12-28
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Stock movie jobs select the recorder frame descriptor by codec

The native event replay writes the codec from its formatted request at
0x60703366, copying request +92 to job +712. The harness checks that byte
after every tested job build, including the standard AVC and Main 10
requests and full-height trials. The codec came from the REC-start
settings in the standard-mode fixtures. The emulator supplies the event
and there is no live CPU 2 frame queue in this check.

In stock MVR_MAIN, the block from 0x60487383 to 0x604873ae passes the job
and a 9-byte key at a3 and a2, respectively. 0x60488dd0 takes those in
a0 and a1, frame [d2,d3,a2,a3],36, returns low d0 status, and packs job
+712 as key byte 0. It reads job +830, +902, +752 and other fields for
the remaining bytes. With job +704 equal to zero, 0x6045d8e5 takes the
key in a0, frame [d2,a2,a3],48, and calls 0x6045daaa with a0 key and
frame [d2,d3,a2,a3],48. Both return the stock descriptor pointer in
a0. The lookup at 0x606553c4 uses the codec as a bank. The caller
stores the pointer at job +4064 (recorder record +3264). A parallel
entry uses 0x6045d947 when job +704 is nonzero. Static tracing found
the pointer copied again to the movie task's per-frame structure at
0x60481258 and 0x60482b55.

The test uses the same job/auxiliary/output layout as the native caller
at 0x6046c3e8. It supplies nominal 30 fps at job +752, member 1 at +830,
size selector at +902, and tests both values at +751. That last byte
becomes key +8 and is also passed in the auxiliary block at +11.
The selected ROM descriptor is then used by 0x6046d0e3 directly, with
a0 job, a1 job +740 and d0 job +800, frame [d2,d3,a2,a3],88. Low d0
returned zero in 12 cases. Treat d0/d1/a0/a1/MDR as volatile for returns
and all registers as volatile at the block stop.

The routine used a fixed destination when auxiliary +11 was zero and
the initialized ring when it was one. For ring cases, native 0x604706bd
selected the first free slot and 0x6047079f marked it with mask 4. The
replay releases that mark via 0x604707e2, d0 slot address and d1 mask,
[d2,d3,a2],28. Its memory result is the cleared flag. This mirrors the
mask used at the static completion call 0x60489eee. The emulated calls
exercise descriptors and buffer bookkeeping.

The earlier partial replay measured [pitch fields and second-plane
offsets](2026-12-28-movie-start-queue-replay.md). They hold for the stock
descriptor lookup too. The frame routine registers the first address
and a value equal to pitch × height × 1.5 at debug index 2 via
0x6045a91a. This value describes the debug region. The actual writable
span and pixel packing remain unverified.

| Output | AVC debug bytes | HEVC debug bytes |
| --- | ---: | ---: |
| 1920×1080 | 3,110,400 | 3,265,920 |
| 3840×2160 | 12,856,320 | 12,752,640 |
| 4096×2160 | 13,685,760 | 13,374,720 |

The descriptor key also checks a secondary output size when job +908
has mask 4. Its width and height are supplied at job +872 and +874 in
this test. Native setup accepts UHD and DCI with key +5 values 4 and 5.
5184×3888 returns 40197 and writes fallback code 3. The first rejection
sets 0x62f57ab9 to one. An identical second call returns zero with the
same fallback code 3. The later status confirms the fallback path.
A supported full-height primary/secondary
format and actual sensor output remain unverified.
