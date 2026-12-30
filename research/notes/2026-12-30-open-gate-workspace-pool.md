---
date: 2026-12-30
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## The larger development workspace fits in the native pool

The [alternate development replay](2026-12-30-open-gate-route-two-workspace.md)
now runs the native pool 5 allocator. The two regions used by commands
18 and 19 come from table bases 0x60659d78 and 0x60659f10. The selected
key is frame +138, 27 for the UHD control and 0 for the two 4:3 trials.
0x6047aa53 and 0x6047aae7 take a0 destination and d0 format key, each
with frame `[d2,d3,a2],32`. They fill descriptors at frame +476 and
+560. For key 27 the full region pairs are 43×33 and 123×68. For key
0 they are 43×31 and 324×244. The emulator checks that the firmware
copies these pairs into the context and uses `round_up(width, 64) ×
height × 2` bytes for each command. The second command starts after
the first. This explains the 191,360-byte span in both 4:3 trials.

The replay starts the native pool constructor fragment at 0x60543162
and stops at 0x60543181. Its call to 0x6053fe94 has a0 pool control
0xa31f95e8, d0 base 0xbfb00000, d1 span 387,020,800, a1 896 and
stack +4 of 4,096 in the caller, with frame `[d2,a2,a3],12`.
The constructor yields 4,096 pages of 94,464 bytes. The last page
ends at 0xd6c00000, before the recorder ring starts at 0xd6c17800.
The tested pool 92 extent is below pool 5. Heap bookkeeping at
0x60024068 and 0x6002409a and synchronization at 0x6047373e,
0x60473754, 0x605438a5, 0x605438c6 and 0x6004d705 are modeled.
The allocator itself runs its stock code.

The replay measures the first allocation's rounded extent from the
next live allocation. The stock 177,152-byte request consumes two
pages (188,928 bytes). Even after rounding, the 4:3 commands extend
2,432 bytes into the next allocation's range. The emulator-only
resize changes the checked immediates at 0x60465a89 and 0x6046ad1c
to request and record 191,360 bytes. Pool 5 then reserves three
pages (283,392 bytes), enough for both commands in all four 4:3 cases.
The UHD control uses the stock request and fits its 21,632-byte span.

For each size and codec, the test holds as many separate workspaces
as there are recorder slots. The allocation calls use 0x60465a73
with a0 pointer output, d0 selector 1 and frame `[d2,d3,a2],56`.
0x60465ad2 takes d0 selector 1, d1 pointer and `[d2,d3],52` to release
a slot. Both calls return status in low d0. The test releases the
second workspace, verifies that the next request returns the same
address with all other workspaces held, and releases all workspaces.
Treat d0/d1/a0/a1, MDR and flags as volatile on complete calls and
all registers as volatile at fragment stops. Each frame replay still
stops before the native clock register write. Sensor timing, the
hardware's buffer writes and actual recording remain unverified.

The [register-transfer follow-up](2026-12-30-open-gate-imaging-register-transfer.md)
runs the UHD controls and the resized 4:3 cases past this clock write
to check the first auxiliary request.
