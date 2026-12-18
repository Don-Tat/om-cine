---
date: 2026-12-17
status: camera-tested
areas: [tone-colour]
branch: feature/lightroom-presets
---

## The stock 12 colour areas are found: two rings of six, in the table at 0x606ba608
- Table: 12 records of 28 bytes at 0x606ba608, read by the colour builder 0x60518381 (called from 0x60518615). Record
  order is `hl_lut`'s permutation. Halfwords: +0 hue start, +2 hue length, +4 / +6 saturation start / length, +8 / +10
  lightness start / length, +12 hue amount, +14 saturation gain, +16 lightness amount. Full circle = 32768.
- The field names come from the register names in OM Workspace's `OlyPoplar.dll` (`YC1_NV_HS_n`, `HL`, `SS`, `SL`, `YS`,
  `YL`, `HW`, `SW`, `YW`). The stock hue and lightness amounts are 0, so the stock camera only
  changes Saturation per colour. Our patch fills those two fields.
- Areas in degrees of the Cb / Cr angle (atan2(Cr, Cb)), printed by `research/sl-steps/sector_edges.py`. Given the decoded main
  block, it also compares its constants with the firmware:

| Ring 0 | From | To | Ring 1 | From | To |
|---|---|---|---|---|---|
| Magenta | 34.0 | 89.0 | Red | 74.0 | 103.5 |
| Orange-red | 90.0 | 133.5 | Orange | 104.0 | 164.0 |
| Yellow | 134.0 | 176.0 | Yellow-green | 165.0 | 227.0 |
| Green | 177.0 | 265.5 | Green-cyan | 228.0 | 301.5 |
| Cyan | 266.0 | 317.0 | Blue-cyan | 302.0 | 333.5 |
| Blue | 318.0 | 33.5 | Violet | 334.0 | 73.5 |

- Each ring covers the circle once, so every hue lies in two areas, one from each ring.
- **Camera check:** 12 RAW Data Edit copies of one photo (CC170193..CC170204, one colour at Hue +5 each) against the
  all-zero copy CC170192. The all-zero copy matched its original at 0.0 degrees on every patch. A patch turned by 1
  degree or more exactly when its angle was inside the changed colour's area: 144 of 144 patch and colour pairs.
- It explains the chart results. The chart's red patch is at 108 degrees, past the end of Red (103.5), so Hue on Red
  cannot move it. Blue-cyan's patch is at 303, the very start of its area, so it barely moves.
- The turn inside an area is a tent: `2026-12-17-colour-area-shape-is-a-tent.md`.
- A hue table (`hue_tab`) scales the turn of a colour. It cannot change which hues the colour reaches. The start and
  length fields could, but changing them would also move the stock saturation areas.
- The angle is measured on the JPEG. The camera works on its own signal before that, so the edges seen in a JPEG may
  differ a little.
- Dead end: photos of a screen held by hand, one per setting. Framing and the screen's white moved other patches by up to
  20 degrees. Develop one RAW with RAW Data Edit instead.
