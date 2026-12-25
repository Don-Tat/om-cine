---
date: 2026-12-25
status: emulator
areas: [video]
branch: experiment/movie-reference
---

## Movie Noise Filter reaches a cross-core command

On E147 1.1, four ungraded REC runs paired AVC and experimental HEVC with
film 1 Noise Filter Off and High. Each used the same 30 host frames.
The property read at 0x607187cf (key 0x9719) returned to 0x603c803f.
Observers at 0x603c8044 and 0x603c8050 saw the signed store and its range.
At 0x603c808f, a0 pointed to a block whose signed halfwords at +52/54/56
were [-2,-2,1] for Off or [1,-2,1] for High. d0 was 0x2001 and d1 was 16.
After the call to 0x60700fb4, the observer at 0x603c8096 saw d0 low
half zero and MDR 0x60700ff7 in every run.

Static analysis places that return after the call to 0x60318f36. The
0x2000 bit selects the cross-core send at 0x6004f58e. The receiver and
its use of +52 remain unverified. Do not infer filtering from a zero reply.
All center digests matched within each pair. The emulator displays host
frames, so this cannot rule out an effect on the camera. See
[the comparison](../../devkit/om-cine/DETAIL.md) and verify_noise.py.
