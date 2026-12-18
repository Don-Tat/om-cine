// Make an OM-3 film from someone's own colour grade: a .cube LUT, a Lightroom preset (.xmp or .lrtemplate) or a
// Capture One style (.costyle).
// Nothing here copies the grade: it is run on a fixed set of test colours (greys, skin, sky, foliage and a ring of
// hues at several strengths), and the camera's own settings that come closest are searched for, using the Control
// Panel's preview, which is fitted to the OM-3 (research/film-grading/). The result is an approximation: the camera
// has 12 colour sectors, a luminance tone curve, a WB shift and split toning, and a LUT can do much more.
// The user's file stays in the browser; it is never stored or uploaded.
import { lightroomSliders } from './camcolour';
import { toAdobeStandard } from './lrprofile';
import { fromExtras } from './presetexport';
import { renderLook } from './preview';
import { zeroTone, type Look } from './pack';
import { OM3, setGrainStrength } from './om3';
import { CURVE_MAX, MIX_MAX, MIX_N } from './curves';

export type RGB = [number, number, number];
export type Transform = (c: RGB) => RGB;

// ---------------------------------------------------------------- colour helpers
const clamp01 = (x: number) => (x < 0 ? 0 : x > 1 ? 1 : x);
const dec = (x: number) => (x <= 0.04045 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4));
const enc = (x: number) => (x <= 0.0031308 ? 12.92 * x : 1.055 * Math.pow(Math.max(0, x), 1 / 2.4) - 0.055);
const luma = (c: RGB) => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];

export function hsvToRgb(h: number, s: number, v: number): RGB {
  h = ((h % 360) + 360) % 360;
  const f = (n: number) => { const k = (n + h / 60) % 6; return v - v * s * Math.max(0, Math.min(k, 4 - k, 1)); };
  return [f(5), f(3), f(1)];
}
export function rgbToHsv(c: RGB): [number, number, number] {
  const [r, g, b] = c, mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
  let h = 0;
  if (d > 1e-9) h = mx === r ? 60 * (((g - b) / d) % 6) : mx === g ? 60 * ((b - r) / d + 2) : 60 * ((r - g) / d + 4);
  return [(h + 360) % 360, mx > 1e-9 ? d / mx : 0, mx];
}
/** sRGB (0..1) -> CIE Lab (D65). */
export const lab = (c: RGB): RGB => labOfLight(dec(c[0]), dec(c[1]), dec(c[2]));
/** CIE L*a*b* of linear light. */
function labOfLight(r: number, g: number, b: number): RGB {
  const X = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047, Y = 0.2126 * r + 0.7152 * g + 0.0722 * b, Z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883;
  const f = (t: number) => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116);
  return [116 * f(Y) - 16, 500 * (f(X) - f(Y)), 200 * (f(Y) - f(Z))];
}

// ---------------------------------------------------------------- .cube
export interface Cube { title: string; size: number; dim: 1 | 3; min: RGB; max: RGB; data: Float32Array }

/** Parse a .cube file (Adobe / Resolve: 3D or 1D, DOMAIN_MIN / DOMAIN_MAX, red changing fastest). */
export function parseCube(text: string): Cube {
  let title = '', size = 0, dim: 1 | 3 = 3;
  let min: RGB = [0, 0, 0], max: RGB = [1, 1, 1];
  const vals: number[] = [];
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trim();
    if (!line || line.startsWith('#')) continue;
    const m = /^([A-Z_0-9]+)\s+(.*)$/.exec(line);
    if (m && !/^[-+\d.]/.test(line)) {
      const [, key, rest] = m;
      if (key === 'TITLE') title = rest.replace(/^"|"$/g, '');
      else if (key === 'LUT_3D_SIZE') { size = parseInt(rest, 10); dim = 3; }
      else if (key === 'LUT_1D_SIZE') { size = parseInt(rest, 10); dim = 1; }
      else if (key === 'DOMAIN_MIN') min = rest.split(/\s+/).map(Number) as RGB;
      else if (key === 'DOMAIN_MAX') max = rest.split(/\s+/).map(Number) as RGB;
      continue;                                   // LUT_3D_INPUT_RANGE and other keywords: ignored
    }
    const p = line.split(/\s+/).map(Number);
    if (p.length >= 3 && p.slice(0, 3).every(Number.isFinite)) vals.push(p[0], p[1], p[2]);
  }
  if (!size || size < 2 || size > 256) throw new Error('This .cube file has no LUT_3D_SIZE (or LUT_1D_SIZE).');
  const need = (dim === 3 ? size ** 3 : size) * 3;
  if (vals.length < need) throw new Error(`This .cube file is incomplete (${vals.length / 3} of ${need / 3} entries).`);
  return { title, size, dim, min, max, data: Float32Array.from(vals.slice(0, need)) };
}

/** Apply a parsed .cube to one colour (trilinear; 1D per channel). */
export function cubeApply(cb: Cube, c: RGB): RGB {
  const N = cb.size - 1;
  const t = c.map((v, i) => clamp01((v - cb.min[i]) / ((cb.max[i] - cb.min[i]) || 1)) * N);
  if (cb.dim === 1) {
    return t.map((x, ch) => { const a = Math.min(N - 1, Math.floor(x)), f = x - a; return cb.data[a * 3 + ch] * (1 - f) + cb.data[(a + 1) * 3 + ch] * f; }) as RGB;
  }
  const [x, y, z] = t, x0 = Math.min(N - 1, Math.floor(x)), y0 = Math.min(N - 1, Math.floor(y)), z0 = Math.min(N - 1, Math.floor(z));
  const fx = x - x0, fy = y - y0, fz = z - z0, S = cb.size;
  const at = (i: number, j: number, k: number, ch: number) => cb.data[((k * S + j) * S + i) * 3 + ch];
  const out: RGB = [0, 0, 0];
  for (let ch = 0; ch < 3; ch++) {
    const c00 = at(x0, y0, z0, ch) * (1 - fx) + at(x0 + 1, y0, z0, ch) * fx;
    const c10 = at(x0, y0 + 1, z0, ch) * (1 - fx) + at(x0 + 1, y0 + 1, z0, ch) * fx;
    const c01 = at(x0, y0, z0 + 1, ch) * (1 - fx) + at(x0 + 1, y0, z0 + 1, ch) * fx;
    const c11 = at(x0, y0 + 1, z0 + 1, ch) * (1 - fx) + at(x0 + 1, y0 + 1, z0 + 1, ch) * fx;
    out[ch] = clamp01((c00 * (1 - fy) + c10 * fy) * (1 - fz) + (c01 * (1 - fy) + c11 * fy) * fz);
  }
  return out;
}

/** True when a LUT looks made for Log video (flat footage in, normal video out): it says so in its name, or it
 *  stretches a normal photo's greys and colours far too much. */
export function looksLikeLog(name: string, tf: Transform): boolean {
  if (/(^|[^a-z])(s-?log|v-?log|log-?c|c-?log|f-?log|n-?log|d-?log|om-?log|log3?g?10|slog|vlog|logc|clog|flog|nlog|hlg|log)([^a-z]|$)|rec\.?\s?709|to\s?709|log2|log_to/i.test(name)) return true;
  const g1 = luma(tf([0.35, 0.35, 0.35])), g2 = luma(tf([0.6, 0.6, 0.6]));
  const slope = (g2 - g1) / 0.25;
  let gain = 0, n = 0;
  for (let h = 0; h < 360; h += 30) { const a = hsvToRgb(h, 0.3, 0.6), b = tf(a); gain += rgbToHsv(b)[1] / 0.3; n++; }
  return slope > 1.9 && gain / n > 1.7;
}

// ---------------------------------------------------------------- Lightroom presets
export interface LrPreset { name: string; s: Record<string, number>; curves: Record<string, [number, number][]>; strings: Record<string, string>; table?: LrTable;
  /** The name of the profile it uses (crs:Look), '' for none. */
  look?: string }

/** A colour table (crs:RGBTable) of a creative profile or a preset with one: most film presets (RNI, VSCO and the
 *  like) keep their colours there, not in the sliders. `v` holds each point's R, G, B (0..65535), blue the fastest;
 *  the table works on colours in its own `primaries` (0 sRGB, 1 Adobe RGB, 2 ProPhoto, 3 Display P3, 4 Rec. 2020) and
 *  `gamma` (0 linear, 1 sRGB, 2 1.8, 3 2.2); `amount` is the preset's Amount (1 = 100 %). */
export interface LrTable { dims: number; div: number; v: Uint16Array; primaries: number; gamma: number; amount: number }

/** Adobe's text encoding of a table (the DNG SDK's dng_big_table): base 85, least significant digit first, of a
 *  little-endian uint32 (the unpacked size) and a zlib stream. */
const B85 = '0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ.-:+=^!/*?`\'|()[]{}@%$#';
export function decodeAdobeB85(s: string): Uint8Array {
  const idx = new Int16Array(128).fill(-1);
  for (let i = 0; i < 85; i++) idx[B85.charCodeAt(i)] = i;
  const ch: number[] = [];
  for (let i = 0; i < s.length; i++) { const c = s.charCodeAt(i); if (c < 128 && idx[c] >= 0) ch.push(idx[c]); }
  const out = new Uint8Array(Math.floor(ch.length / 5) * 4 + Math.max(0, (ch.length % 5) - 1));
  let o = 0;
  for (let i = 0; i < ch.length; i += 5) {
    let x = 0;
    for (let j = Math.min(4, ch.length - i - 1); j >= 0; j--) x = x * 85 + ch[i + j];
    for (let k = 0; k < Math.min(4, ch.length - i - 1) && o < out.length; k++) out[o++] = Math.floor(x / 256 ** k) % 256;
  }
  return out;
}
async function inflateZ(z: Uint8Array): Promise<Uint8Array> {
  const s = new Blob([z as BlobPart]).stream().pipeThrough(new DecompressionStream('deflate'));
  return new Uint8Array(await new Response(s).arrayBuffer());
}

/** The colour table a preset carries (crs:RGBTable="id" with crs:Table_id="…"), or null when it has none. A preset
 *  that only names a profile kept in another file (RNI's presets: crs:Stubbed) has none: see `lightroomProfileName`. */
export async function lightroomTable(text: string): Promise<LrTable | null> {
  const id = /crs:RGBTable="([0-9A-Fa-f]+)"/.exec(text)?.[1];
  if (!id) return null;
  const enc = new RegExp(`crs:Table_${id}="([^"]*)"`).exec(text)?.[1];
  if (!enc) throw new Error('its colour table is missing');
  const raw = decodeAdobeB85(enc);
  if (raw.length < 8) throw new Error('its colour table is damaged');
  const size = raw[0] | raw[1] << 8 | raw[2] << 16 | raw[3] << 24;
  const b = await inflateZ(raw.subarray(4)).catch(() => { throw new Error('its colour table is damaged'); });
  if (b.length !== size || b.length < 16) throw new Error('its colour table is damaged');
  const dv = new DataView(b.buffer, b.byteOffset, b.byteLength), u = (o: number) => dv.getUint32(o, true);
  const dims = u(8), div = u(12);
  if (u(0) !== 1 || (dims !== 1 && dims !== 3) || div < 2 || div > 64) throw new Error('its colour table is of a kind LookLab can\'t read');
  const n = (dims === 3 ? div ** 3 : div) * 3, end = 16 + 2 * n;
  if (b.length < end) throw new Error('its colour table is damaged');
  const v = new Uint16Array(n);
  for (let i = 0; i < n; i++) {                                   // stored as the difference from the identity
    const p = Math.floor(i / 3), c = i % 3;
    const k = dims === 3 ? [Math.floor(p / (div * div)), Math.floor(p / div) % div, p % div][c] : p;
    v[i] = (Math.round((k * 65535) / (div - 1)) + dv.getUint16(16 + 2 * i, true)) & 0xffff;
  }
  const primaries = b.length >= end + 4 ? u(end) : 0, gamma = b.length >= end + 8 ? u(end + 4) : 1;
  const look = /<crs:Look>([\s\S]*?)<\/crs:Look>/.exec(text)?.[1] ?? '';
  const am = Number(/crs:Amount="([^"]*)"/.exec(look)?.[1] ?? 1);
  return { dims, div, v, primaries: primaries <= 4 ? primaries : 0, gamma: gamma <= 3 ? gamma : 1, amount: Number.isFinite(am) ? am : 1 };
}
/** The name of the profile a preset uses but doesn't carry (a crs:Look without a colour table that isn't one of
 *  Adobe's own), else ''. */
export function lightroomProfileName(text: string): string {
  if (/crs:RGBTable="/.test(text)) return '';
  const look = /<crs:Look>([\s\S]*?)<\/crs:Look>/.exec(text)?.[1];
  const name = look ? /crs:Name="([^"]*)"/.exec(look)?.[1] ?? '' : '';
  return name && !/^(Adobe|Camera) /.test(name) ? name : '';
}

// linear sRGB to the table's primaries (through XYZ, D65; ProPhoto with a Bradford step to D50)
type M3 = number[][];
const mul = (a: M3, b: M3): M3 => a.map((r) => [0, 1, 2].map((j) => r[0] * b[0][j] + r[1] * b[1][j] + r[2] * b[2][j]));
const inv3 = (m: M3): M3 => {
  const [a, b, c] = m[0], [d, e, f] = m[1], [g, h, i] = m[2], A = e * i - f * h, B = f * g - d * i, C = d * h - e * g, det = a * A + b * B + c * C;
  return [[A / det, (c * h - b * i) / det, (b * f - c * e) / det], [B / det, (a * i - c * g) / det, (c * d - a * f) / det], [C / det, (b * g - a * h) / det, (a * e - b * d) / det]];
};
const TO_XYZ: M3[] = [
  [[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]],
  [[0.5767309, 0.1855540, 0.1881852], [0.2973769, 0.6273491, 0.0752741], [0.0270343, 0.0706872, 0.9911085]],
  [[0.7976749, 0.1351917, 0.0313534], [0.2880402, 0.7118741, 0.0000857], [0, 0, 0.8252100]],
  [[0.4865709, 0.2656677, 0.1982173], [0.2289746, 0.6917385, 0.0792869], [0, 0.0451134, 1.0439444]],
  [[0.6369580, 0.1446169, 0.1688810], [0.2627002, 0.6779981, 0.0593017], [0, 0.0280727, 1.0609851]],
];
const D65_D50: M3 = [[1.0478112, 0.0228866, -0.0501270], [0.0295424, 0.9904844, -0.0170491], [-0.0092345, 0.0150436, 0.7521316]];
const srgbTo = (p: number): M3 => (p === 0 ? [[1, 0, 0], [0, 1, 0], [0, 0, 1]] : mul(inv3(TO_XYZ[p]), p === 2 ? mul(D65_D50, TO_XYZ[0]) : TO_XYZ[0]));
const apply3 = (m: M3, c: RGB): RGB => [0, 1, 2].map((i) => m[i][0] * c[0] + m[i][1] * c[1] + m[i][2] * c[2]) as RGB;
const GAMMA_ENC = [(x: number) => x, enc, (x: number) => Math.pow(Math.max(0, x), 1 / 1.8), (x: number) => Math.pow(Math.max(0, x), 1 / 2.2)];
const GAMMA_DEC = [(x: number) => x, dec, (x: number) => Math.pow(Math.max(0, x), 1.8), (x: number) => Math.pow(Math.max(0, x), 2.2)];

/** A preset's colour table as a transform on an sRGB colour (trilinear, as Camera Raw; Amount mixes it with the
 *  colour as it was). */
export function lrTableTransform(t: LrTable): Transform {
  const fwd = srgbTo(t.primaries), back = inv3(fwd), ge = GAMMA_ENC[t.gamma], gd = GAMMA_DEC[t.gamma], n = t.div - 1, D = t.div, v = t.v;
  const at = (r: number, g: number, b: number, c: number) => v[((r * D + g) * D + b) * 3 + c] / 65535;
  return (c: RGB): RGB => {
    const sp = t.primaries === 0 && t.gamma === 1;
    const x: RGB = sp ? c : apply3(fwd, [dec(c[0]), dec(c[1]), dec(c[2])]).map((y) => clamp01(ge(clamp01(y)))) as RGB;
    let y: RGB;
    if (t.dims === 1) {
      y = [0, 1, 2].map((ch) => { const f = clamp01(x[ch]) * n, i = Math.min(n - 1, Math.floor(f)), w = f - i; return (v[i * 3 + ch] * (1 - w) + v[(i + 1) * 3 + ch] * w) / 65535; }) as RGB;
    } else {
      const f = x.map((q) => clamp01(q) * n), i0 = f.map((q) => Math.min(n - 1, Math.floor(q))), w = f.map((q, k) => q - i0[k]);
      y = [0, 0, 0];
      for (let ch = 0; ch < 3; ch++) {
        let s = 0;
        for (let k = 0; k < 8; k++) {
          const dr = k >> 2, dg = (k >> 1) & 1, db = k & 1;
          s += at(i0[0] + dr, i0[1] + dg, i0[2] + db, ch) * (dr ? w[0] : 1 - w[0]) * (dg ? w[1] : 1 - w[1]) * (db ? w[2] : 1 - w[2]);
        }
        y[ch] = s;
      }
    }
    const a = t.amount;
    const m: RGB = [x[0] + a * (y[0] - x[0]), x[1] + a * (y[1] - x[1]), x[2] + a * (y[2] - x[2])];
    if (sp) return m.map(clamp01) as RGB;
    const lin = apply3(back, m.map((q) => gd(clamp01(q))) as RGB);
    return lin.map((q) => clamp01(enc(clamp01(q)))) as RGB;
  };
}

/** The block that names the preset's profile. */
const LOOK = /<crs:Look>[\s\S]*?<\/crs:Look>|<crs:Look\b[^>]*\/>/;

/** Parse a Lightroom / Camera Raw preset: .xmp (crs: attributes or elements) or the older .lrtemplate (Lua). */
export function parseLightroom(text: string, fileName = ''): LrPreset {
  const s: Record<string, number> = {}, curves: Record<string, [number, number][]> = {}, strings: Record<string, string> = {};
  let name = fileName.replace(/\.(xmp|lrtemplate)$/i, '');
  if (/crs:|camera-raw-settings/i.test(text)) {
    for (const m of text.matchAll(/crs:([A-Za-z0-9]+)="([^"]*)"/g)) {
      const v = Number(m[2].replace(/^\+/, ''));
      if (Number.isFinite(v) && m[2] !== '') s[m[1]] = v; else strings[m[1]] = m[2];
    }
    for (const m of text.matchAll(/<crs:([A-Za-z0-9]+)>([\s\S]*?)<\/crs:\1>/g)) {
      const items = [...m[2].matchAll(/<rdf:li[^>]*>([^<]*)<\/rdf:li>/g)].map((x) => x[1].trim());
      if (/^ToneCurve/.test(m[1])) curves[m[1]] = items.map((p) => p.split(/\s*,\s*/).map(Number) as [number, number]).filter((p) => p.length === 2 && p.every(Number.isFinite));
      else if (m[1] === 'Name' && items[0]) name = items[0];
      else if (!/<rdf:/.test(m[2])) { const v = Number(m[2].trim().replace(/^\+/, '')); if (Number.isFinite(v)) s[m[1]] = v; }
    }
    const own = text.replace(LOOK, '');                                  // without the profile's own Name
    name = /crs:Name="([^"]+)"/.exec(own)?.[1] ?? name;
  } else if (/settings\s*=\s*\{/.test(text)) {
    const at = text.search(/settings\s*=\s*\{/);
    let depth = 0, i = text.indexOf('{', at), end = i;
    for (; end < text.length; end++) { if (text[end] === '{') depth++; else if (text[end] === '}' && --depth === 0) break; }
    const body = text.slice(i + 1, end);
    for (const m of body.matchAll(/([A-Za-z0-9_]+)\s*=\s*(\{[^{}]*\}|"[^"]*"|-?[\d.]+(?:e-?\d+)?|true|false)/g)) {
      const [, k, v] = m;
      if (v.startsWith('{')) {
        const nums = v.slice(1, -1).split(',').map((x) => Number(x.trim())).filter(Number.isFinite);
        if (/^ToneCurve/.test(k)) curves[k] = Array.from({ length: nums.length >> 1 }, (_, j) => [nums[2 * j], nums[2 * j + 1]] as [number, number]);
      } else if (v.startsWith('"')) strings[k] = v.slice(1, -1);
      else if (v === 'true' || v === 'false') s[k] = v === 'true' ? 1 : 0;
      else s[k] = Number(v);
    }
    const t = /title\s*=\s*(?:ZSTR\s*)?"([^"]*)"/.exec(text) ?? /internalName\s*=\s*"([^"]*)"/.exec(text);
    if (t) name = t[1].replace(/^\$\$\$\/[^=]*=/, '');
  } else throw new Error('This is not a Lightroom preset (.xmp or .lrtemplate) we can read.');
  const unq = (t: string) => t.replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
  for (const k of Object.keys(strings)) strings[k] = unq(strings[k]);
  return { name: unq(name).trim() || 'Preset', s, curves, strings, look: /crs:Name="([^"]*)"/.exec(LOOK.exec(text)?.[0] ?? '')?.[1] ?? '' };
}

const LR_COLOURS = ['Red', 'Orange', 'Yellow', 'Green', 'Aqua', 'Blue', 'Purple', 'Magenta'];
/** The settings of a preset this tool uses for the colour grade; the rest are reported as left out or mapped. */
const LR_USED = /^(Exposure2012|Exposure|Contrast2012|Contrast|Highlights2012|Shadows2012|Whites2012|Blacks2012|Temperature|Tint|IncrementalTemperature|IncrementalTint|Saturation|Vibrance|(Hue|Saturation|Luminance)Adjustment(Red|Orange|Yellow|Green|Aqua|Blue|Purple|Magenta)|SplitToning\w+|ColorGrade\w+|Parametric\w+|ToneCurve\w*)$/;

function curveFn(pts: [number, number][] | undefined): ((x: number) => number) | null {
  if (!pts || pts.length < 2) return null;
  const p = [...pts].sort((a, b) => a[0] - b[0]);
  if (p.every(([x, y]) => x === y)) return null;
  return (x: number) => {
    const X = x * 255;
    if (X <= p[0][0]) return p[0][1] / 255;
    for (let i = 1; i < p.length; i++) if (X <= p[i][0]) {
      const [x0, y0] = p[i - 1], [x1, y1] = p[i], f = (X - x0) / ((x1 - x0) || 1);
      const s = f * f * (3 - 2 * f);                               // smooth between the points, as Lightroom's curve
      return (y0 + (y1 - y0) * (0.5 * f + 0.5 * s)) / 255;
    }
    return p[p.length - 1][1] / 255;
  };
}
const bump = (x: number, c: number, w: number) => { const d = Math.abs(x - c) / w; return d >= 1 ? 0 : 0.5 + 0.5 * Math.cos(Math.PI * d); };

const toWide = mul(D65_D50, TO_XYZ[0]), PRO = mul(inv3(TO_XYZ[2]), toWide), FROM_PRO = inv3(PRO);
/** Lightroom's curve on R, G, B together: the largest and the smallest follow it, the middle one keeps its place between. */
function curveKeepingHue(f: (x: number) => number, v: RGB): RGB {
  const lo = Math.min(...v), hi = Math.max(...v), a = f(lo), b = f(hi);
  return v.map((x) => (hi > lo ? a + ((b - a) * (x - lo)) / (hi - lo) : a)) as RGB;
}

/** An approximation of what a Lightroom preset does to the camera's JPEG colour (Lightroom's own maths is not public).
 *  Measured (research/notes/2026-12-17-lightroom-import.md): the 24 HSL sliders, the curves' colour space and the order,
 *  and the way from the camera's JPEG to Adobe Standard for a preset that asks for it. Guessed: white balance, the tone
 *  sliders, Saturation / Vibrance, split toning and colour grading. */
export function lightroomTransform(p: LrPreset): Transform {
  const g = (k: string, d = 0) => (Number.isFinite(p.s[k]) ? p.s[k] : d);
  let temp = g('IncrementalTemperature'), tint = g('IncrementalTint');
  if ('Temperature' in p.s && !('IncrementalTemperature' in p.s)) temp = Math.max(-100, Math.min(100, (g('Temperature') - 5500) / 45));
  if ('Tint' in p.s && !('IncrementalTint' in p.s)) tint = Math.max(-100, Math.min(100, g('Tint') - 10));
  const exp = 'Exposure2012' in p.s ? g('Exposure2012') : g('Exposure');
  const con = ('Contrast2012' in p.s ? g('Contrast2012') : g('Contrast') / 2) / 100;
  const hi = g('Highlights2012') / 100, sh = g('Shadows2012') / 100, wh = g('Whites2012') / 100, bl = g('Blacks2012') / 100;
  const par = ['ParametricShadows', 'ParametricDarks', 'ParametricLights', 'ParametricHighlights'].map((k) => g(k) / 100);
  const split = [g('ParametricShadowSplit', 25), g('ParametricMidtoneSplit', 50), g('ParametricHighlightSplit', 75)].map((v) => v / 100);
  const parC = [split[0] / 2, (split[0] + split[1]) / 2, (split[1] + split[2]) / 2, (split[2] + 1) / 2];
  const main = curveFn(p.curves.ToneCurvePV2012 ?? p.curves.ToneCurve);
  const cR = curveFn(p.curves.ToneCurvePV2012Red), cG = curveFn(p.curves.ToneCurvePV2012Green), cB = curveFn(p.curves.ToneCurvePV2012Blue);
  const bands = (k: string) => LR_COLOURS.map((c) => g(`${k}Adjustment${c}`));
  const sliders = lightroomSliders({ hue: bands('Hue'), sat: bands('Saturation'), lum: bands('Luminance') });   // measured in Lightroom
  const sat = g('Saturation') / 100, vib = g('Vibrance') / 100;
  // split toning (old) or colour grading (Lightroom 10 on). Colour grading keeps the shadow and highlight wheels'
  // colour in the SplitToning keys (only the mid-tones, global wheel and the brightness have ColorGrade keys), so a
  // ColorGradeShadowHue / Sat or ColorGradeHighlightHue / Sat is read only when a file has one.
  const cg = Object.keys(p.s).some((k) => k.startsWith('ColorGrade') && g(k) !== 0 && !/Blending|Balance/.test(k) || /ColorGradeGlobal/.test(k) && g(k) !== 0);
  const cgOr = (k: string, old: string) => (k in p.s ? g(k) : g(old));
  const zones = cg ? {
    sh: [cgOr('ColorGradeShadowHue', 'SplitToningShadowHue'), cgOr('ColorGradeShadowSat', 'SplitToningShadowSaturation') / 100, g('ColorGradeShadowLum') / 100],
    mid: [g('ColorGradeMidtoneHue'), g('ColorGradeMidtoneSat') / 100, g('ColorGradeMidtoneLum') / 100],
    hl: [cgOr('ColorGradeHighlightHue', 'SplitToningHighlightHue'), cgOr('ColorGradeHighlightSat', 'SplitToningHighlightSaturation') / 100, g('ColorGradeHighlightLum') / 100],
    gl: [g('ColorGradeGlobalHue'), g('ColorGradeGlobalSat') / 100, g('ColorGradeGlobalLum') / 100],
    bal: g('SplitToningBalance') / 100,
  } : {
    sh: [g('SplitToningShadowHue'), g('SplitToningShadowSaturation') / 100, 0], mid: [0, 0, 0],
    hl: [g('SplitToningHighlightHue'), g('SplitToningHighlightSaturation') / 100, 0], gl: [0, 0, 0],
    bal: g('SplitToningBalance') / 100,
  };
  const tintVec = (h: number, s: number): RGB => { const c = hsvToRgb(h, 1, 1), y = luma(c); return [(c[0] - y) * s, (c[1] - y) * s, (c[2] - y) * s]; };
  const vSh = tintVec(zones.sh[0], zones.sh[1]), vMid = tintVec(zones.mid[0], zones.mid[1]), vHl = tintVec(zones.hl[0], zones.hl[1]), vGl = tintVec(zones.gl[0], zones.gl[1]);
  const wbR = 1 + 0.28 * temp / 100, wbB = 1 - 0.28 * temp / 100, wbG = 1 - 0.22 * tint / 100;
  const tone = (x: number) => {
    let y = x;
    y += con * 0.15 * Math.sin(2 * Math.PI * (y - 0.5)) * (1 - Math.abs(2 * y - 1) * 0.3);
    y += 0.2 * hi * bump(y, 0.78, 0.3) + 0.2 * sh * bump(y, 0.22, 0.3) + 0.12 * wh * bump(y, 0.95, 0.2) + 0.12 * bl * bump(y, 0.05, 0.2);
    for (let k = 0; k < 4; k++) y += 0.12 * par[k] * bump(y, parC[k], 0.25);
    y = clamp01(y);
    return main ? clamp01(main(y)) : y;
  };
  const toBase = p.strings.CameraProfile === 'Adobe Standard' && !/^Adobe /.test(p.look ?? '') ? toAdobeStandard : (c: RGB) => c;
  const table = p.table ? lrTableTransform(p.table) : null;   // the profile's colours first, the sliders on top
  return (c0: RGB): RGB => {
    const x = toBase(c0), c = table ? table(x) : x;
    let lin = [dec(c[0]) * wbR * 2 ** exp, dec(c[1]) * wbG * 2 ** exp, dec(c[2]) * wbB * 2 ** exp];
    const mx = Math.max(...lin, 1e-6);                                     // keep the colour when white balance overshoots
    if (mx > 1) lin = lin.map((v) => v / mx * (1 - Math.exp(-mx)) / (1 - Math.exp(-1)) * 1);
    const pro = apply3(PRO, sliders(lin.map((q) => enc(clamp01(q))) as RGB).map(dec) as RGB).map((q) => enc(clamp01(q))) as RGB;
    let v = curveKeepingHue(tone, pro);
    if (cR) v[0] = clamp01(cR(v[0])); if (cG) v[1] = clamp01(cG(v[1])); if (cB) v[2] = clamp01(cB(v[2]));
    v = apply3(FROM_PRO, v.map(dec) as RGB).map((q) => clamp01(enc(clamp01(q)))) as RGB;
    const hsv = rgbToHsv(v), [h, , val] = hsv;
    let s = hsv[1] * Math.max(0, 1 + sat);
    s *= Math.max(0, 1 + vib * (1 - Math.min(1, s)) * 1.2);
    v = hsvToRgb(h, clamp01(s), val);
    const y = luma(v), b = zones.bal;
    const wS = Math.max(0, 1 - y / Math.max(0.15, 0.6 + 0.3 * b)) ** 1.5, wH = Math.max(0, (y - Math.min(0.85, 0.4 + 0.3 * b)) / Math.max(0.15, 0.6 - 0.3 * b)) ** 1.5, wM = 4 * y * (1 - y);
    const amt = 0.22;
    for (let ch = 0; ch < 3; ch++) v[ch] += amt * (wS * vSh[ch] + wM * vMid[ch] + wH * vHl[ch] + vGl[ch]);
    const dlum = 0.12 * (wS * zones.sh[2] + wM * zones.mid[2] + wH * zones.hl[2] + zones.gl[2]);
    return v.map((x) => clamp01(x + dlum)) as RGB;
  };
}

/** What a preset holds that the colour fit can't use, and what is carried over as a camera setting. */
export function lightroomExtras(p: LrPreset): { look: Partial<Look>; mapped: string[]; dropped: string[] } {
  const g = (k: string) => (Number.isFinite(p.s[k]) ? p.s[k] : 0);
  const look: Partial<Look> = {}, mapped: string[] = [], dropped: string[] = [];
  const { grain, shading, effect } = fromExtras(g);
  if (grain) {
    setGrainStrength(look as Look, grain.strength); look.grain_size = grain.size;
    mapped.push(`Grain ${g('GrainAmount')} → Film Grain ${grain.strength}, ${['', 'Fine', 'Medium', 'Coarse'][grain.size]}`);
  }
  if (shading) { look.vignette = shading; mapped.push(`Vignette ${g('PostCropVignetteAmount')} → Shading ${shading > 0 ? '+' : ''}${shading}`); }
  const cl = g('Clarity2012') || g('Clarity');
  if (effect) { look.effect = { type: effect > 0 ? 'clarity' : 'bloom', strength: Math.abs(effect) }; mapped.push(`Clarity ${cl} → ${effect > 0 ? 'Clarity' : 'Glow'} ${Math.abs(effect)}`); }
  const sharp = g('Sharpness');
  if ('Sharpness' in p.s && sharp < 20) { look.advice = { sharpness: -1 }; mapped.push(`Sharpening ${sharp} → Sharp −1`); }
  const known = /^(GrainAmount|GrainSize|GrainFrequency|PostCropVignette\w*|Clarity2012|Clarity|Sharpness|Version|ProcessVersion|PresetType|Cluster|UUID|SupportsAmount\w*|SupportsColor|SupportsMonochrome|SupportsHighDynamicRange|SupportsNormalDynamicRange|SupportsSceneReferred|SupportsOutputReferred|CameraModelRestriction|Copyright|ContactInfo|HasSettings|ConvertToGrayscale|WhiteBalance|CameraProfile\w*|LookName|Group|Name|ShortName|SortName|Description|ToneCurveName\w*|OverrideLookVignette|AutoLateralCA|LensProfile\w*|LensManualDistortionAmount|PerspectiveUpright|RequiresRGBTables|Amount|Stubbed)$/;
  const labels: [RegExp, string][] = [[/^Dehaze$/, 'Dehaze'], [/^Texture$/, 'Texture'], [/^(LuminanceSmoothing|ColorNoiseReduction)/, 'Noise reduction'],
    [/^Sharpen/, 'Sharpening detail'], [/^(Perspective|Lens|Defringe|Chromatic)/, 'Lens corrections'], [/^Shadow(Tint)$/, 'Calibration shadows'],
    [/^(Red|Green|Blue)(Hue|Saturation)$/, 'Calibration'], [/^(Gray|Grey)Mixer/, 'B&W mix'], [/^(Mask|Gradient|Circular|Paint|Retouch)/, 'Local adjustments']];
  for (const [k, v] of Object.entries(p.s)) {
    if (!v || LR_USED.test(k) || known.test(k)) continue;
    const l = labels.find(([re]) => re.test(k));
    const label = l ? l[1] : k;
    if (!dropped.includes(label)) dropped.push(label);
  }
  if (g('ConvertToGrayscale')) dropped.unshift('Black & white (the OM-3 films are colour)');
  return { look, mapped, dropped };
}

// ---------------------------------------------------------------- Capture One styles (#103)
/** A Capture One style (.costyle): an XML list of `<E K="key" V="value" />` settings in an `<SL>` element. Phase One
 *  does not publish the format; the keys used here are read from styles in the wild. Values are numbers, vectors
 *  (`a;b;c`, e.g. Levels as R;G;B;master and Color Balance as R;G;B) or curves (`x,y;x,y;…`, 0..1). */
export interface CoStyle { name: string; e: Record<string, string> }

/** Parse a Capture One style (.costyle). */
export function parseCaptureOne(text: string, fileName = ''): CoStyle {
  if (!/<SL[\s>]/.test(text)) throw new Error('This is not a Capture One style (.costyle) we can read.');
  const e: Record<string, string> = {};
  const unq = (s: string) => s.replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
  for (const m of text.matchAll(/<E\s+K="([^"]*)"\s+V="([^"]*)"\s*\/?>/g)) e[m[1]] = unq(m[2]);
  const name = (e.Name ?? fileName.replace(/\.costyle$/i, '')).trim();
  return { name: name || 'Style', e };
}

/** The settings of a style this tool uses for the colour grade; the rest are reported as left out or mapped. */
const C1_USED = /^(Exposure|Brightness|Contrast|Saturation|Vibrance|HighlightRecovery|HighlightRecoveryEx|ShadowRecovery|WhiteRecovery|BlackRecovery|Shadow|Highlight|Midtone|TargetShadow|TargetHighlight|GradationCurve|GradationCurveRed|GradationCurveGreen|GradationCurveBlue|GradationCurveY|ColorBalance|ColorBalanceShadow|ColorBalanceMidtone|ColorBalanceHighlight)$/;

/** An approximation of what a Capture One style does to an already-rendered sRGB colour (Capture One's own maths is
 *  not public): exposure in linear light; then High Dynamic Range (highlight / shadow / white / black recovery),
 *  brightness and contrast; Levels (each channel, then all); the curves (RGB, then red / green / blue, then Luma);
 *  Color Balance as gains per channel in the shadows, mid-tones and highlights; saturation. The Color Editor is not
 *  read: its format is not published. */
export function captureOneTransform(p: CoStyle): Transform {
  const n = (k: string, d = 0) => { const v = Number(p.e[k]); return p.e[k] !== undefined && p.e[k] !== '' && Number.isFinite(v) ? v : d; };
  const vec = (k: string, len: number, d: number) => {
    const v = (p.e[k] ?? '').split(';').map(Number);
    return v.length === len && v.every(Number.isFinite) ? v : new Array(len).fill(d);
  };
  const pts = (k: string): [number, number][] | undefined => {
    const s = p.e[k];
    if (!s) return undefined;
    const q = s.split(';').map((xy) => xy.split(',').map(Number)).filter((a) => a.length === 2 && a.every(Number.isFinite)).map(([x, y]) => [x * 255, y * 255] as [number, number]);
    return q.length >= 2 ? q : undefined;
  };
  const exp = n('Exposure'), bri = n('Brightness') / 50, con = n('Contrast') / 50, sat = n('Saturation') / 100, vib = n('Vibrance') / 100;
  const hr = (n('HighlightRecoveryEx') || n('HighlightRecovery')) / 100, sr = n('ShadowRecovery') / 100, wr = n('WhiteRecovery') / 100, br = n('BlackRecovery') / 100;
  // Levels: R, G, B, then the master (all channels)
  const lvS = vec('Shadow', 4, 0), lvH = vec('Highlight', 4, 1), lvTS = vec('TargetShadow', 4, 0), lvTH = vec('TargetHighlight', 4, 1), lvM = vec('Midtone', 4, 0);
  const level = (x: number, i: number) => {
    const span = lvH[i] - lvS[i];
    let y = span > 1e-4 ? clamp01((x - lvS[i]) / span) : x;
    if (lvM[i]) y = y ** 2 ** (-2 * lvM[i]);                      // the mid-tone point, as a gamma (+ brightens)
    return lvTS[i] + y * (lvTH[i] - lvTS[i]);
  };
  const lvOn = [0, 1, 2, 3].map((i) => lvS[i] !== 0 || lvH[i] !== 1 || lvTS[i] !== 0 || lvTH[i] !== 1 || lvM[i] !== 0);
  const main = curveFn(pts('GradationCurve'));
  const cR = curveFn(pts('GradationCurveRed')), cG = curveFn(pts('GradationCurveGreen')), cB = curveFn(pts('GradationCurveBlue'));
  const cY = curveFn(pts('GradationCurveY'));
  const cbM = vec('ColorBalance', 3, 1), cbS = vec('ColorBalanceShadow', 3, 1), cbMid = vec('ColorBalanceMidtone', 3, 1), cbH = vec('ColorBalanceHighlight', 3, 1);
  const tone = (x: number) => {
    let y = x;
    y += 0.2 * sr * bump(y, 0.2, 0.3) - 0.2 * hr * bump(y, 0.8, 0.3) - 0.12 * wr * bump(y, 0.95, 0.2) + 0.12 * br * bump(y, 0.05, 0.2);
    y += 0.12 * bri * bump(y, 0.5, 0.5);
    y += con * 0.15 * Math.sin(2 * Math.PI * (y - 0.5)) * (1 - Math.abs(2 * y - 1) * 0.3);
    return clamp01(y);
  };
  return (c: RGB): RGB => {
    const lin = [dec(c[0]) * 2 ** exp, dec(c[1]) * 2 ** exp, dec(c[2]) * 2 ** exp];
    let v: RGB = [tone(enc(clamp01(lin[0]))), tone(enc(clamp01(lin[1]))), tone(enc(clamp01(lin[2])))];
    for (let i = 0; i < 3; i++) if (lvOn[i]) v[i] = clamp01(level(v[i], i));
    if (lvOn[3]) v = v.map((x) => clamp01(level(x, 3))) as RGB;
    if (main) v = v.map((x) => clamp01(main(x))) as RGB;
    if (cR) v[0] = clamp01(cR(v[0])); if (cG) v[1] = clamp01(cG(v[1])); if (cB) v[2] = clamp01(cB(v[2]));
    if (cY) { const y0 = luma(v), y1 = clamp01(cY(y0)); if (y0 > 1e-4) v = v.map((x) => clamp01((x * y1) / y0)) as RGB; else v = [y1, y1, y1]; }
    // Color Balance: gains per channel, the master everywhere, the others weighted by how dark or light the colour is
    const y = luma(v), wS = Math.max(0, 1 - y / 0.5) ** 1.5, wH = Math.max(0, (y - 0.5) / 0.5) ** 1.5, wM = 4 * y * (1 - y);
    v = v.map((x, ch) => clamp01(x * cbM[ch] * (1 + wS * (cbS[ch] - 1)) * (1 + wM * (cbMid[ch] - 1)) * (1 + wH * (cbH[ch] - 1)))) as RGB;
    if (sat || vib) {
      const [h, s, val] = rgbToHsv(v);
      let s2 = s * Math.max(0, 1 + sat);
      s2 *= Math.max(0, 1 + vib * (1 - Math.min(1, s2)) * 1.2);
      v = hsvToRgb(h, clamp01(s2), val);
    }
    return v;
  };
}

/** What a style holds that the colour fit can't use, and what is carried over as a camera setting. */
export function captureOneExtras(p: CoStyle): { look: Partial<Look>; mapped: string[]; dropped: string[] } {
  const n = (k: string) => { const v = Number(p.e[k]); return Number.isFinite(v) ? v : 0; };
  const look: Partial<Look> = {}, mapped: string[] = [], dropped: string[] = [];
  const grain = n('FilmGrainAmount');
  if (grain > 0) { look.film_grain = grain <= 25 ? 1 : grain <= 50 ? 2 : 3; mapped.push(`Film Grain ${grain} → Film Grain ${['', 'Low', 'Med', 'High'][look.film_grain]}`); }
  const vig = n('VignettingAmount');
  if (Math.abs(vig) >= 0.25) { look.vignette = Math.max(-OM3.shading, Math.min(OM3.shading, Math.round(-vig * 1.5))); mapped.push(`Vignetting ${vig} EV → Shading ${look.vignette > 0 ? '+' : ''}${look.vignette}`); }
  const cl = n('Clarity');
  if (cl >= 15) { look.effect = { type: 'clarity', strength: Math.max(1, Math.min(5, Math.round(cl / 20))) }; mapped.push(`Clarity ${cl} → Clarity ${look.effect.strength}`); }
  else if (cl <= -15) { look.effect = { type: 'bloom', strength: Math.max(1, Math.min(5, Math.round(-cl / 20))) }; mapped.push(`Clarity ${cl} → Glow ${look.effect.strength}`); }
  const known = /^(Name|UUID|StyleSource|Engine|FilmGrain\w*|Vignetting\w*|Clarity\w*|Usm\w*|Sharpening\w*|ICCProfile|FilmCurve|Orientation|Rotation)$/;
  const labels: [RegExp, string][] = [[/^ColorCorrections/, 'Color Editor (its format is not published)'], [/^(Noise|NR|Luminance|ColorNoise)/i, 'Noise reduction'],
    [/^(Structure|Dehaze)/, 'Structure / Dehaze'], [/^(Lens|Distortion|LightFalloff|Chromatic|Purple)/, 'Lens corrections'], [/^(BW|BlackAndWhite|Monochrome)/, 'Black & white'],
    [/^(WhiteBalance|Kelvin|Tint)/, 'White balance']];
  const neutral = (k: string, v: string) => {
    const nums = v.split(/[;,]/).map(Number);
    if (!v.trim() || !nums.every(Number.isFinite)) return false;
    if (/^GradationCurve/.test(k)) return false;
    return nums.every((x) => x === 0) || (/^(Highlight|TargetHighlight)$/.test(k) && nums.every((x) => x === 1));
  };
  for (const [k, v] of Object.entries(p.e)) {
    if (C1_USED.test(k) || known.test(k) || neutral(k, v)) continue;
    const l = labels.find(([re]) => re.test(k));
    const label = l ? l[1] : k;
    if (!dropped.includes(label)) dropped.push(label);
  }
  if (/^(1|true)$/i.test(p.e.BlackAndWhite ?? p.e.BWEnabled ?? '')) dropped.unshift('Black & white (the OM-3 films are colour)');
  return { look, mapped, dropped };
}

// ---------------------------------------------------------------- test colours
export interface Samples { rgb: RGB[]; w: number[] }
/** Greys, skin, sky, foliage and a ring of 24 hues at three strengths and three brightnesses. */
export function testColours(): Samples {
  const rgb: RGB[] = [], w: number[] = [];
  for (let i = 0; i < 12; i++) { const v = 0.04 + (0.94 * i) / 11; rgb.push([v, v, v]); w.push(3); }
  const skin: RGB[] = [[0.98, 0.85, 0.75], [0.94, 0.76, 0.65], [0.86, 0.62, 0.5], [0.76, 0.53, 0.41], [0.55, 0.36, 0.27], [0.42, 0.27, 0.2]];
  for (const c of skin) { rgb.push(c); w.push(3); }
  for (const c of [[0.45, 0.65, 0.9], [0.62, 0.78, 0.95], [0.3, 0.45, 0.2], [0.45, 0.55, 0.25], [0.8, 0.2, 0.15], [0.95, 0.75, 0.2]] as RGB[]) { rgb.push(c); w.push(2); }
  for (let hh = 0; hh < 360; hh += 15) for (const s of [0.25, 0.5, 0.8]) for (const v of [0.35, 0.6, 0.88]) { rgb.push(hsvToRgb(hh, s, v)); w.push(1); }
  return { rgb, w };
}

// ---------------------------------------------------------------- fitting
type ImageLike = { width: number; height: number; data: Uint8ClampedArray };
function samplesImage(rgb: RGB[]): ImageLike {
  const data = new Uint8ClampedArray(rgb.length * 4);
  rgb.forEach((c, i) => { data[i * 4] = c[0] * 255 + 0.5; data[i * 4 + 1] = c[1] * 255 + 0.5; data[i * 4 + 2] = c[2] * 255 + 0.5; data[i * 4 + 3] = 255; });
  return { width: rgb.length, height: 1, data };
}
/** The look's colour as the OM-3 gives it (the Control Panel preview, camera-fitted), on the test colours. The strip is
 *  rendered with the lens's corners left out (`lens_correction`): they are a picture-wide effect, not a colour, and
 *  along a strip they would darken its ends (the greys sit at one end), so the fitter would brighten every film to make up. */
export function renderSamples(look: Look, src: ImageLike): RGB[] {
  const d = renderBytes(look, src);
  return Array.from({ length: src.width }, (_, i): RGB => [d[i * 4] / 255, d[i * 4 + 1] / 255, d[i * 4 + 2] / 255]);
}
/** renderSamples as R, G, B, A bytes. */
function renderBytes(look: Look, src: ImageLike): Uint8ClampedArray {
  const out = { width: src.width, height: 1, data: new Uint8ClampedArray(src.data.length) };
  renderLook(src as ImageData, out as ImageData, { ...look, lens_correction: true }, { advice: true, camera: 'om3' });
  return out.data;
}
const BYTE_LIGHT = Float64Array.from({ length: 256 }, (_, i) => dec(i / 255));   // a byte's linear light

interface Param { get: (l: Look) => number; set: (l: Look, v: number) => void; lo: number; hi: number; step: number }
const sectorParams = (key: 'hue' | 'sat' | 'light', n: number): Param[] =>
  Array.from({ length: 12 }, (_, k) => ({ get: (l) => l[key][k], set: (l, v) => { l[key][k] = v; }, lo: -n, hi: n, step: 1 }));
const toneParam = (k: 'highlights' | 'shadows' | 'midtones' | 'blacks' | 'whites', n: number): Param =>
  ({ get: (l) => l.tone[k], set: (l, v) => { l.tone[k] = v; }, lo: -n, hi: n, step: 1 });

export function blankFitLook(name: string): Look {
  return {
    name, notes: '', kind: 'colour', hue: new Array(12).fill(0), light: new Array(12).fill(0), sat: new Array(12).fill(0), grain: 'off',
    wb: { a_b: 0, g_m: 0 }, effect: null, vignette: 0, art_effect: 'off', tone: zeroTone(), advice: { contrast: 0, sharpness: 0 },
  };
}
const cloneLook = (l: Look): Look => ({ ...l, hue: [...l.hue], light: [...l.light], sat: [...l.sat], tone: { ...l.tone }, wb: l.wb ? { ...l.wb } : null,
  advice: { ...l.advice }, ...(l.split ? { split: { ...l.split } } : {}), ...(l.rgb ? { rgb: { r: [...l.rgb.r], g: [...l.rgb.g], b: [...l.rgb.b] } } : {}),
  ...(l.mix ? { mix: [...l.mix] } : {}) });
/** The RGB curves' 15 points (R, G, B: black, 25 %, 50 %, 75 %, white; v0.30, CURVES.BIN). */
const rgbParams = (): Param[] => (['r', 'g', 'b'] as const).flatMap((c) => [0, 1, 2, 3, 4].map((i): Param =>
  ({ get: (l) => l.rgb![c][i], set: (l, v) => { l.rgb![c][i] = v; }, lo: -CURVE_MAX, hi: CURVE_MAX, step: 1 })));
/** The Color Mix's 6 values (v0.30, CURVES.BIN). */
const mixParams = (): Param[] => Array.from({ length: MIX_N }, (_, i): Param =>
  ({ get: (l) => l.mix![i], set: (l, v) => { l.mix![i] = v; }, lo: -MIX_MAX, hi: MIX_MAX, step: 1 }));

export interface FitOptions {
  /** Use the RGB curves and Color Mix (firmware v0.30 on, CURVES.BIN). Default true. */
  curves?: boolean;
}

export interface FitResult {
  look: Look;
  /** Mean colour difference (CIE ΔE, lower is better) between the grade and: the camera's normal look, and the film. */
  before: number; after: number;
  quality: 'close' | 'fair' | 'rough';
  target: RGB[]; samples: Samples;
}

/** Search the camera settings that come closest to `tf` on the test colours. Calls `progress` (0..1) now and then
 *  and awaits it, so a page can stay responsive. */
export async function fitLook(tf: Transform, name: string, progress?: (f: number) => Promise<void> | void, opt: FitOptions = {}): Promise<FitResult> {
  const curves = opt.curves ?? true;
  const samples = testColours();
  const src = samplesImage(samples.rgb);
  const target = samples.rgb.map((c) => tf(c));
  const tLab = target.map(lab), wsum = samples.w.reduce((a, b) => a + b, 0);
  /** The weighted mean of `of`(squared colour difference) between the look and the grade. */
  const mean = (l: Look, of: (d2: number) => number) => {
    const got = renderBytes(l, src);
    let e = 0;
    for (let i = 0; i < tLab.length; i++) {
      const a = labOfLight(BYTE_LIGHT[got[i * 4]], BYTE_LIGHT[got[i * 4 + 1]], BYTE_LIGHT[got[i * 4 + 2]]), b = tLab[i];
      e += samples.w[i] * of((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2);
    }
    return e / wsum;
  };
  const err = (l: Look) => mean(l, (d2) => d2), meanDE = (l: Look) => mean(l, Math.sqrt);
  const params: Param[] = [
    { get: (l) => l.wb!.a_b, set: (l, v) => { l.wb!.a_b = v; }, lo: -OM3.wb, hi: OM3.wb, step: 1 },
    { get: (l) => l.wb!.g_m, set: (l, v) => { l.wb!.g_m = v; }, lo: -OM3.wb, hi: OM3.wb, step: 1 },
    { get: (l) => l.advice.contrast ?? 0, set: (l, v) => { l.advice.contrast = v; }, lo: -OM3.contrast, hi: OM3.contrast, step: 1 },
    toneParam('midtones', OM3.hsm), toneParam('highlights', OM3.hsm), toneParam('shadows', OM3.hsm), toneParam('blacks', OM3.bw), toneParam('whites', OM3.bw),
    ...(curves ? [...rgbParams(), ...mixParams()] : []),
    ...sectorParams('sat', OM3.sat), ...sectorParams('hue', OM3.hl), ...sectorParams('light', OM3.hl),
  ];
  const splitParams: Param[] = [
    { get: (l) => l.split?.sh ?? 0, set: (l, v) => { if (l.split) l.split.sh = v; }, lo: 0, hi: 5, step: 0.5 },
    { get: (l) => l.split?.hl ?? 0, set: (l, v) => { if (l.split) l.split.hl = v; }, lo: 0, hi: 5, step: 0.5 },
    { get: (l) => l.tone_balance ?? 0, set: (l, v) => { l.tone_balance = v; }, lo: -OM3.balance, hi: OM3.balance, step: 1 },
  ];
  const LAMBDA = 0.6;                         // cost of each step away from 0: keeps sliders that barely help at 0
  const penalty = (l: Look) => LAMBDA * (params.reduce((a, p) => a + Math.abs(p.get(l)), 0) + 2 * ((l.split?.sh ?? 0) + (l.split?.hl ?? 0)) + Math.abs(l.tone_balance ?? 0));
  const seen = new Map<string, number>();     // the searches try many looks more than once
  const total = (l: Look) => {
    const key = JSON.stringify([params.map((p) => p.get(l)), l.split, l.tone_balance]);
    let cost = seen.get(key);
    if (cost === undefined) { cost = err(l) + penalty(l); seen.set(key, cost); }
    return cost;
  };
  const before = meanDE(blankFitLook(name));
  let evals = 0;
  const tick = async () => { if (++evals % 60 === 0 && progress) await progress(Math.min(0.95, evals / (curves ? 4500 : 3000))); };
  const search = async (start: Look, first?: Param[]) => {   // `first`: sliders to fit alone before the rest
    let best = start;
    if (curves) { best.rgb = { r: [0, 0, 0, 0, 0], g: [0, 0, 0, 0, 0], b: [0, 0, 0, 0, 0] }; best.mix = new Array(MIX_N).fill(0); }
    let bestCost = total(best);
    const descend = async (ps: Param[], rounds: number) => {
      for (let r = 0; r < rounds; r++) {
        let moved = false;
        for (const p of ps) {
          for (const dir of [1, -1]) {
            for (;;) {
              const v = p.get(best) + dir * p.step;
              if (v < p.lo - 1e-9 || v > p.hi + 1e-9) break;
              const c = cloneLook(best); p.set(c, v);
              const cost = total(c); await tick();
              if (cost < bestCost - 1e-6) { best = c; bestCost = cost; moved = true; } else break;
            }
          }
        }
        if (!moved) break;
      }
    };
    if (first) await descend(first, 12);
    await descend(params, 12);
    // split toning: try each wheel colour for the shadows and the highlights
    for (const side of ['sh', 'hl'] as const) {
      let pick: Look | null = null, pickCost = bestCost;
      for (let col = 0; col < 12; col++) for (const st of [0.5, 1, 1.5, 2.5]) {
        const c = cloneLook(best);
        c.split = c.split ? { ...c.split } : { sh_color: 0, sh: 0, hl_color: 0, hl: 0 };
        if (side === 'sh') { c.split.sh_color = col; c.split.sh = st; } else { c.split.hl_color = col; c.split.hl = st; }
        const cost = total(c); await tick();
        if (cost < pickCost - 1e-6) { pick = c; pickCost = cost; }
      }
      if (pick) { best = pick; bestCost = pickCost; }
    }
    if (best.split) await descend([...splitParams, ...params], 8);
    return { look: best, cost: bestCost };
  };
  let { look: best, cost } = await search(blankFitLook(name));
  if (curves) {                               // a step at a time can stop early: also start from the best fit without curves, and from the RGB curves alone
    const plain = (await fitLook(tf, name, undefined, { curves: false })).look;
    const others = [await search({ ...cloneLook(plain), wb: plain.wb ?? { a_b: 0, g_m: 0 } }),
      await search(blankFitLook(name), rgbParams())];   // WB moves first otherwise, and takes what the curves do better
    for (const o of others) if (o.cost < cost) ({ look: best, cost } = o);
  }
  if (best.split && !best.split.sh && !best.split.hl) delete best.split;
  if (!best.tone_balance) delete best.tone_balance;
  if (best.wb && !best.wb.a_b && !best.wb.g_m) best.wb = null;
  if (best.rgb && (['r', 'g', 'b'] as const).every((c) => best.rgb![c].every((x) => !x))) delete best.rgb;
  if (best.mix && best.mix.every((x) => !x)) delete best.mix;
  const after = meanDE(best);
  if (progress) await progress(1);
  return { look: best, before, after, quality: after < 4 ? 'close' : after < 7 ? 'fair' : 'rough', target, samples };
}
