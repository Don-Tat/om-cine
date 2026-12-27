---
date: 2026-12-27
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Picture keys and the stock RGB gamma stage

In live.mjs the pre-record converter at 0x604a6787 took a1 pointing to
eight bytes and a0 to a four-byte result, [a2,a3],8. Its return site
0x605597f3 has the four bytes at sp+48. Replaying the observed inputs in
stock 1.1 matched the booted calls by phase, result and count. In the
grouped HEVC picker test the key changed from 2 to 3 and the REC header
had mode 3. Grouped HEVC COLOR yielded key 11 and header mode 11.

The separate curve lookup at 0x605163f8 takes a0 request, a1/d0/d1
addresses to receive R/G/B object pointers, [d2,d3,a2,a3],28. d0 returned
1 in the isolated tests. At the observed return 0x605176fb the pointers
are at sp+12/16/20. During the switch to movie mode we saw 42 lookups
per run, all with request bytes +8..15 indicating key 2 and +14 equal
to 4096. Both sets of pointers matched the isolated tests. This is a
different call site from the gamma stage. No evidence of a per-frame
movie LUT from this trace.

native-stages.mjs also runs 36 isolated cases. Synthetic eight-byte
inputs hold mode 2, 3 or 11 and selector +6 from 0 to 5. Zero preserves
the mode. Values 1–5 override it with 2000–2004. These indices resemble
the recorder choices but the structures differ. No direct link proven.
Copy the converter result to request +8 and set context +48 to the key.
Hold request +14 at 4096 and +36 at 2048, toggle +56 bit 0, other
request fields zero. Stock 0x60516ad9 takes a0 context, [d2,d3,a2,a3],16,
request at +4 and output at +12. Treat d0/d1/a0/a1/MDR as volatile for
all calls. Checked all 640 bytes per channel at output +1252 against
the selected object's 256 words at +144 followed by 64 at +16.
12 distinct RGB triples. Only keys 2003 and 2004 used three distinct
channel curves. Matching standard curves here says nothing about the
other color stages. No stock LUT contents exported.
