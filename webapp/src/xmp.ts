// The look in the photo: the camera writes the settings a shot was made with into the JPG's XMP packet as `cad:`
// attributes (docs/FORMATS.md "XMP fields (v2)", and v1 before it). This is the reference formatter (the firmware's
// output must match `cadText` byte for byte, docs/xmp-golden.json) and the reader LookLab uses to load a look from a
// photo. Field names, order, record offsets and ranges are read from docs/xmp-fields.json: there is no second table.
// The record is 88 bytes: the 64 of a LOOKS.BIN record, then (v2) the RGB curves, the colour mix, the Film Grain
// strength and size and the Channel Swap (firmware editor.s xm_ext).
import fieldsJson from '../../docs/xmp-fields.json';
import { parseSwap } from './curves';
import { lookFromRecord, setGrainStrength } from './om3';
import { WB_MODES, type Look } from './pack';

type Field = { name: string; kind: string; off?: number; count?: number; value?: string; since?: number; ranges?: { om3: number[]; ep7?: number[] } };
const FIELDS = fieldsJson.fields as Field[];
const NS = fieldsJson.namespace, PREFIX = fieldsJson.prefix, VERSION = fieldsJson.version, REC = fieldsJson.record;
export const BODY = FIELDS.find((f) => f.name === 'Body')!.value!;   // "OM-3"
const lo = (f: Field) => f.ranges!.om3[0], hi = (f: Field) => f.ranges!.om3[1];
const NAME_MAX = 15, FILMS = 20;
const XAP = 'http://ns.adobe.com/xap/1.0/\0';
const s8 = (b: number) => (b << 24) >> 24;
/** The record's pairs (v0.28 +59..+62): a value v = lo + 11 hi, lo / hi each -5..5 (firmware FWENC). */
const pairV = (rec: Uint8Array, at: number) => s8(rec[at]) + 11 * s8(rec[at + 1]);
const pairPut = (rec: Uint8Array, at: number, v: number) => { const lo = ((((v + 5) % 11) + 11) % 11) - 5; rec[at] = lo & 0xff; rec[at + 1] = ((v - lo) / 11) & 0xff; };
/** Split toning strength: the record's code (v >= 0: 2v half steps, v < 0: -2v - 1) <-> half steps 0..10 (what the photo shows). */
const halfOf = (code: number) => (code >= 0 ? 2 * code : -2 * code - 1);
const codeOf = (half: number) => (half % 2 === 0 ? half / 2 : -(half + 1) / 2);
const CUSTOM_WB = WB_MODES.indexOf('custom');   // 12 of the 13 modes
const KELVIN_AT0 = 8000;                 // Kelvin of pair value 0: 2000 + 100 * 60

/** What the camera writes after the Rating digit: the namespace and one attribute per field (no trailing space). */
export function cadText(rec: Uint8Array, film: number, name: string): string {
  const clean = Array.from(name.slice(0, NAME_MAX), (ch) => (/[\x20-\x7e]/.test(ch) && !/[&<>"']/.test(ch) ? ch : '_')).join('');
  let out = ` xmlns:${PREFIX}="${NS}"`;
  for (const f of FIELDS) {
    let v: string;
    if (f.kind === 'const') v = f.value!;
    else if (f.kind === 'look') { if (!clean) continue; v = clean; }
    else if (f.kind === 'film') v = String(film);
    else if (f.kind === 'half') v = String(halfOf(s8(rec[f.off!])));
    else if (f.kind === 'wbmode') v = String(pairV(rec, f.off!));
    else if (f.kind === 'wbkelvin') { if (pairV(rec, 61) !== CUSTOM_WB) continue; v = String(KELVIN_AT0 + 100 * pairV(rec, f.off!)); }
    else if (f.kind === 'list') v = Array.from({ length: f.count! }, (_, i) => s8(rec[f.off! + i])).join(',');
    else v = String(s8(rec[f.off!]));
    out += ` ${PREFIX}:${f.name}="${v}"`;
  }
  return out;
}

/** The XMP packet of a JPEG (the APP1 segment that starts with the XAP header), or null. */
export function findXmp(file: Uint8Array): string | null {
  if (file.length < 4 || file[0] !== 0xff || file[1] !== 0xd8) return null;
  let i = 2;
  while (i + 4 <= file.length && file[i] === 0xff) {
    const marker = file[i + 1];
    if (marker === 0xda || marker === 0xd9) return null;
    const len = (file[i + 2] << 8) | file[i + 3], end = i + 2 + len;
    if (len < 2 || end > file.length) return null;
    if (marker === 0xe1 && len >= 2 + XAP.length && String.fromCharCode(...file.subarray(i + 4, i + 4 + XAP.length)) === XAP)
      return new TextDecoder('utf-8').decode(file.subarray(i + 4 + XAP.length, end));
    i = end;
  }
  return null;
}

const attr = (xml: string, name: string): string | null => {
  const m = new RegExp(`\\s${PREFIX}:${name}="([^"]*)"`).exec(xml);
  return m ? m[1] : null;
};
/** A whole number in the field's OM-3 range. A photo from another body (v2 cad:Body) is clamped to it, as the shared
 *  look format does (camera steps, each body clamps); an OM-3 photo out of range is refused. */
function whole(v: string, f: Field, clamp = false): number {
  if (!/^-?\d+$/.test(v.trim())) throw new Error(`The photo's ${PREFIX}:${f.name} is "${v}", not a whole number.`);
  const n = Number(v);
  if (clamp) return Math.max(lo(f), Math.min(hi(f), n));
  if (n < lo(f) || n > hi(f)) throw new Error(`The photo's ${PREFIX}:${f.name} is ${n}, outside ${lo(f)}..${hi(f)}.`);
  return n;
}

/** The `cad:` fields of an XMP packet (v1 or v2) -> the 88-byte record (a v1 photo: +64..+87 left 0), the film number,
 *  the name, the version and the body. Throws a plain message naming the field. */
export function readCad(xml: string): { rec: Uint8Array; film: number; name: string; version: number; body: string } {
  const rec = new Uint8Array(REC);
  const ver = attr(xml, 'Version');
  if (ver === null) throw new Error(`The photo's ${PREFIX}:Version is missing.`);
  if (ver !== '1' && ver !== String(VERSION)) throw new Error(`The photo's ${PREFIX}:Version is "${ver}"; this reader knows versions 1 and ${VERSION}.`);
  const version = Number(ver), body = version === 1 ? BODY : attr(xml, 'Body') ?? '', clamp = body !== BODY;
  let film = 0, name = '';
  for (const f of FIELDS) {
    if ((f.since ?? 1) > version) continue;                           // a v1 photo: no Body, no curves, mix, grain size, swap
    const v = attr(xml, f.name);
    if (v === null) {
      if (f.kind === 'look' || f.kind === 'wbkelvin') continue;      // only with a name / only with Custom WB
      throw new Error(`The photo's ${PREFIX}:${f.name} is missing.`);
    }
    if (f.kind === 'const') continue;                                // Version (checked above), Body (any body is read)
    else if (f.kind === 'look') name = v.slice(0, NAME_MAX);
    else if (f.kind === 'film') { film = whole(v, { name: 'Film', kind: 'num', ranges: { om3: [0, FILMS] } }); }
    else if (f.kind === 'list') {
      const parts = v.split(',');
      if (parts.length !== f.count) throw new Error(`The photo's ${PREFIX}:${f.name} needs ${f.count} numbers, it has ${parts.length}.`);
      parts.forEach((p, i) => { rec[f.off! + i] = whole(p, f, clamp) & 0xff; });
    } else if (f.kind === 'half') rec[f.off!] = codeOf(whole(v, f, clamp)) & 0xff;
    else if (f.kind === 'wbmode') pairPut(rec, f.off!, whole(v, f));
    else if (f.kind === 'wbkelvin') {
      const k = whole(v, f);
      if ((k - 2000) % 100) throw new Error(`The photo's ${PREFIX}:${f.name} is ${k}, not a multiple of 100.`);
      pairPut(rec, f.off!, (k - KELVIN_AT0) / 100);
    } else rec[f.off!] = whole(v, f, clamp) & 0xff;
  }
  return { rec, film, name, version, body };
}

/** v2: the record's +64..+87 into the look, as lookFromPhotoCode reads an om3.2 code's (om3.ts): curves and mix when
 *  not flat, the Film Grain strength and size when the look has grain, the Channel Swap when not Off. */
function applyExtras(l: Look, rec: Uint8Array) {
  const x = Array.from(rec.subarray(64, 85), s8);
  const rgb = { r: x.slice(0, 5), g: x.slice(5, 10), b: x.slice(10, 15) }, mix = x.slice(15, 21);
  if (x.slice(0, 15).some(Boolean)) l.rgb = rgb;
  if (mix.some(Boolean)) l.mix = mix;
  if (l.film_grain) {
    if (rec[85] >= 1 && rec[85] <= 5) setGrainStrength(l, rec[85]);
    if (rec[86] === 1 || rec[86] === 3) l.grain_size = rec[86];
  }
  const swap = parseSwap(rec[87]);
  if (swap) l.swap = swap;
}

/** A JPEG made by the patched camera -> its look and film number. Throws plain messages. */
export function lookFromPhoto(file: Uint8Array): { look: Look; film: number } {
  if (file.length < 4 || file[0] !== 0xff || file[1] !== 0xd8) throw new Error('This is not a JPEG photo.');
  const xml = findXmp(file);
  if (xml === null) throw new Error('There is no XMP in this photo (or the file is cut short).');
  // cad:Crop (the crop the photo was taken in, written with or without a look) is not a look field
  if (!new RegExp(`\\s${PREFIX}:(?!Crop=)\\w+="`).test(xml)) throw new Error('This photo has no Caduceus look in it.');
  const { rec, film, name, version } = readCad(xml);
  const look = lookFromRecord(rec.subarray(0, 64), name || 'Look', true);   // the record is v0.28's (split toning codes, +57..+62 set)
  if (version >= 2) applyExtras(look, rec);
  return { look, film };
}
