---
date: 2026-12-29
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Movie stop can keep the film already applied at the same dial position

The [standard-family guard](2026-12-29-standard-movie-dial-equality.md)
left the Portra H.265 restart reproducible. The existing Caduceus
`sx_set` path remembers the physical position in `dm_pos` and only
restores a position's remembered film when the position changes. The
experimental guard uses that same state with `dm_fam` and `dm_mode` to
identify redundant COLOR writes. It handles a remapped ART position even
when the raw family request is 899 and the active family is 901.

The routine uses E147's UI switch byte, 0xa32d9d0d, where 1 is Movie.
Movie keeps an equal 898 request on the stock same-family path. It also
takes that path when COLOR is active, the incoming native family matches
the recorded physical position, and `dm_mode` still assigns COLOR to
that position. All other requests execute the original Caduceus path.
The assembler source is [dial-reapply.s](../../devkit/om-cine/dial-reapply.s).
At 120 bytes, the routine fits in the already verified spare ext8 tail.
The builder checks the baseline hash, hook span and free bytes before
creating a detached emulator image. The overlay hash is
`b44612439acc7936eb8978ab9f511d9720f6a50f99d8d667beffeb31d403b968`.

Five takes used the assembled code and native buttons. Every take ran
the stock start command 16 and stop sequence 26, 17, 23 once. Each stayed
stopped for at least 4.5 seconds of emulated time. The emulator supplied
the recorder replies. The preview renderer was absent from these takes.

| Codec | Selections with clean stops | Mapped ART and COLOR changes |
| --- | --- | --- |
| H.265 | Muted, Portra 400, Ektar 100 | Ektar 100 on ART, Portra 400 on return to COLOR |
| H.264 | Portra 400, Ektar 100 | Ektar 100 on ART, Portra 400 on return to COLOR |

The ART test supplied the two existing `dm_mode` and `dm_turn` setting
read fixtures and moved the Creative Dial through ART and COLOR in the
emulator. Those turns selected film values 105 and 100. The stops during
the remapped ART takes compared 901 with 899 and skipped the redundant
write. On the real return to COLOR, the position differed and the stock
setter path ran even though the raw family comparison was equal.

The same image then ran the Main 10 Portra trial for 60.527 emulated
seconds. The host preview contains 900 frames, sampled from 173 distinct
frames of the supplied Main 10 source and looped to fill the take.
The 42 intermediate card checkpoints verified. The recorder issued
one start and one stop, kept its color record through standby, and its
captured start packet passed the isolated native replay. The completed
file matched the earlier stop-only trial byte for byte.

Physical recording and camera image output remain unverified.
