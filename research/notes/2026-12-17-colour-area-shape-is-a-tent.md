---
date: 2026-12-17
status: camera-tested
areas: [tone-colour]
branch: feature/lightroom-presets
---

## A colour's Hue effect is a tent that peaks where two areas of the other ring meet
Follows `2026-12-17-stock-colour-areas-found.md`.

- Photos: one RAW of `hue_target.py --fine` (CC170205), developed in the camera five times with RAW Data Edit: all zero
  (CC170206) and four copies with three colours each at Hue +5 (CC170207..CC170210). The three areas in a copy do not
  overlap. Settings read from each copy's XMP, all at 6400 K.
- Outside the changed areas 0 of 194 patch readings turned by 1 degree or more (worst 0.5).
- Inside an area the turn rises in a straight line from 0 at the start to one peak, then falls in a straight line to 0.
- **The peak is at the one boundary of the other ring that lies inside the area.** So the 12 peaks are 12 points on the
  circle, and a hue between two points gets a mix of those two colours only:

| Colour | Peak | Colour | Peak | Colour | Peak |
|---|---|---|---|---|---|
| Violet | 34 | Orange | 134 | Green-cyan | 266 |
| Magenta | 74 | Yellow | 165 | Cyan | 302 |
| Red | 90 | Yellow-green | 177 | Blue-cyan | 318 |
| Orange-red | 104 | Green | 228 | Blue | 334 |

- Angles are Cb / Cr degrees of the JPEG. With the peak set by this rule and only the height fitted, the RMS error is
  0.34 degrees per 1000 raw, about 1.5 degrees at +5. The best free peak gives 0.23, a peak in the middle 1.26.
  Yellow and Blue in the full row fit worst (0.65 and 0.78): their best peaks are 3 to 5 degrees from the rule's.
- Heights: 7.0 to 9.8 degrees per 1000 raw in the full row, 6.2 to 9.0 in the darker row.
- **Hue -, Saturation + and Lightness + follow the same tent** (copies CC170211..CC170213: Yellow, Magenta and Cyan at
  Hue -5, Saturation +5 and Lightness +5). Outside their areas no patch turned by 0.5 degrees, or changed by 0.01 in chroma
  or 0.1 in L*.
- Not tested: Saturation -, Lightness -, and Hue - / Saturation / Lightness on the other nine colours.
- The calculations are in `research/sl-steps/colour_model.py` (`2026-12-17-colour-model.md`). The
  figures in the list above are for the five Hue + copies alone.
