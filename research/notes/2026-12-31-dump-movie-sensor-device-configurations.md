---
date: 2026-12-31
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Both movie sensor builders select and overlay profile templates

The [profile selection replay](2026-12-31-trace-movie-sensor-mode-profiles.md)
now runs both device builders on E147 1.1. The builders take `a0` as the
execution record with frame `[a2,a3],12`. They resolve its `+28`
companion's `+60` profile with 0x601ad917. The execution record points
to the command at `+0`. Command `+32` points to the device context.
0x601b6edc copies 120 bytes from the bank at 0x602c61b0 to the pointer
in device context `+196`. 0x601b6f2d copies 208 bytes from the bank at
0x602c6384 to the pointer in `+200`.

The replay stops immediately after each copy at 0x601b6f06 or 0x601b6f57,
compares every byte with the selected row, checks both destination
guards and then calls each full builder. Both return status zero in
low `d0`. Treat `d0`, `d1`, `a0`, `a1`, flags and MDR as volatile.
The second builder's indexed property read returns zero in this fixture
and the optional diagnostic field override is disabled. The builders
update memory only in this replay.

| Profile | Physical row | 120-byte source | 208-byte source |
| ---: | ---: | --- | --- |
| 103 | 96 | 0x6028d618 | 0x602a23b8 |
| 104 | 97 | 0x6028d690 | 0x602a2488 |
| 106 | 99 | 0x6028d780 | 0x602a2628 |
| 108 | 101 | 0x6028d870 | 0x602a27c8 |
| 111 | 104 | 0x6028d9d8 | 0x602a2a38 |

For both templates the `+0` word's bits 7–14 give the profile and bits
19–23 give the requested mode in these five cases. The full word at `+4`
also matches the mode. In the 120-byte template the halfwords at `+8`
and `+26` match the profile and its nominal rate. Profile 104 retains the
template's rate 30 even through the alternate lookup with input rate 60.

| Mode 17 at rate 30, profile 104 versus 106 | Changed word offsets (decimal) |
| --- | --- |
| 120-byte template | 0, 8, 12, 16, 28, 32 |
| 120-byte builder output | 0, 8, 12, 16, 28, 32, 44 |
| 208-byte template and builder output | 0, 16, 20, 200, 204 |

The extra difference at `+44` is the request flag copied from primary
`+44` by 0x601ac23e. It also ORs masked primary flags into `+36`, copies
primary `+24` to `+40` and fills `+22` for mode 22. In the 208-byte
builder, 0x601ac093 takes the companion's halfwords at `+6` and `+8`,
the byte at `+22` and the word at `+16` to device offsets `+8`, `+10`,
`+12` and `+84`. The `+10` value passes the mode-specific helper described
in the earlier note.

The 208-byte `+16` word rises from 1946 to 2449 between profiles 104 and
106. It is 4865 and 6367 for the two mode-18 profiles. These exceed the
supplied still's 3912-row raw array. The five configurations contain no
aligned halfword equal to the raw array's 3912 rows, its 3888-row active
crop, the UHD files' 2160 output lines, or the geometry table's candidate
2916-line UHD source span. The last figure is inferred from scaling.
The request setting for the supplied raw still is unknown. The working
field names therefore cover only fields with known inputs. A packed or
scaled window remains possible.

`node sensor-mode.mjs "$EMU"` prints the comparison and verifies both
copies. Append `--dump-configs` to include the template and completed
bytes. Keep that output under the private firmware workspace.

### Work back to the EXP inputs

Static analysis finds one source in the EXP autofocus and exposure path.
The working record at 0x62ab90d0 has `capture_mode` at `+172` and
`capture_fps` at `+180`, as identified by the diagnostic at 0x60565f65.
0x6056e4a5 fills those fields. Its override path reads indexed object
62490 when index 0 is 1 and byte `+106` is 2. It stores index 1 at
`+172` and index 6 at `+180` and `+182`. There are separate branches for
the automatic tables and special mode selection. At 0x605647ad through
0x605647cf the request builder transfers `+172` to EXP input `+0` and
copies `+180` to both `+12` and `+14`. This is one source for those fields.

The primary writer 0x6057f85d takes `a0` prepared record, `a1` primary
output and `d0` auxiliary pointer with frame `[d2,d3,a2,a3],36`.
0x6057f7bb prepares the input with `a0` EXP input, `a1` context and
`d0` output, frame `[a2,a3],12`. It copies EXP input `+0` and byte `+16`
to prepared `+8` and `+12`. Context `+256` supplies an optional overlay
pointer at prepared `+36`. 0x60581667 returns the initial flag. In stock
E147 the fallback provider 0x60181fff returns zero. The formatter at
0x6057f8c9 writes the initial flag, then may replace it with overlay
`+44`. Isolated calls give mode 17 flag 0 with EXP byte `+16` set to
either 0 or 1, and flag 1 with the seeded overlay. Mode 18 gives flag 1
with EXP byte `+16` set to 1. The separate phase-1 builder 0x6057f987
starts with a prebuilt 92-byte primary copy. Treat caller-save registers
as volatile for these calls. The flag's source in normal REC is open.

### UHD REC control

Separate 30-frame booted controls for Natural AVC and Muted HEVC used the
[local picture mode trial](2026-12-29-movie-standard-test-package.md).
Both sent synchronous REC start command 16 and used recorder selector 8. The
indexed capture override read `[0,1,120]` at indices `[0,1,6]` during REC.
The override gate is off in the observed settings. The traced capture
builder, its EXP transfer, EXP producer, primary store, sensor sequence
sender and profile lookup each had zero hits from the pre-Movie idle
through stop and standby. The emulator acknowledges the movie command
and records using the host path. The recorder's own mode field of 30
belongs to its packet namespace. Normal UHD's sensor mode, profile and
active height remain unverified. The next comparison needs a trace that
reaches the sensor request in a native UHD session and in a full-size
still capture.
