---
date: 2026-12-27
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Stock caller passes the range decision into the format request

The [separate builder tests](2026-12-27-movie-format-flag.md) handed
the predicate result to the builder. Now a single call to 0x60702964
runs both. E147 1.1 frame [d2,d3,a2,a3],76. a0 points to synthetic
pointers at +48 and +52 to primary and alternate requests. a1 points
to controls with halfword +0 set to 1, format at +774 and the other
tested halfword at +1394. Only the active request has a pointer to the
unchanged output of the second formatter (primary +812 or alternate
+360). Read results from memory. Treat d0/d1/a0/a1/MDR as volatile.

In the isolated lab, select 1 or 2 at 0x62a6a0f5 and restore the byte
after each call. Both values occur in stock stores (analysis). The
group-color HEVC and standard-avc booted controls read 1 at all five
checkpoints and passed strict stop with 30 frames. Neither hit the
caller during the booted observation. The route byte alone cannot
prove a call or identify a recording mode.

4,180 isolated calls covered 22 records from the two settings sweeps,
19 format IDs, halfwords 23, 24, 30, 60 and 61, and both routes.
Primary bytes +894, +895 and +897 agreed with selector, codec and
enabled range index on both routes. The selected destination's +16
dimension triple always matched the standalone builder. Its +58
halfword tracked the predicate on route 1 and stayed zero on route 2.
Only IDs 11 and 12 produced a nonzero flag, never the candidate UHD
or 5184×2916 IDs 13 and 14. This does not establish a sensor mode or
any effect on recording softness. The consumer after this request
remains unknown.
