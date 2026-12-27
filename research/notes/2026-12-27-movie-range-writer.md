---
date: 2026-12-27
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Two range converters agree, and the setup routine writes the key input

The recorder reads properties 37729 and 7489 before converting them into
header +14. In gamma-sweep.json direct reads of these properties yielded
[1,254], [1,255], [1,253], [1,252], [1,251], [0,254]. The two stock
converters 0x60465601 (setup) and 0x6046ee51 (recorder) agreed for enable
0 and 1 and all 256 second bytes. Both take d0 enable and d1 member,
return d0 index, [d2],4.

In isolated stock E147 1.1 calls with base HLE stubs, replay the measured
pair at +384/+385 and header mode at +386 of a synthetic job. +218 and
+751 are set to 1 to avoid the forced key path. The pair's placement is
an inference. No direct copy of recorder +14 into the job was needed.

- 0x604847ec caches a0 740-byte block and a1 60-byte block, [a2,a3],12.
- 0x60484821 restores them into a separate zeroed a0 destination, [a2],16.
- 0x60488a23 takes a0 restored job, [d2,d3,a2,a3],32. Store at
  0x60488a92 replaces a sentinel at +914 with the setup converter result.
  Observe immediately after at 0x60488a95. Treat d0/d1/a0/a1/MDR as
  volatile for all calls. Only the converter register results were used.

Pass that same job to the [key builder](2026-12-27-movie-range-key.md).
The five enabled settings produced keys 2000–2004 and standard yielded
2. Both gamma variants for all six keys matched the earlier isolated
RGB results. The host still passes the job between calls and copies
the four-byte key to the gamma request. The booted sweep had zero
setup and range builder hits, restored standard HEVC and passed the
30-frame strict-stop check. No camera pixel or timing claim.
