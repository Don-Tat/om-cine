---
date: 2026-12-17
status: analysis
areas: [looklab, tone-colour]
branch: feature/lightroom-presets
issues: [209]
---

## LookLab's grade fit finds the RGB curves by fitting them alone first
`fitLook` (`webapp/src/convert.ts`) moves one slider at a time. WB comes first, so it took the warm mid-tones of a
grade that bends each channel, and no single curve step then paid for its penalty. One more search now fits the 15
curve points alone before the full descent. The search with the lowest cost wins, so a fit's cost never goes up.

Mean ΔE between the grade and the film, and the number of renders, on made-up grades:

| Grade | ΔE before | ΔE now | Renders before | Renders now |
|---|---|---|---|---|
| `[r ** 0.8, g, b ** 1.25]` (#209) | 1.70 | 0.99 | 2006 | 2798 |
| `[r, g ** 0.85, b ** 1.15]` | 1.92 | 1.10 | 2091 | 2085 |
| `[r ** 0.9, g, b ** 1.1]` | 1.56 | 1.32 | 997 | 1242 |
| Faded, `0.05 + 0.9 x` | 1.59 | 1.34 | 1101 | 1535 |
| The test's XMP preset | 5.07 | 4.63 | 3107 | 4359 |
| Warm faded | 2.76 | 2.76 | 2550 | 3447 |
| `[r ** 1.25, g, b ** 0.8]` | 1.83 | 1.83 | 1523 | 2034 |
| A slider preset we export | 1.64 | 1.64 | 1098 | 1368 |

- The searches of one fit share a cache of the looks they tried. Without it the same results took up to 3540 renders
  on the first grade and 4743 on the XMP preset.
- Most of a render's time went into working out, for all 720 hue angles, how far each of the 12 colors reaches. That
  never changes, so `sliderBins` (`webapp/src/camcolour.ts`) now keeps it. With smaller savings in the fit's color
  difference, the tone table and `renderLook`, the eight grades together take 1.8 s, against 6.9 s before the extra
  search (Node, one computer). The fits are the same, and 600 random looks render to the same bytes.
- The progress bar's 4500 still holds: the XMP preset counts 4231.
- Starting from the curves and Color Mix together, or the curves and tone sliders together, was not better overall.
- **Still open:** on `[r ** 1.25, g, b ** 0.8]` the fit keeps a WB shift and split toning. The curves reach a ΔE of 1.50
  there, but with more slider steps, so the penalty makes their cost higher.
