---
date: 2026-12-27
status: emulator
areas: [video, stock-reuse]
branch: experiment/movie-reference
---

## Range-sensitive key construction and the dial's separate converter

In the grouped HEVC lab, changing 1361 and half-pressing alone did not
call the observed key converter. Moving the creative dial to COLOR and
back to standard during each range did. That caller clears descriptor
+6 before conversion. Its results stayed at 11 and 2 while recorder
header +14 stepped through 1,2,3,4,5,0. The dial calls therefore cannot
establish the selected movie gamma. The observations before REC are
isolated calls to the packet builder using current settings.

A different path in stock 1.1 reads a range byte. native-stages.mjs
enters 0x6046b5e0 with a0 synthetic input, [d2,a2,a3],92. It calls
0x6046bce0 with a0 a 60-byte destination and a1 input, [d2,d3,a2,a3],40.
That calls 0x6046c084 with a0 input, a1 destination +8, d0 force flag,
[a2,a3],24. The test stops on return at 0x6046bd2f and reads a2+8.
Treat d0/d1/a0/a1/MDR as volatile. No enclosing return value tested.
Continuing the isolated builder encountered an unmodeled peripheral read.

Across 384 synthetic combinations, input +386 supplied mode 2, 3 or 11.
+914 values 1 through 5 yielded keys 2000 through 2004. Values 6 and 255
fell back to the mode. With +218 equal to 1, +914 and +751 zero, the
key was forced to 2 unless +830 was 1 and bit 2 of +908 was set.
The 36 gamma cases now use this four-byte result with +751 set to 1.
The handoff to the gamma request remains manual. No evidence yet that
recorder header +14 feeds +914 or that the output affects movie pixels.

gamma-sweep.json recorded only after restoring standard HEVC. Strict
stop passed with 30 ordered samples and four checkpoints. The booted
run had zero hits on the range-sensitive path throughout the sweep
and recording.
