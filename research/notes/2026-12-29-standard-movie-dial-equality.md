---
date: 2026-12-29
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Standard Movie Picture Mode can keep its stock dial equality check

The [native codec menu experiment](2026-12-28-hevc-standard-via-movie-menu.md)
keeps Same as Camera available in H.265. In the Caduceus ROM, stopping
recording then repeats the Creative Dial setting write and starts a new
take. The original E147 ROM with the same one-byte codec edit confirms
HLG, OM-Log400 and Same as Camera in the native picker and stops once.
Stock reaches the dial comparison twice at stop, both times with family
898 already selected. The first comparison has the same immediate
caller as a real Creative Dial turn.

The center dial position uses family 898. Caduceus maps the other four
families in `sx_set`, so the center position can keep the stock equality
rule without involving the virtual REC state. The `standard-equal`
experiment takes the stock skip whenever both compared registers hold
898. With everything else held at the pinned macOS build and emulator,
the native codec and picture-mode controls gave these 30-sample results.

| Movie mode | Dial experiment | Recorder commands | Result |
| --- | --- | --- | --- |
| Muted H.265 | Equality for 898 | 30, 31 | Two skips, clean standby |
| Natural H.264 | Equality for 898 | 30, 31 | Two skips, clean standby |
| Portra 400 H.265 | Equality for 898 | 30, 31, 30 | Repeated write to 901 and an extra take |
| Portra 400 H.265 | Stock equality for every family | 30, 31 | Two equal comparisons of 901, clean standby |

The passing trials checked both display captures and four live card
checkpoints each. Muted kept mode byte 3 and codec byte 1 in its REC
header. Natural kept mode byte 2 and codec byte 0. Portra kept mode byte
11 and codec byte 1. The verification of the standard-only control now
requires a matching guard hit in the stop interval.

A second test used a locally assembled 27-byte E147 routine in the
verified spare tail of ext8. The unmodified baseline main hash was
`1c27255ce434192b3251a7310240fbc7ee71345dfe232befca201be4e9a73884`.
The test replaced the eight-byte comparison and call span at
0x6109355f. Equal 898 continues at 0x61093576. The other path calls
the original dial check at 0x61090175 with its original
`[d2,d3,a2],40` frame and continues at 0x61093567. The check takes no
explicit argument, reads the camera's state and returns its decision in
d0. Treat d0, d1, a0, a1 and flags as volatile. The patch and one-byte
codec edit were loaded in a private emulator image.

The compiled routine confirmed HLG, OM-Log400 and Same as Camera via
the native Movie menu, selected Muted and reached `TAKE_FUNC` with
commands 1, 16, 26, 17 and 23. The take stayed stopped for at least
4.5 emulated seconds. The native condition itself executed during this
run. The emulator still supplied recorder replies.

In the same session the two-assignment fixture mapped ART to Ektar 100
and COLOR to Portra 400. Starting from Portra, physical dial events for
ART and COLOR raised film values 105 and 100. Restoring the stock
equality rule for every family raised only 105. On return to COLOR, the
stock branch skips the update because requested and active family are
both 901. The guard for 898 preserves that mapped transition and leaves
the film-specific restart to be resolved. Camera recording and native
image quality remain unverified.
