---
date: 2026-12-17
status: camera-tested
areas: [tone-colour, looklab, films]
branch: feature/lightroom-presets
---

## A four-saturation chart and one-setting RAW edits: each setting alone fits, Color Mix fits a new light curve
Colour differences are CIEDE2000. The chart: `research/sl-steps/sl_target.py --levels`, the 12 colours at saturation
0.25, 0.5, 0.75 and 1, shown full screen and photographed in RAW+JPEG with the 60 mm macro.

- **Separate shots mislead.** One handheld shot per film moved the framing, and Auto WB gave each shot other gains
  (maker notes 0x0100). LookLab's film maths against those shots: Velvia 50 3.7, gray off by 4 to 7. Against RAW Data
  Edit copies of the no-film RAW, the same films: Velvia 50 1.75, Portra 400 1.19, Gold 200 0.85, Portra 160 0.68.
  Use RAW Data Edit of one RAW for every film check.
- **RAW Data Edit with no film** matches the JPEG shot with the RAW within 0.4.
- **One setting per edit**, against LookLab's maths of that setting alone: Lightness Yellow -4 0.06, Lightness Blue +4
  0.14, Saturation Yellow +5 0.07, Color Mix Blue Saturation -4 0.63, Color Mix Blue Hue -4 0.63.
- **Lightness and Color Mix leave no trace in the file**: only Saturation is in the maker notes (0x0539). The edits were
  told apart by which setting's maths fits each one.
- **Color Mix:** its matrix is exact (it is in the maker notes), so the error was the curve from JPEG values to light.
  `wb_shift.py` now also fits that curve to the two Color Mix edits. Color Mix edits 1.72 / 1.96 -> 1.32 / 1.61 RMS
  levels, the WB edits 0.01 to 0.08 worse. Films: Portra 400 1.19 -> 1.06, the others the same.
- **Tried and worse:** Lightness from the chroma after Saturation (Velvia 50 1.75 -> 2.36), from the chroma after the
  Cb / Cr limit (2.26 / 2.33), out-of-range colours brought back by less chroma at the same Y (2.80 on the handheld
  shots), the 12 colours before the RGB curves or before tone (Velvia 50 1.80 to 2.03, Gold 200 0.96 to 1.36).
- **Left:** Velvia 50's strong yellows are 8 to 10 L* too light and its strong blues 4 to 5 too light. Each setting
  alone fits, so it comes from settings together: Saturation +5 with Lightness -4 in yellow, or its RGB curves and tone.
  Next: RAW edits with two settings together.
