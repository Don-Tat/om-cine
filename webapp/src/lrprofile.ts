// A film as a Lightroom / Camera Raw profile (.xmp): the film's whole colour as one table, on top of "Adobe Standard",
// which Adobe makes for every camera. The table first takes Adobe Standard to the OM-3's own JPEG without a film
// (data/lr_base.json, research/sl-steps/lr_base.py), then applies the film. Closer than a preset's sliders (presetexport.ts), which can only
// come near the camera's 12 colours, Color Mix and split toning; but it is one choice in the Profile Browser, with only
// its Amount to change.
//
// The table (crs:RGBTable, the DNG SDK's dng_rgb_table): uint32 1, 1, 3 (dimensions), 32 (points a side); R, G, B uint16
// per point, blue the fastest, each less the point's own value; uint32 primaries (0 sRGB), gamma (1 sRGB), gamut (0 clip);
// float64 smallest and largest Amount. Its text: base 85 of the size and a zlib stream; its id: the MD5 of the table.
import { renderColours } from './camcolour';
import base from './data/lr_base.json';
import type { Look } from './pack';
import { esc, profileUuid } from './presetexport';

const SIDE = 32, HEAD = 16, TAIL = 28, MAX_AMOUNT = 2;

/** The camera's colour without a film (n x 3 values, 0..1) from Adobe Standard's: straight lines between the table's points. */
export function fromAdobeStandard(c: Float32Array): Float32Array {
  const out = new Float32Array(c.length), N = base.side;
  for (let p = 0; p < c.length; p += 3) {
    const f = [0, 1, 2].map((k) => c[p + k] * (N - 1)), i = f.map((v) => Math.min(N - 2, Math.floor(v)));
    for (let k = 0; k < 8; k++) {
      const b = [(k >> 2) & 1, (k >> 1) & 1, k & 1], w = b.reduce((t, on, a) => t * (on ? f[a] - i[a] : 1 - f[a] + i[a]), 1);
      const at = 3 * (((i[0] + b[0]) * N + i[1] + b[1]) * N + i[2] + b[2]);
      for (let a = 0; a < 3; a++) out[p + a] += w * base.change[at + a];
    }
    for (let a = 0; a < 3; a++) out[p + a] = Math.min(1, Math.max(0, out[p + a] + c[p + a]));
  }
  return out;
}

/** Adobe Standard's colour from the camera's without a film: fromAdobeStandard, solved backwards a step at a time.
 *  Whole steps overshoot on bright cyans and never settle. */
export function toAdobeStandard(c: [number, number, number]): [number, number, number] {
  const x = Float32Array.from(c);
  for (let i = 0; i < 25; i++) fromAdobeStandard(x).forEach((y, k) => { x[k] = Math.min(1, Math.max(0, x[k] + 0.6 * (c[k] - y))); });
  return [...x] as [number, number, number];
}

/** The table's bytes for a look. */
export function tableBytes(look: Look): Uint8Array {
  const points = new Float32Array(SIDE ** 3 * 3), own = (k: number) => Math.round((k * 65535) / (SIDE - 1));
  const at = (i: number) => { const p = Math.floor(i / 3); return [Math.floor(p / SIDE ** 2), Math.floor(p / SIDE) % SIDE, p % SIDE][i % 3]; };
  for (let i = 0; i < points.length; i++) points[i] = at(i) / (SIDE - 1);
  const out = renderColours(look, fromAdobeStandard(points)), end = HEAD + 2 * out.length, v = new DataView(new ArrayBuffer(end + TAIL));
  [1, 1, 3, SIDE].forEach((x, i) => v.setUint32(4 * i, x, true));
  out.forEach((x, i) => v.setUint16(HEAD + 2 * i, (Math.round(x * 65535) - own(at(i))) & 0xffff, true));
  [0, 1, 0].forEach((x, i) => v.setUint32(end + 4 * i, x, true));
  v.setFloat64(end + 12, 0, true); v.setFloat64(end + 20, MAX_AMOUNT, true);
  return new Uint8Array(v.buffer);
}

const B85 = '0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ.-:+=^!/*?`\'|()[]{}@%$#';
function base85(b: Uint8Array): string {
  const s: string[] = [];
  for (let i = 0; i < b.length; i += 4) {
    const n = Math.min(4, b.length - i);
    let x = 0;
    for (let k = n - 1; k >= 0; k--) x = x * 256 + b[i + k];
    for (let k = 0; k <= n; k++) { s.push(B85[x % 85]); x = Math.floor(x / 85); }
  }
  return s.join('');
}
async function tableText(raw: Uint8Array): Promise<string> {
  const z = new Uint8Array(await new Response(new Blob([raw as BlobPart]).stream().pipeThrough(new CompressionStream('deflate'))).arrayBuffer());
  const all = new Uint8Array(4 + z.length);
  new DataView(all.buffer).setUint32(0, raw.length, true); all.set(z, 4);
  return base85(all);
}

/** MD5 (RFC 1321), 32 capital hex digits: how Lightroom names a table. */
export function md5(b: Uint8Array): string {
  const S = [7, 12, 17, 22, 5, 9, 14, 20, 4, 11, 16, 23, 6, 10, 15, 21], K = Array.from({ length: 64 }, (_, i) => Math.floor(Math.abs(Math.sin(i + 1)) * 2 ** 32) | 0);
  const m = new DataView(new ArrayBuffer(Math.ceil((b.length + 9) / 64) * 64));
  new Uint8Array(m.buffer).set(b); m.setUint8(b.length, 0x80); m.setUint32(m.byteLength - 8, b.length * 8, true);
  const h = [0x67452301, 0xefcdab89 | 0, 0x98badcfe | 0, 0x10325476];
  for (let o = 0; o < m.byteLength; o += 64) {
    let [p, q, r, s] = h;
    for (let i = 0; i < 64; i++) {
      const g = i >> 4, f = [(q & r) | (~q & s), (s & q) | (~s & r), q ^ r ^ s, r ^ (q | ~s)][g], k = [i, 5 * i + 1, 3 * i + 5, 7 * i][g] % 16;
      const x = (p + f + K[i] + m.getInt32(o + 4 * k, true)) | 0, n = S[4 * g + (i % 4)];
      [p, s, r, q] = [s, r, q, (q + ((x << n) | (x >>> (32 - n)))) | 0];
    }
    [p, q, r, s].forEach((x, i) => { h[i] = (h[i] + x) | 0; });
  }
  const d = new DataView(new ArrayBuffer(16)); h.forEach((x, i) => d.setInt32(4 * i, x, true));
  return [...new Uint8Array(d.buffer)].map((x) => x.toString(16).padStart(2, '0')).join('').toUpperCase();
}

/** The profile's .xmp for one film. `group` is its folder in the Profile Browser. Colour only: the film's preset
 *  (lrProfilePreset) selects it and adds the WB mode, Sharp, Grain, Shading and Glow / Clarity. */
export async function lrProfile(look: Look, group = 'Caduceus OM-3'): Promise<string> {
  const raw = tableBytes(look), id = md5(raw), text = await tableText(raw);
  const a: Record<string, string | number> = {
    PresetType: 'Look', Cluster: '', UUID: profileUuid(look, group), SupportsAmount: 'True', SupportsColor: 'True',
    SupportsMonochrome: 'False', SupportsHighDynamicRange: 'True', SupportsNormalDynamicRange: 'True', SupportsSceneReferred: 'True',
    SupportsOutputReferred: 'False', CameraModelRestriction: '', Copyright: '', ContactInfo: '', Version: '15.0', ProcessVersion: '11.0',
    ConvertToGrayscale: 'False', CameraProfile: 'Adobe Standard', RGBTable: id, [`Table_${id}`]: text, HasSettings: 'True',
  };
  const alt = (name: string, t: string) => `   <crs:${name}>\n    <rdf:Alt>\n     <rdf:li xml:lang="x-default">${esc(t)}</rdf:li>\n    </rdf:Alt>\n   </crs:${name}>`;
  return `<x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="Caduceus LookLab">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about=""
    xmlns:crs="http://ns.adobe.com/camera-raw-settings/1.0/"
${Object.entries(a).map(([k, v]) => `   crs:${k}="${esc(String(v))}"`).join('\n')}>
${alt('Name', look.name)}
${alt('ShortName', look.name)}
${alt('SortName', look.name)}
${alt('Group', group)}
${alt('Description', look.notes || `${look.name}, a Caduceus film for the OM-3`)}
  </rdf:Description>
 </rdf:RDF>
</x:xmpmeta>
`;
}
