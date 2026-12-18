import { afterEach, describe, expect, it } from 'vitest';
import { sliderBins } from '../src/camcolour';
import { blankLook } from '../src/pack';
import { hueToEven, setHueSteps } from '../src/preview';
import { filmByName, filmLook } from '../src/om3films';

// #172: Hue raw a step, the same for every colour: 1000 up to v0.41 (OM3_HUE_FLAT), 860 from v0.42 (OM3_HUE_EVEN).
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

  it('the preview turns every strong colour 5 to 10 degrees a step on v0.42, and other amounts on the flat firmware', () => {
    const peaks = (steps: 'flat' | 'even') => Array.from({ length: 12 }, (_, k) => {
      const l = blankLook('colour', 'x'); l.hue[k] = 5;
      return (Math.max(...sliderBins(l, 720, steps).shift.map(Math.abs)) * 180) / Math.PI;
    });
    peaks('even').forEach((v) => { expect(v).toBeGreaterThan(24); expect(v).toBeLessThan(51); });
    expect(peaks('flat')).not.toEqual(peaks('even'));
  });
});
