---
date: 2026-12-17
status: camera-tested
areas: [tone-colour, looklab]
branch: feature/lightroom-presets
---

## The camera's order: light matrix, split toning and RGB curves, tone, the 12 colours, then Cb and Cr limited
Found by trying orders against four film JPEGs (Portra 160, Gold 200, Portra 400, Velvia 50; CC170228..CC170231, one
RAW of the fine hue target, recipes of commit 51d99ae).

1. In light: WB shift, Color Mix, Channel Swap, as one matrix (`2026-12-17-wb-shift-and-colour-mix-in-the-sensors-light.md`).
2. Split toning and the RGB curves, on R, G, B.
3. Tone, on Y.
4. The 12 colours: Hue and Saturation keep Y, Light adds 0.00237 x raw x the Cb / Cr chroma to Y.
5. Cb and Cr each stop at half the range, then R, G, B are clipped.

Mean difference (CIEDE2000) of LookLab's maths from the JPEGs, old order and new: Portra 160 0.76 / 0.69, Gold 200
0.78 / 0.72, Portra 400 0.66 / 0.58, Velvia 50 1.94 / 1.40. `webapp/src/camcolour.ts` (exports) and `preview.ts` use it.
Check a film again with `research/sl-steps/compare.py CAMERA.jpg NOFILM.jpg --film NAME`.
