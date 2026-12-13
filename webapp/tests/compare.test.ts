import { describe, expect, it } from 'vitest';
import { blankLook } from '../src/pack';
import { compareRows, settingRows } from '../src/compare';

describe("Compare's settings side by side", () => {
  it('a blank film is all neutral', () => {
    expect(settingRows(blankLook()).every((r) => r.neutral)).toBe(true);
  });

  it('two equal films differ nowhere', () => {
    expect(compareRows(blankLook(), blankLook()).some((r) => r.differs)).toBe(false);
  });

  it('names the settings that differ, as the editor does', () => {
    const a = blankLook('colour', 'A'), b = blankLook('colour', 'B');
    b.sat[3] = 2; b.tone.shadows = -1; b.advice.contrast = 1;
    b.split = { sh_color: 8, sh: 2, hl_color: 1, hl: 0 };
    b.wb = { a_b: 2, g_m: -1 }; b.film_iso = 100; b.border = -2;
    b.mix = [0, 3, 0, 0, 0, 0]; b.rgb = { r: [0, 1, 0, -2, 0], g: [0, 0, 0, 0, 0], b: [0, 0, 0, 0, 0] };
    const d = Object.fromEntries(compareRows(a, b).filter((r) => r.differs).map((r) => [`${r.group} · ${r.label}`, [r.a, r.b]]));
    expect(d).toEqual({
      'Film · Film ISO': ['None', 'ISO L100'],
      'Color Mix · Red Sat': ['0', '+3'],
      'RGB Curves · Red curve': ['Flat', '0  +1  0  −2  0'],
      'Colour wheel · Saturation · Red': ['0', '+2'],
      'Split toning · Shadows': ['Off', 'Cyan 4'],
      'WB shift · A–B / G–M': ['0', 'A2.M1'],
      'Highlight & Shadow · Shadows': ['0', '−1'],
      'Camera · Contrast': ['0', '+1'],
      'Camera · Border': ['None', '2 black'],
    });
  });

  it('a setting only one film has (Grain Size with grain on) shows as a dash on the other side, in its place', () => {
    const a = blankLook(), b = blankLook();
    b.film_grain = 2; b.grain_size = 3;
    const rows = compareRows(a, b), i = rows.findIndex((r) => r.key === 'grain_size');
    expect(rows[i]).toMatchObject({ a: '—', b: 'Coarse', differs: true });
    expect(rows[i - 1].key).toBe('grain');
  });
});
