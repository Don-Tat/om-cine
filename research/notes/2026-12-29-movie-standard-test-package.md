---
date: 2026-12-29
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Standard H.265 movie options are in a local test package

[The package builder](../../devkit/om-cine/build_movie_standard.py) uses
the exact macOS arm64 Caduceus build from the pinned upstream source.
It checks the original package, decoded main image, GUIDES.BIN and
CODE.BIN by SHA-256 before producing a test directory. The existing
firmware container code re-encodes the patched main component. The
builder parses the result, checks every component checksum and compares
the remaining components byte for byte.

The byte audit found 124 changes across three reviewed regions. The
range rule at 0x605d2452 accounts for one. The Creative Dial branch at
0x6109355f accounts for eight. The rest are in the 120-byte routine
beginning at 0x617e4708 inside the existing ext8 tail. See the
[Movie menu test](2026-12-28-hevc-standard-via-movie-menu.md) and
[compiled dial guard](2026-12-29-movie-dial-same-position.md) for the
arguments and stock branch behavior. The baseline passed all 14
repository static checks. Two package builds from that baseline
produced identical manifests. A fresh baseline build from the official
file with binutils 2.42, Pillow 10.2.0 with RAQM enabled and the DejaVu
Sans Condensed fonts reproduced the same package and card hashes.

The SHA-256 for `E1479999.BIN` is
`53ee10d39c9227f7ce9b69e04fc733391c383be731620fa8829b6cc05206219f`.

The emulator verified the package's exact decoded image before boot.
In H.265, the Picture Mode menu went from HLG to OM-Log400 to Same as
Camera. The short Muted HEVC and Natural AVC takes kept their native
codec and mode fields through REC and standby and issued one start and
one stop per take. A Portra HEVC run retained its film selection for
60.527 emulated seconds. Its 900-frame host-rendered Main 10 file
matched the previous compiled-guard preview byte for byte. All 42
intermediate card checkpoints verified.

The package remains a local test candidate. The owner's physical test
is needed to check startup, the menu, a real H.265 recording and its
playback.
