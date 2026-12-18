// What a look does to colours and greys on the OM-3, from measurements, for the preset exports (presetexport.ts,
// lrprofile.ts, rapidraw.ts) and the OM-3 preview (preview.ts). The numbers are in data/measured_colour.json (camera
// photos and Lightroom exports of colour charts; the file's note says what makes it).
//
// The camera's rule: each of the 12 colours has an area on the Cb / Cr angle circle. Its effect is 0 at the ends of the
// area, full at its peak, straight lines between. Overlapping colours add up.
import measured from './data/measured_colour.json';
import { CHANNELS, mixIsFlat, mixMatrix, withSwap } from './curves';
import type { Look } from './pack';
import { OM3_CAL, hueStepsNow, om3ContrastCurve, type HueSteps } from './preview';
import { bendSplit } from './split';
import { previewToneLut } from './tone';

export type Rgb = [number, number, number];
const CAM = measured.camera, LR = measured.lightroom;
const STEP0 = 5;                                       // the step tables run -5..+5
const clamp = (x: number, lo: number, hi: number) => (x < lo ? lo : x > hi ? hi : x);
const clamp01 = (x: number) => clamp(x, 0, 1);
const mod360 = (x: number) => ((x % 360) + 360) % 360;
export const turn = (from: number, to: number) => mod360(to - from + 180) - 180;

const dec = (x: number) => (x <= 0.04045 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4));
const lumaOf = ([r, g, b]: Rgb) => 0.299 * r + 0.587 * g + 0.114 * b;
const cbcr = ([r, g, b]: Rgb) => [-0.168736 * r - 0.331264 * g + 0.5 * b, 0.5 * r - 0.418688 * g - 0.081312 * b];
const toRgb = (y: number, cb: number, cr: number): Rgb => [y + 1.402 * cr, y - 0.344136 * cb - 0.714136 * cr, y + 1.772 * cb];
export const angleOf = (c: Rgb) => { const [cb, cr] = cbcr(c); return mod360((Math.atan2(cr, cb) * 180) / Math.PI); };
export const chromaOf = (c: Rgb) => Math.hypot(...cbcr(c));
export const lstar = (c: Rgb) => {
  const y = 0.2126 * dec(c[0]) + 0.7152 * dec(c[1]) + 0.0722 * dec(c[2]);
  return y > 0.008856 ? 116 * Math.cbrt(y) - 16 : 903.3 * y;
};

/** Colour s's share of its effect at a Cb / Cr angle: 1 at its peak, 0 outside its area. */
function areaWeight(s: number, angle: number): number {
  const at = mod360(angle - CAM.from[s]), len = CAM.length[s], peak = mod360(CAM.peak[s] - CAM.from[s]);
  return at >= len ? 0 : at < peak ? at / peak : (len - at) / (len - peak);
}
/** Colour s's Hue / Saturation / Light effect at its peak. */
function peakEffect(look: Look, s: number, steps: HueSteps): { hue: number; sat: number; light: number } {
  const row = (v: number) => clamp(Math.round(v), -STEP0, STEP0) + STEP0;
  return { hue: (steps === 'flat' ? CAM.step.hueFlat : CAM.step.hue)[row(look.hue[s])][s], sat: CAM.step.sat[row(look.sat[s])][s], light: CAM.step.light[row(look.light[s])] };
}
/** What the 12 colours' Hue / Saturation / Light do at a Cb / Cr angle: the turn in degrees, the chroma's change (0.2 =
 *  20 % more) and the change of Y per chroma. */
function sliders12(look: Look, angle: number, steps: HueSteps = hueStepsNow()): { hue: number; sat: number; light: number } {
  const out = { hue: 0, sat: 0, light: 0 };
  for (let s = 0; s < 12; s++) {
    const w = areaWeight(s, angle);
    if (!w) continue;
    const e = peakEffect(look, s, steps);
    out.hue += w * e.hue; out.sat += w * e.sat; out.light += w * e.light;
  }
  return out;
}
/** The share of the Hue turn a colour of chroma ch gets: the camera turns a pale colour less, in proportion to its chroma. */
export const hueShare = (ch: number) => Math.min(1, ch / CAM.hueFull);
/** Each colour's weight in each of `bins` angles round the circle (12 x bins). It never changes, so it is kept. */
const areaTables = new Map<number, Float64Array[]>();
function areasOf(bins: number): Float64Array[] {
  let areas = areaTables.get(bins);
  if (!areas) {
    areas = Array.from({ length: 12 }, (_, s) => new Float64Array(bins).map((_, b) => areaWeight(s, ((b + 0.5) * 360) / bins)));
    areaTables.set(bins, areas);
  }
  return areas;
}
/** sliders12 for `bins` angles round the circle: the chroma's factor, the turn in radians (of a colour strong enough for
 *  all of it, see hueShare), the change of Y per chroma. */
export function sliderBins(look: Look, bins: number, steps: HueSteps = hueStepsNow()): { satMul: Float32Array; shift: Float32Array; light: Float32Array } {
  const areas = areasOf(bins), hue = new Float64Array(bins), sat = new Float64Array(bins), lum = new Float64Array(bins);
  for (let s = 0; s < 12; s++) {
    const e = peakEffect(look, s, steps), w = areas[s];
    if (!e.hue && !e.sat && !e.light) continue;
    for (let b = 0; b < bins; b++) { hue[b] += w[b] * e.hue; sat[b] += w[b] * e.sat; lum[b] += w[b] * e.light; }
  }
  const satMul = new Float32Array(bins), shift = new Float32Array(bins), light = new Float32Array(bins);
  for (let b = 0; b < bins; b++) { satMul[b] = Math.max(0, 1 + sat[b]); shift[b] = (hue[b] * Math.PI) / 180; light[b] = lum[b]; }
  return { satMul, shift, light };
}
/** The camera's Cb and Cr stop at half the range: a strong colour keeps its Y and loses colour there. */
export const CHROMA_MAX = 0.5;
const limit = (x: number) => clamp(x, -CHROMA_MAX, CHROMA_MAX);
/** The camera's colour engine on luma y and chroma cb, cr: Hue and Saturation keep y. */
function engine(look: Look, y: number, cb: number, cr: number): Rgb {
  const ch = Math.hypot(cb, cr);
  if (ch < 1e-6) return [y, y, y];
  const at = Math.atan2(cr, cb), d = sliders12(look, mod360((at * 180) / Math.PI)), a = at + (d.hue * hueShare(ch) * Math.PI) / 180, c = ch * Math.max(0, 1 + d.sat);
  return toRgb(y + d.light * ch, limit(c * Math.cos(a)), limit(c * Math.sin(a)));
}

/** JPEG value to the light before the camera's tone curve, and back (it is far from sRGB's curve in the highlights). */
const CURVE = CAM.light.curve, SEGMENTS = CURVE.length - 1;
export function toLight(v: number): number {
  const x = clamp01(v) * SEGMENTS, i = Math.min(SEGMENTS - 1, Math.floor(x));
  return CURVE[i] + (CURVE[i + 1] - CURVE[i]) * (x - i);
}
export function fromLight(l: number): number {
  const x = clamp01(l);
  let lo = 0, hi = SEGMENTS;
  while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (CURVE[mid] <= x) lo = mid; else hi = mid; }
  return (lo + (x - CURVE[lo]) / (CURVE[hi] - CURVE[lo])) / SEGMENTS;
}
const mul = (a: number[][], b: number[][]) => a.map((r) => [0, 1, 2].map((c) => r[0] * b[0][c] + r[1] * b[1][c] + r[2] * b[2][c]));
function inverse(m: number[][]): number[][] {
  const co = (r: number, c: number) => m[(r + 1) % 3][(c + 1) % 3] * m[(r + 2) % 3][(c + 2) % 3] - m[(r + 1) % 3][(c + 2) % 3] * m[(r + 2) % 3][(c + 1) % 3];
  const det = [0, 1, 2].reduce((t, c) => t + m[0][c] * co(0, c), 0);
  return [0, 1, 2].map((r) => [0, 1, 2].map((c) => co(c, r) / det));
}
const FROM_SENSOR = CAM.light.matrix, TO_SENSOR = inverse(FROM_SENSOR);

/** The look's colour mix and Channel Swap (3 x 3 in light), or null. */
const matrixOf = (look: Look) => withSwap(mixIsFlat(look.mix) ? null : mixMatrix(look.mix!), look.swap);
/** The WB shift as a 3 x 3 in light: the camera changes the sensor's red and blue, before its colour matrix. */
function wbMatrix(look: Look): number[][] | null {
  const ab = look.wb?.a_b ?? 0, gm = look.wb?.g_m ?? 0, step = CAM.light.wbStep;
  if (!ab && !gm) return null;
  return mul(FROM_SENSOR.map(([r, g, b]) => [r * (1 + step * (ab - gm)), g, b * (1 - step * (ab + gm))]), TO_SENSOR);
}
/** The look's WB shift, colour mix and Channel Swap as one 3 x 3 in light, or null. */
export function lightMatrix(look: Look): number[][] | null {
  const wb = wbMatrix(look), mix = matrixOf(look);
  return wb && mix ? mul(mix, wb) : mix ?? wb;
}
/** A 3 x 3 in light; clipped to 0..1 as the camera. */
function develop(c: Rgb, m: number[][] | null): Rgb {
  if (!m) return c;
  const [r, g, b] = c.map(toLight);
  return m.map((x) => fromLight(x[0] * r + x[1] * g + x[2] * b)) as Rgb;
}

/** One colour after the look's colour mix, Channel Swap and 12 colours (no tone, no tints). Not clipped. */
export function mixAndHsl(look: Look, c: Rgb): Rgb {
  const a = develop(c, matrixOf(look));
  return engine(look, lumaOf(a), ...(cbcr(a) as [number, number]));
}

/** Colours (n x 3 values, 0..1) as the camera's JPEG has them with this look, from the JPEG without one: WB shift, Color
 *  Mix and Channel Swap, split toning and RGB curves, tone and contrast, the 12 colours, in the camera's order (the
 *  order that fits four films' JPEGs best). Not in it: the film's WB mode, grain, Sharp, Glow / Clarity, Halation, Shading, Border. */
export function renderColours(look: Look, colours: Float32Array): Float32Array {
  const out = new Float32Array(colours.length), m = lightMatrix(look), tone = toneCurve(look), n = colours.length / 3;
  for (let i = 0; i < out.length; i += 3) {
    develop([colours[i], colours[i + 1], colours[i + 2]], m).forEach((v, c) => { out[i + c] = v; });
  }
  if (look.split || look.rgb) bendSplit(out, n, look.split, OM3_CAL.split, look.tone_balance ?? 0, look.rgb);
  for (let i = 0; i < out.length; i += 3) {
    const a: Rgb = [out[i], out[i + 1], out[i + 2]], [cb, cr] = cbcr(a);
    engine(look, tone(lumaOf(a)), cb, cr).forEach((v, c) => { out[i + c] = clamp01(v); });
  }
  return out;
}

// ---------------------------------------------------------------- tone and tints as curves (display values 0..1)
/** Contrast and tone: the camera bends the luminance. */
export function toneCurve(look: Look): (y: number) => number {
  const con = look.advice.contrast ?? 0, t = look.tone;
  if (!con && !t.highlights && !t.shadows && !t.midtones && !t.blacks && !t.whites) return (y) => y;
  const N = 1024, lut = previewToneLut(t, N, con ? om3ContrastCurve(con) : undefined);
  return (y) => lut[Math.round(clamp01(y) * N)];
}
/** Where the exported curves have their points, 0..255: closer in the shadows and highlights, where tone bends most. */
export const CURVE_X = [0, 16, 32, 48, 64, 96, 128, 160, 176, 192, 208, 224, 240, 255];
const px = (v: number) => Math.round(clamp01(v) * 255);

/** The red, green and blue curves, applied after the tone curve, that give every grey the camera's colour: split toning
 *  and RGB curves (the camera bends the same three curves) and, with wb, the WB shift. Null for a channel left alone. */
export function tintCurves(look: Look, wb: boolean): Record<'r' | 'g' | 'b', [number, number][] | null> {
  const tone = toneCurve(look), noHsl = new Array<number>(12).fill(0);
  const grey = renderColours({ ...look, hue: noHsl, sat: noHsl, light: noHsl, wb: wb ? look.wb : null },
    Float32Array.from(CURVE_X.flatMap((v) => [v / 255, v / 255, v / 255])));
  return Object.fromEntries(CHANNELS.map((ch, c) => {
    const pts: [number, number][] = [];
    CURVE_X.forEach((x, i) => { const at = px(tone(x / 255)); if (pts.length && at <= pts[pts.length - 1][0]) pts.pop(); pts.push([at, px(grey[3 * i + c])]); });
    return [ch, pts.every(([x, y]) => Math.abs(x - y) <= 1) ? null : pts];
  })) as Record<'r' | 'g' | 'b', [number, number][] | null>;
}

// ---------------------------------------------------------------- Lightroom's 24 HSL sliders
const AXES = ['hue', 'sat', 'lum'] as const;
const CHROMA = 40;                                     // L*a*b* chroma of a typical colour: makes the axes one colour difference
const ONE = { hue: (CHROMA * Math.PI) / 180, sat: CHROMA, lum: 1 };
const SLIDER_COST = 0.002;                             // keeps a slider that hardly helps near 0
const GRID = Array.from({ length: 120 }, (_, i) => 3 * i);
const KNOTS = LR.values, BANDS = LR.sliders.hue.length;
const CHART: { s: number; v: number } = { s: 0.75, v: 0.85 };   // the measured chart's colours
/** Colours of HSV saturation s at the chart's value, one per GRID angle. */
function coloursAt(s: number): Rgb[] {
  const all = Array.from({ length: 720 }, (_, i) => {
    const f = (n: number) => { const k = (n + i / 120) % 6; return CHART.v - CHART.v * s * Math.max(0, Math.min(k, 4 - k, 1)); };
    return [f(5), f(3), f(1)] as Rgb;
  });
  return GRID.map((g) => all.reduce((best, c) => (Math.abs(turn(angleOf(c), g)) < Math.abs(turn(angleOf(best), g)) ? c : best)));
}
/** The four-saturation chart's rows (lightroom.strength was measured on them): the solver matches all four. */
const LEVELS = [0.25, 0.5, CHART.s, 1].map(coloursAt);
/** The share of a Lightroom slider's change a colour of chroma ch gets, 1 at the chart's colours (measured; straight lines
 *  between the chart's four strengths, the ends kept beyond them). */
function lrShare(axis: (typeof AXES)[number], ch: number): number {
  const xs = LR.strength.chroma, ys = LR.strength[axis], j = xs.findIndex((x) => x > ch);
  if (j <= 0) return ys[j < 0 ? ys.length - 1 : 0];
  return ys[j - 1] + ((ys[j] - ys[j - 1]) * (ch - xs[j - 1])) / (xs[j] - xs[j - 1]);
}
/** A chart column (change per chart colour) on GRID. */
function onGrid(col: number[]): number[] {
  const a = LR.angle, n = a.length;
  return GRID.map((g) => {
    const j = a.findIndex((x) => x > g), i1 = j < 0 ? 0 : j, i0 = (i1 + n - 1) % n;
    const f = mod360(g - a[i0]) / mod360(a[i1] - a[i0]);
    return col[i0] * (1 - f) + col[i1] * f;
  });
}
interface Slider { knots: Float64Array[]; norm: Float64Array }   // its effect at each measured value; its square at -100..100
let sliders: Slider[] | undefined, levelSliders: Slider[] | undefined;
const spot = (v: number) => { const x = (v + 100) / 20, i = Math.min(KNOTS.length - 2, Math.floor(x)); return [i, x - i]; };
const dot = (p: Float64Array, q: Float64Array) => p.reduce((t, x, i) => t + x * q[i], 0);
function slider(knots: Float64Array[]): Slider {
  const norm = Float64Array.from({ length: 201 }, (_, i) => {
    const [k, f] = spot(i - 100), p = knots[k], q = knots[k + 1];
    return (1 - f) ** 2 * dot(p, p) + 2 * f * (1 - f) * dot(p, q) + f * f * dot(q, q);
  });
  return { knots, norm };
}
/** Each slider's effect on the chart's colours: AXES x GRID, in colour-difference units. */
function sliderTable(): Slider[] {
  return (sliders ??= AXES.flatMap((axis) => LR.sliders[axis].map((table) =>
    slider(KNOTS.map((_, k) => Float64Array.from(AXES.flatMap((y) => onGrid(table[y][k]).map((x) => x * ONE[y]))))))));
}
/** The same on all four LEVELS: LEVELS x AXES x GRID. */
function levelTable(): Slider[] {
  const share = LEVELS.flatMap((cs) => AXES.flatMap((y) => cs.map((c) => lrShare(y, chromaOf(c)))));
  const at = (i: number) => i % (AXES.length * GRID.length);     // the chart's point for a level's point
  return (levelSliders ??= sliderTable().map((s) => slider(s.knots.map((k) => Float64Array.from(share, (f, i) => k[at(i)] * f)))));
}

export interface LrHsl { hue: number[]; sat: number[]; lum: number[] }
/** Lightroom's 8 x 3 HSL sliders closest to the look's colours, all set together (a slider also moves the other two axes),
 *  and the colour difference (RMS over the hue circle and the four LEVELS) without and with them. */
export function lightroomHsl(look: Look): { hsl: LrHsl; before: number; after: number } {
  const change = LEVELS.map((cs) => cs.map((c) => { const o = mixAndHsl(look, c); return { hue: chromaOf(o) > 1e-3 ? turn(angleOf(c), angleOf(o)) : 0, sat: chromaOf(o) / chromaOf(c) - 1, lum: lstar(o) - lstar(c) }; }));
  const left = Float64Array.from(change.flatMap((row) => AXES.flatMap((y) => row.map((d) => d[y] * ONE[y]))));   // target minus the sliders so far
  const points = LEVELS.length * GRID.length, rms = () => Math.sqrt(left.reduce((t, x) => t + x * x, 0) / points);
  const before = rms(), table = levelTable(), value = new Array<number>(table.length).fill(0);
  const add = (s: Slider, v: number, sign: number) => {
    const [k, f] = spot(v), p = s.knots[k], q = s.knots[k + 1];
    for (let i = 0; i < left.length; i++) left[i] += sign * (p[i] * (1 - f) + q[i] * f);
  };
  for (let round = 0, moved = true; moved && round < 1000; round++) {
    moved = false;
    table.forEach((s, n) => {
      add(s, value[n], 1);
      const d = s.knots.map((k) => k.reduce((t, x, i) => t + x * left[i], 0));
      let best = 0, low = Infinity;
      for (let v = -100; v <= 100; v++) {
        const [k, f] = spot(v), e = s.norm[v + 100] - 2 * (d[k] * (1 - f) + d[k + 1] * f) + SLIDER_COST * points * (v / 100) ** 2;
        if (e < low - 1e-9) { low = e; best = v; }
      }
      add(s, best, -1);
      if (best !== value[n]) { value[n] = best; moved = true; }
    });
  }
  const part = (i: number) => value.slice(i * BANDS, (i + 1) * BANDS);
  return { hsl: { hue: part(0), sat: part(1), lum: part(2) }, before, after: rms() };
}

/** What Lightroom's 8 x 3 HSL sliders do to one colour (measured on the chart's 12 colours; straight lines between its hues and
 *  values), scaled by the colour's chroma (lrShare). */
export function lightroomSliders(hsl: LrHsl): (c: Rgb) => Rgb {
  const sum = new Float64Array(AXES.length * GRID.length);
  AXES.forEach((axis, a) => hsl[axis].forEach((v, band) => {
    if (!v) return;
    const [k, f] = spot(clamp(v, -100, 100)), { knots } = sliderTable()[a * BANDS + band];
    for (let i = 0; i < sum.length; i++) sum[i] += knots[k][i] * (1 - f) + knots[k + 1][i] * f;
  }));
  if (sum.every((x) => !x)) return (c) => c;
  const at = (axis: number, deg: number) => {
    const x = deg / 3, i = Math.floor(x) % GRID.length, f = x - Math.floor(x), o = axis * GRID.length;
    return (sum[o + i] * (1 - f) + sum[o + ((i + 1) % GRID.length)] * f) / ONE[AXES[axis]];
  };
  return (c) => {
    const ch = chromaOf(c);
    if (ch < 1e-4) return c;
    const deg = angleOf(c), to = ((deg + at(0, deg) * lrShare('hue', ch)) * Math.PI) / 180, chroma = ch * Math.max(0, 1 + at(1, deg) * lrShare('sat', ch));
    const cb = chroma * Math.cos(to), cr = chroma * Math.sin(to), want = lstar(c) + at(2, deg) * lrShare('lum', ch);
    let lo = 0, hi = 1;
    for (let i = 0; i < 12; i++) { const y = (lo + hi) / 2; if (lstar(toRgb(y, cb, cr).map(clamp01) as Rgb) < want) lo = y; else hi = y; }
    return toRgb((lo + hi) / 2, cb, cr).map(clamp01) as Rgb;
  };
}
