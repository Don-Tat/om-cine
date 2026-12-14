import { describe, expect, it } from 'vitest';
import { applyCurvesBin, curvesBin, readCurvesBin } from '../src/curvesbin';
import { mixMatrix, parseSwap, SWAP_BW, SWAP_P, withSwap } from '../src/curves';
import { crc32 } from '../src/format';
import { CAMERA_FILMS, filmLook } from '../src/om3films';
import { emptyBank, profilesBin } from '../src/om3';
import type { Look } from '../src/pack';

// Channel Swap (firmware v0.41): a film's swap in CURVES.BIN v2 entry byte 19, and the preview's Mix x P.
// Made-up looks, not anyone's own.
const look = (f: (l: Look) => void, i = 0) => { const l = filmLook(CAMERA_FILMS[i]); f(l); return l; };
const bankOf = (...ls: Look[]) => { const b = emptyBank(); ls.forEach((l, i) => { b[0][i] = l; }); return b; };
const a = look((l) => { l.swap = 1; }, 0), b = look((l) => { l.swap = 5; l.mix = [0, 2, 0, 0, 0, 0]; }, 1), c = look(() => {}, 2);
const bank = bankOf(a, b, c), lb = profilesBin(bank, 28);
const recrc = (x: Uint8Array) => { new DataView(x.buffer).setUint32(8, crc32(x.subarray(12)), true); return x; };

describe('Channel Swap', () => {
  it('v2 writes each film\'s swap at entry byte 19 (0 = Off); v1 never', () => {
    const v2 = curvesBin(lb, bank, true), v1 = curvesBin(lb, bank);
    expect([0, 1, 2].map((j) => v2[32 + 20 * j + 19])).toEqual([1, 5, 0]);
    expect([0, 1, 2].map((j) => v1[32 + 20 * j + 19])).toEqual([0, 0, 0]);
  });
  it('Open… a v2 file puts the swap back, and takes it off a film whose entry has none', () => {
    const plain = (l: Look) => { const x = structuredClone(l); delete x.swap; return x; };
    const cc = structuredClone(c); cc.swap = 3;            // the file says Off for it
    const back = bankOf(plain(a), plain(b), cc);
    expect(applyCurvesBin(back, readCurvesBin(curvesBin(lb, bank, true))).matched).toBe(3);
    expect([back[0][0]!.swap, back[0][1]!.swap, back[0][2]!.swap]).toEqual([1, 5, undefined]);
  });
  it('refuses what the camera refuses: a swap above 10, a swap in a v1 file', () => {
    const v2 = curvesBin(lb, bank, true);
    const big = recrc(v2.slice()); big[32 + 19] = 11; recrc(big);
    expect(() => readCurvesBin(big)).toThrow(/Channel Swap/);
    const asV1 = v2.slice(); asV1[4] = 1;
    expect(() => readCurvesBin(asV1)).toThrow(/unused bytes/);
  });
  it('the looks file keeps 1..10 only', () => {
    expect([0, 1, 5, 10, 11, 2.5, '1'].map(parseSwap)).toEqual([undefined, 1, 5, 10, undefined, undefined, undefined]);
  });
  it('preview: output channel i is the camera\'s channel p[i], before the mix; greys stay grey', () => {
    for (let s = 1; s <= 5; s++) {
      const m = withSwap(null, s)!, p = SWAP_P[s]!;
      const out = m.map((r) => r[0] * 0.1 + r[1] * 0.5 + r[2] * 0.9);
      expect(out).toEqual(p.map((i) => [0.1, 0.5, 0.9][i]));
      m.forEach((r) => expect(r.reduce((x, y) => x + y)).toBeCloseTo(1));
    }
    expect(withSwap(null, undefined)).toBeNull();
    const mix = [[0.9, 0.1, 0], [0, 1, 0], [0, 0, 1]];
    expect(withSwap(mix, 1)).toEqual([[0.1, 0.9, 0], [1, 0, 0], [0, 0, 1]]);   // Mix x P: the swap first
  });
  it('black and white (6..10): every output channel the same grey, from w x Mix; v2 keeps it at byte 19', () => {
    for (const sw of [6, 7, 8, 9, 10]) {
      const w = SWAP_BW[sw];
      expect(w.reduce((x, y) => x + y)).toBe(256);
      const m = withSwap(null, sw)!;
      expect(m[0]).toEqual(w.map((x) => x / 256));
      expect(m[1]).toEqual(m[0]); expect(m[2]).toEqual(m[0]);
      const mx = mixMatrix([2, -3, 0, 4, -1, 0]), mb = withSwap(mx, sw)!;
      mb.forEach((r) => expect(r.reduce((x, y) => x + y)).toBeCloseTo(1));      // greys keep their brightness
      expect(mb[0][0]).toBeCloseTo((w[0] * mx[0][0] + w[1] * mx[1][0] + w[2] * mx[2][0]) / 256);   // the mix first
      expect(mb[1]).toEqual(mb[0]);
    }
    const bw = bankOf(look((l) => { l.swap = 6; }, 0), look((l) => { l.swap = 10; }, 1));
    const v2 = curvesBin(profilesBin(bw, 28), bw, true);
    expect([0, 1].map((j) => v2[32 + 20 * j + 19])).toEqual([6, 10]);
    expect([...readCurvesBin(v2).values()].map((e) => e.swap).slice(0, 2)).toEqual([6, 10]);
  });
});
