// CURVES.BIN v1 (432 bytes, firmware v0.30; docs/FORMATS.md "CURVES.BIN v1", reference card/mkcurves.py): each film's
// built-in RGB curves and colour mix, for the films of the LOOKS.BIN written with it. The camera reads
// OM3MOD/CURVES.BIN at the first half-press and gives film j entry j's values only while its LOOKS.BIN record's
// CRC-32 equals the entry's check; firmware before v0.30 never reads it.
// v2 (card grain, firmware v0.41-b6): the same with each entry's byte 18 = the film's G, its Film Grain strength, Grain
// Size and Halation Radius as the camera keeps them; older firmware refuses v2, so it is written only for fw 41.
// v2 byte 19 (Channel Swap, firmware v0.41): the film's Channel Swap 1..5 (0 = Off; 6..10 black and white need firmware with it). Firmware up to v0.41-beta9 refuses
// a file with it set, so it is nonzero only for a film that has a swap.
import { crc32 } from './format';
import { profilesBin, grainStrength, setGrainStrength, GRAIN_FROM_LEVEL, OM3, type Bank } from './om3';
import type { Look } from './pack';
import { SWAP_MAX, type RgbCurves } from './curves';

export const CURVES_LEN = 432, CURVES_COUNT = 20;
const ZERO5 = [0, 0, 0, 0, 0], ZERO6 = [0, 0, 0, 0, 0, 0];
const v7 = (x: number) => Math.max(-7, Math.min(7, x | 0));

/** A film's G byte (CURVES.BIN v2 entry byte 18; the camera's gs_wr / rz_wr): 0 when the film's grain is what its
 *  LOOKS.BIN level gives (2 / 3 / 5) at Medium and its Halation Radius is Bloom; else 0x80 | radius << 5 | size << 3 |
 *  strength (size 0 Fine, 1 Medium, 2 Coarse; strength 0 = the level's). The radius only with Halation on. */
export function grainByte(l: Look): number {
  const st = grainStrength(l), sz = (l.grain_size ?? 2) - 1, lvl = Math.max(0, Math.min(OM3.grain, l.film_grain ?? 0));
  let g = st && !(st === GRAIN_FROM_LEVEL[lvl] && sz === 1) ? 0x80 | (sz & 3) << 3 | st : 0;
  const r = l.halation ? (l.halation_radius ?? 0) & 3 : 0;
  if (r) g = (g || 0x88) | r << 5;
  return g;
}

/** CURVES.BIN for `bank` (COLOR k, look v at 5k + v, as LOOKS.BIN), checked against `looksBin` (the LOOKS.BIN written
 *  with it). `grain`: v2, with each film's Film Grain strength, Grain Size and Halation Radius (firmware v0.41-b6 and
 *  later; older firmware refuses the whole file). */
export function curvesBin(looksBin: Uint8Array, bank: Bank, grain = false): Uint8Array {
  if (looksBin.length !== 1632 || String.fromCharCode(...looksBin.subarray(0, 4)) !== 'OM3P') throw new Error('CURVES.BIN needs a v1 LOOKS.BIN');
  const out = new Uint8Array(CURVES_LEN), dv = new DataView(out.buffer);
  out.set([0x4f, 0x4d, 0x33, 0x4b]);                       // 'OM3K'
  dv.setUint16(4, grain ? 2 : 1, true); dv.setUint16(6, CURVES_LEN, true); dv.setUint16(12, CURVES_COUNT, true);
  const looks = bank.flat();
  for (let j = 0; j < CURVES_COUNT; j++) {
    const e = 32 + 20 * j, l = looks[j];
    dv.setUint32(e, crc32(looksBin.subarray(32 + 64 * j, 96 + 64 * j)), true);
    const nib = [...(l?.rgb?.r ?? ZERO5), ...(l?.rgb?.g ?? ZERO5), ...(l?.rgb?.b ?? ZERO5)].map((x) => v7(x) & 15).concat([0]);
    for (let i = 0; i < 8; i++) out[e + 4 + i] = nib[2 * i] | (nib[2 * i + 1] << 4);
    (l?.mix ?? ZERO6).forEach((x, i) => dv.setInt8(e + 12 + i, v7(x)));
    if (grain && l) out[e + 18] = grainByte(l);
    if (grain && l?.swap) out[e + 19] = l.swap;
  }
  dv.setUint32(8, crc32(out.subarray(12)), true);
  return out;
}

/** True when any look of the bank has RGB curves or a colour mix (else CURVES.BIN would be all zero values). */
export const bankHasCurves = (bank: Bank) => bank.flat().some((l) => !!l && (!!l.rgb || !!l.mix?.some((x) => x) || !!l.swap));

/** One CURVES.BIN entry's values: the film's RGB curves (5 points each) and colour mix (hue, strength for R, G, B);
 *  from a v2 file also its G byte (grainByte). */
export interface CurvesEntry { rgb: RgbCurves; mix: number[]; g?: number; swap?: number }

/** Read a CURVES.BIN v1 or v2 (as the camera checks it, docs/FORMATS.md): entries keyed by their check, the CRC-32 of
 *  the LOOKS.BIN record they were made for. Throws on a file the camera would refuse. */
export function readCurvesBin(b: Uint8Array): Map<number, CurvesEntry> {
  const bad = (why: string) => new Error(`not a CURVES.BIN the camera would take (${why})`);
  if (b.length !== CURVES_LEN) throw bad(`${b.length} bytes, not ${CURVES_LEN}`);
  if (String.fromCharCode(...b.subarray(0, 4)) !== 'OM3K') throw bad('wrong start');
  const dv = new DataView(b.buffer, b.byteOffset, b.byteLength);
  const ver = dv.getUint16(4, true);
  if ((ver !== 1 && ver !== 2) || dv.getUint16(6, true) !== CURVES_LEN || dv.getUint16(12, true) !== CURVES_COUNT) throw bad('wrong version, length or count');
  if (dv.getUint32(8, true) !== crc32(b.subarray(12))) throw bad('damaged: its check sum is wrong');
  if (b.subarray(14, 32).some((x) => x)) throw bad('unused bytes not zero');
  const out = new Map<number, CurvesEntry>();
  for (let j = 0; j < CURVES_COUNT; j++) {
    const e = 32 + 20 * j, nib: number[] = [];
    for (let i = 0; i < 8; i++) nib.push(b[e + 4 + i] & 15, b[e + 4 + i] >> 4);
    const g = b[e + 18];
    if (nib[15] || (b[e + 19] && ver === 1) || (ver === 1 && g)) throw bad(`entry ${j + 1}: unused bytes not zero`);
    if (b[e + 19] > SWAP_MAX) throw bad(`entry ${j + 1}: Channel Swap out of range`);
    if (g && (!(g & 0x80) || (g & 7) > 5 || ((g >> 3) & 3) > 2)) throw bad(`entry ${j + 1}: grain out of range`);
    const v = nib.slice(0, 15).map((x) => (x > 7 ? x - 16 : x)), mix = [...b.subarray(e + 12, e + 18)].map((x) => (x > 127 ? x - 256 : x));
    if (v.some((x) => x < -7) || mix.some((x) => x < -7 || x > 7)) throw bad(`entry ${j + 1}: a value out of range`);
    out.set(dv.getUint32(e, true), { rgb: { r: v.slice(0, 5), g: v.slice(5, 10), b: v.slice(10, 15) }, mix, ...(ver === 2 ? { g, swap: b[e + 19] } : {}) });
  }
  return out;
}

/** A v2 entry's G on a look (the camera's gs_eff / rz_eff): Film Grain strength and Grain Size while the look has
 *  grain (its level from LOOKS.BIN), and the Halation Radius. */
export function applyGrainByte(l: Look, g: number) {
  const own = !!(g & 0x80);
  if (l.film_grain) {
    const lvl = Math.min(OM3.grain, l.film_grain);
    setGrainStrength(l, own && (g & 7) >= 1 && (g & 7) <= 5 ? g & 7 : GRAIN_FROM_LEVEL[lvl]);
    const size = own ? (g >> 3) & 3 : 1;
    if (size === 0) l.grain_size = 1; else if (size === 2) l.grain_size = 3; else delete l.grain_size;
  }
  const r = own ? (g >> 5) & 3 : 0;
  if (r) l.halation_radius = r; else delete l.halation_radius;
}

/** Put a CURVES.BIN's curves and colour mix (v2: and grain, Halation Radius) back on the looks of `bank` it was made for: a look takes an entry when
 *  its LOOKS.BIN record (written as for firmware v0.28 or later, the only firmware that reads CURVES.BIN) has the
 *  entry's check, wherever it sits in the list (so a moved film keeps its values). A look that matches a flat entry
 *  ends with no curves and mix, as on the camera; a look that matches nothing (changed since, or from another set) is
 *  left as it is. Returns how many looks matched, of how many. */
export function applyCurvesBin(bank: Bank, entries: Map<number, CurvesEntry>): { matched: number; looks: number } {
  const lb = profilesBin(bank, 28);
  let matched = 0, looks = 0;
  bank.forEach((row, k) => row.forEach((l, v) => {
    if (!l) return;
    looks++;
    const r = 5 * k + v, en = entries.get(crc32(lb.subarray(32 + 64 * r, 96 + 64 * r)));
    if (!en) return;
    matched++;
    if ([...en.rgb.r, ...en.rgb.g, ...en.rgb.b].some((x) => x)) l.rgb = { r: en.rgb.r.slice(), g: en.rgb.g.slice(), b: en.rgb.b.slice() }; else delete l.rgb;
    if (en.mix.some((x) => x)) l.mix = en.mix.slice(); else delete l.mix;
    if (en.g !== undefined) applyGrainByte(l, en.g);
    if (en.swap) l.swap = en.swap; else if (en.swap !== undefined) delete l.swap;
  }));
  return { matched, looks };
}
