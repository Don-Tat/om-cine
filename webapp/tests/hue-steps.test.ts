import { afterEach, describe, expect, it } from 'vitest';
import { hueToEven, om3Cal, OM3_CAL, OM3_HUE_FLAT, setHueSteps } from '../src/preview';
import { filmByName, filmLook } from '../src/om3films';

// #172: from v0.42 every colour turns 6 degrees a Hue step; up to v0.41 each turned its own amount (OM3_HUE_FLAT).
describe('even hue steps (#172)', () => {
  afterEach(() => setHueSteps('even'));

  it('keeps a film\'s turn: Kodachrome 64\'s Orange -4 on the flat firmware is -5 on the even one', () => {
    const k = filmByName('Kodachrome 64')!;
    expect(k.hue_flat).toEqual([0, -4, -1, 0, 0, 0, 0, 0, -1, 0, 0, 0]);
    expect(k.hue).toEqual([0, -5, -1, 0, 0, 0, 0, 0, -1, 0, 0, 0]);
    expect(hueToEven(k.hue_flat!)).toEqual(k.hue);
  });

  it('gives a film the numbers of the chosen firmware', () => {
    const k = filmByName('Kodachrome 64')!;
    setHueSteps('flat');
    expect(filmLook(k).hue).toEqual(k.hue_flat);
    setHueSteps('even');
    expect(filmLook(k).hue).toEqual(k.hue);
  });

  it('leaves 0 alone, keeps a set colour at least one step and stays within -5..5', () => {
    expect(hueToEven(new Array(12).fill(0))).toEqual(new Array(12).fill(0));
    const one = hueToEven(new Array(12).fill(1));
    expect(one.every((v) => v === 1)).toBe(true);
    expect(hueToEven(new Array(12).fill(5)).every((v) => v === 5)).toBe(true);
    expect(hueToEven(new Array(12).fill(-5)).every((v) => v === -5)).toBe(true);
  });

  it('keeps today\'s preview on the flat firmware and scales each colour by the even table on v0.42', () => {
    expect(om3Cal('flat')).toBe(OM3_CAL);
    const even = om3Cal('even');
    OM3_HUE_FLAT.forEach(([dn, up], k) => {
      expect(even.hueDown[k]).toBeCloseTo(OM3_CAL.hueDown[k] * 6 / dn, 6);
      expect(even.hueUp[k]).toBeCloseTo(OM3_CAL.hueUp[k] * 6 / up, 6);
    });
  });
});
