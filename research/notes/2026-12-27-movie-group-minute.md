---
date: 2026-12-27
status: emulator
areas: [video]
branch: experiment/movie-reference
---

## Group selection holds for a minute of Main 10 replay

Ran devkit/om-cine/group-minute.json with the same 4K OM-Log400 source as
wide-minute.json. The grouped setter replaces the private range-table edit.
After the initial [1,254,9], all five observations from configuration through
standby gave [1,0,9,901,54]. Header bytes 14 and 44 stayed 0 and 1.
One REC interval lasted 60.560489594 emulated seconds. verify_live.py --minute
passed 42 checkpoints and both screen captures.

Across runs the ordered graded frame hashes, center digests and selected
profiles matched. Full TFT hashes differed at some samples as did capture
times. The clean MP4 files were byte identical. PyAV decoded each at 15 fps
with exact i/15 timestamps for 900 frames. SHA-256 over concatenated
yuv420p10le arrays was ed344e860fb3768dc32bdd8d630a7a6d110e29202be9d16ff04226085abf6edb.
Every frame contained luma codes outside multiples of four after decoding.
That alone cannot establish native processing precision.

This tests the stop-only emulator setup with 173 samples looped and a
640×360 host Portra preview. It does not establish camera encoding, native
look rendering, sustained 4K operation or the safety of enabling video hooks.
