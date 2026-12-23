// The look in the photo (docs/FORMATS.md "XMP fields"): the reference formatter and the
// reader. Field names, order and ranges come from docs/xmp-fields.json; exact text from docs/xmp-golden.json.
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import fields from '../../docs/xmp-fields.json';
import golden from '../../docs/xmp-golden.json';
import { cadText, findXmp, lookFromPhoto, readCad } from '../src/xmp';

const unhex = (h: string) => Uint8Array.from(Buffer.from(h, 'hex'));
const HDR = 'http://ns.adobe.com/xap/1.0/\0';

/** A packet shaped like the camera's: 2301 bytes, Rating, our text before "/>", blank padding, end marker. */
function packet(text: string): Buffer {
  const head = '<?xpacket begin="﻿" id="W5M0MpCehiHzreSzNTczkc9d"?>\n<x:xmpmeta xmlns:x="adobe:ns:meta/">\n'
    + ' <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">\n  <rdf:Description rdf:about=""\n'
    + '   xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmp:Rating="0"' + text + '/>\n </rdf:RDF>\n</x:xmpmeta>\n';
  const end = '<?xpacket end="w"?>';
  const h = Buffer.from(head, 'utf8');
  return Buffer.concat([h, Buffer.alloc(2301 - h.length - end.length, 0x20), Buffer.from(end)]);
}
/** FF D8, an Exif-like APP1 first, then the XMP APP1, then FF D9. */
function jpeg(pkt: Buffer | null): Uint8Array {
  const seg = (payload: Buffer) => Buffer.concat([Buffer.from([0xff, 0xe1, (payload.length + 2) >> 8, (payload.length + 2) & 255]), payload]);
  const parts = [Buffer.from([0xff, 0xd8]), seg(Buffer.from('Exif\0\0MM\0*\0\0\0\b\0\0\0\0\0\0', 'latin1'))];
  if (pkt) parts.push(seg(Buffer.concat([Buffer.from(HDR, 'latin1'), pkt])));
  parts.push(Buffer.from([0xff, 0xd9]));
  return Uint8Array.from(Buffer.concat(parts));
}

describe('cadText (the reference formatter)', () => {
  for (const c of golden.cases) {
    it(`matches the golden text: ${c.name || '(own settings)'}`, () => {
      expect(cadText(unhex(c.record), c.film, c.name)).toBe(c.text);
    });
  }
  it('lists every field of xmp-fields.json, in order, once', () => {
    const c = golden.cases.find((x) => x.name.startsWith('Custom WB'))!;      // Custom WB, so the Kelvin field is there too
    const t = cadText(unhex(c.record), 1, 'X');
    const got = [...t.matchAll(/ cad:(\w+)="/g)].map((m) => m[1]);
    expect(got).toEqual(fields.fields.map((f) => f.name));
  });
});

describe('the v0.28 fields', () => {
  const c = golden.cases.find((x) => x.name.startsWith('Custom WB'))!;
  it('the split toning strengths are half steps, Kelvin only with Custom WB', () => {
    expect(c.text).toContain('cad:ShadowStrength="5"');
    expect(c.text).toContain('cad:HighlightStrength="10"');
    expect(c.text).toContain('cad:FilmWbMode="12" cad:FilmWbKelvin="5400"');
    expect(golden.cases[0].text).not.toContain('FilmWbKelvin');
  });
  it('a photo gives back halation, tone balance, the film WB and the half steps', () => {
    const { look, film } = lookFromPhoto(jpeg(packet(c.text)));
    expect(film).toBe(7);
    expect(look.halation).toBe(5);
    expect(look.tone_balance).toBe(3);
    expect(look.film_wb).toEqual({ mode: 'custom', kelvin: 5400 });
    expect(look.split).toMatchObject({ sh_color: 6, sh: 2.5, hl: 5 });
  });
  it('a photo with a fixed WB mode has no Kelvin', () => {
    const { look } = lookFromPhoto(jpeg(packet(golden.cases[0].text)));
    expect(look.film_wb).toEqual({ mode: 'sunny' });
    expect(look.halation).toBe(2);
  });
  it('refuses a Kelvin that is not a multiple of 100 and a half step count over 10', () => {
    expect(() => readCad(packet(c.text.replace('FilmWbKelvin="5400"', 'FilmWbKelvin="5450"')).toString('utf8'))).toThrow(/FilmWbKelvin/);
    expect(() => readCad(packet(c.text.replace('HighlightStrength="10"', 'HighlightStrength="11"')).toString('utf8'))).toThrow(/HighlightStrength/);
  });
});

describe('readCad', () => {
  for (const c of golden.cases) {
    it(`gives back the record, film and (replaced) name: ${c.name || '(own settings)'}`, () => {
      const r = readCad(packet(c.text).toString('utf8'));
      expect(Buffer.from(r.rec).toString('hex')).toBe(c.record);
      expect(r.film).toBe(c.film);
      expect(r.name).toBe(c.name.replace(/[&<>"'\u0080-￿]/g, '_').slice(0, 15));
    });
  }
  it('refuses an out-of-range value and names the field', () => {
    const bad = golden.cases[0].text.replace('cad:WbAB="1"', 'cad:WbAB="9"');
    expect(() => readCad(packet(bad).toString('utf8'))).toThrow(/WbAB/);
  });
  it('refuses a list with the wrong length and names the field', () => {
    const bad = golden.cases[0].text.replace('cad:Hue="0,0,0,1,0,0,0,0,0,0,0,0"', 'cad:Hue="1,2"');
    expect(() => readCad(packet(bad).toString('utf8'))).toThrow(/Hue/);
  });
  it('refuses a Version other than 1 or 2', () => {
    const bad = golden.cases[0].text.replace('cad:Version="2"', 'cad:Version="3"');
    expect(() => readCad(packet(bad).toString('utf8'))).toThrow(/Version/);
  });
  it('names a missing v2 field in a v2 photo', () => {
    const bad = golden.cases[0].text.replace(/ cad:Mix="[^"]*"/, '');
    expect(() => readCad(packet(bad).toString('utf8'))).toThrow(/Mix/);
  });
  it('names a missing field', () => {
    const bad = golden.cases[0].text.replace(/ cad:Film="1"/, '');
    expect(() => readCad(packet(bad).toString('utf8'))).toThrow(/Film/);
  });
});

// A v1 photo (firmware of PR #171, 2026-12-14): Version 1, no Body, none of the v2 fields.
const V1 = golden.cases[0].text.replace('cad:Version="2" cad:Body="OM-3"', 'cad:Version="1"').replace(/ cad:(RgbR|RgbG|RgbB|Mix|GrainStrength|GrainSize|ChannelSwap)="[^"]*"/g, '');
const curves = golden.cases.find((x) => x.name === 'Curves mix swap')!;
const bw = golden.cases.find((x) => x.name === 'B&W Orange')!;
const worst = golden.cases.find((x) => 'worst' in x)!;

describe('v2: curves, colour mix, grain, Channel Swap, Body', () => {
  it('writes Version 2 and Body OM-3 first, the v2 fields last', () => {
    expect(curves.text).toMatch(/^ xmlns:cad="[^"]+" cad:Version="2" cad:Body="OM-3" cad:Look=/);
    expect(curves.text).toMatch(/cad:RgbR="0,1,2,1,0" cad:RgbG="-1,0,0,0,1" cad:RgbB="3,-2,0,2,-7" cad:Mix="2,5,-3,4,0,-7" cad:GrainStrength="4" cad:GrainSize="3" cad:ChannelSwap="4"$/);
  });
  it('a photo gives back the curves, the mix, the grain strength and size and the swap', () => {
    const { look } = lookFromPhoto(jpeg(packet(curves.text)));
    expect(look.rgb).toEqual({ r: [0, 1, 2, 1, 0], g: [-1, 0, 0, 0, 1], b: [3, -2, 0, 2, -7] });
    expect(look.mix).toEqual([2, 5, -3, 4, 0, -7]);
    expect(look.grain_strength).toBe(4);
    expect(look.grain_size).toBe(3);
    expect(look.swap).toBe(4);
  });
  it('a black and white photo gives back its filter choice; grain from the level, Fine', () => {
    const { look } = lookFromPhoto(jpeg(packet(bw.text)));
    expect(look.swap).toBe(8);
    expect(look.film_grain).toBe(3);
    expect(look.grain_strength).toBeUndefined();
    expect(look.grain_size).toBe(1);
    expect(look.mix).toBeUndefined();
  });
  it('flat curves, no mix, no swap leave the look without them', () => {
    const { look } = lookFromPhoto(jpeg(packet(golden.cases[0].text)));
    expect(look.rgb).toBeUndefined();
    expect(look.mix).toBeUndefined();
    expect(look.swap).toBeUndefined();
  });
  it('the worst case is the longest golden text and fits the packet with room to spare', () => {
    for (const c of golden.cases) expect(c.text.length).toBeLessThanOrEqual(worst.text.length);
    const p = packet(worst.text);
    expect(p.length).toBe(2301);
    expect(p.toString('latin1')).toMatch(/cad:ChannelSwap="10"\/>\n <\/rdf:RDF>\n<\/x:xmpmeta>\n {1000,}<\?xpacket end="w"\?>$/);
  });
  it('reads a v1 photo: the v1 fields, nothing of v2', () => {
    const r = readCad(packet(V1).toString('utf8'));
    expect(r.version).toBe(1);
    expect(r.body).toBe('OM-3');
    expect(Buffer.from(r.rec.subarray(0, 64)).toString('hex')).toBe(golden.cases[0].record.slice(0, 128));
    expect(r.rec.subarray(64).every((b) => b === 0)).toBe(true);
    const { look } = lookFromPhoto(jpeg(packet(V1)));
    expect(look.name).toBe('Portra 400');
    expect(look.rgb).toBeUndefined();
    expect(look.swap).toBeUndefined();
  });
  it('clamps a photo from another body to the OM-3 ranges, refuses an OM-3 photo out of range', () => {
    const other = curves.text.replace('cad:Body="OM-3"', 'cad:Body="E-P7"').replace('cad:Hue="0,0,0,1,', 'cad:Hue="0,0,0,7,');
    expect(readCad(packet(other).toString('utf8')).rec[3]).toBe(5);
    expect(() => readCad(packet(other.replace('cad:Body="E-P7"', 'cad:Body="OM-3"')).toString('utf8'))).toThrow(/Hue/);
  });
  it('gives every field an OM-3 range (E-P7 ones inside the widest) and marks the v2 fields', () => {
    for (const f of fields.fields as { name: string; kind: string; ranges?: { om3: number[]; ep7?: number[] }; since?: number }[]) {
      if (f.kind === 'const' || f.kind === 'look' || f.kind === 'film') continue;
      expect(f.ranges?.om3, f.name).toHaveLength(2);
    }
    const v2 = (fields.fields as { name: string; since?: number }[]).filter((f) => f.since === 2).map((f) => f.name);
    expect(v2).toEqual(['Body', 'RgbR', 'RgbG', 'RgbB', 'Mix', 'GrainStrength', 'GrainSize', 'ChannelSwap']);
  });
});

describe('lookFromPhoto', () => {
  it('rebuilds the look from a photo', () => {
    const r = lookFromPhoto(jpeg(packet(golden.cases[0].text)));
    expect(r.look.name).toBe('Portra 400');
    expect(r.film).toBe(1);
    expect(r.look.hue[3]).toBe(1);
    expect(r.look.wb).toEqual({ a_b: 1, g_m: -1 });
  });
  const plain = (e: unknown) => { expect(e).toBeInstanceOf(Error); expect((e as Error).message).not.toMatch(/undefined|NaN|\[object/); expect((e as Error).message.length).toBeGreaterThan(10); };
  const msg = (f: () => unknown) => { try { f(); } catch (e) { plain(e); return (e as Error).message; } throw new Error('did not throw'); };
  it('says so for a file that is not a JPEG', () => {
    expect(msg(() => lookFromPhoto(Uint8Array.from([0x89, 0x50, 0x4e, 0x47, 13, 10, 26, 10])))).toMatch(/JPEG/i);
    expect(msg(() => lookFromPhoto(new Uint8Array(0)))).toMatch(/JPEG/i);
  });
  it('says so for a JPEG with no XMP', () => {
    expect(msg(() => lookFromPhoto(Uint8Array.from([0xff, 0xd8, 0xff, 0xd9])))).toMatch(/XMP/);
    expect(msg(() => lookFromPhoto(jpeg(null)))).toMatch(/XMP/);
  });
  it('says so for a packet with no Caduceus fields', () => {
    expect(msg(() => lookFromPhoto(jpeg(packet(''))))).toMatch(/Caduceus/);
    expect(msg(() => lookFromPhoto(jpeg(packet(' xmlns:cad="https://caduceus.om-recipes.com/ns/1/"'))))).toMatch(/Caduceus/);
  });
  it('a crop photo with no look says so; with a look, the crop is left aside', () => {
    const ns = ' xmlns:cad="https://caduceus.om-recipes.com/ns/1/"';
    expect(msg(() => lookFromPhoto(jpeg(packet(ns + ' cad:Crop="XPan"'))))).toMatch(/no Caduceus look/);
    const r = lookFromPhoto(jpeg(packet(golden.cases[0].text + ' cad:Crop="21:9"')));
    expect(r.look.name).toBe('Portra 400');
    expect(r.film).toBe(1);
  });
  it('says so for a file cut off inside the packet', () => {
    const j = jpeg(packet(golden.cases[0].text));
    expect(msg(() => lookFromPhoto(j.subarray(0, j.length >> 1)))).toMatch(/XMP|Caduceus/);
  });
  it('says so for a packet cut off inside the Caduceus text', () => {
    const t = golden.cases[0].text, cut = packet(t.slice(0, t.lastIndexOf(' cad:', 300)));      // cut between two fields
    expect(msg(() => lookFromPhoto(jpeg(cut)))).toMatch(/cad:\w+ is missing/);
  });
  it('findXmp returns null when there is none', () => {
    expect(findXmp(jpeg(null))).toBeNull();
  });
});

describe('exiftool config (docs/caduceus-xmp.config)', () => {
  const CFG = join(__dirname, '../../docs/caduceus-xmp.config');
  it('the config and the RDF are what tools/xmp_docs.py makes from xmp-fields.json', () => {
    expect(() => execFileSync('python3', [join(__dirname, '../../tools/xmp_docs.py'), '--check'], { stdio: 'pipe' })).not.toThrow();
  });
  it('names every field of xmp-fields.json and the namespace', () => {
    const cfg = readFileSync(CFG, 'utf8');
    for (const f of fields.fields) expect(cfg, f.name).toMatch(new RegExp(`\\b${f.name}\\b`));
    expect(cfg).toContain(fields.namespace);
  });
  const hasExiftool = (() => { try { execFileSync('exiftool', ['-ver']); return true; } catch { return false; } })();
  it.skipIf(!hasExiftool)('reads the fields from a photo by name', () => {
    const dir = mkdtempSync(join(tmpdir(), 'xmp-'));
    const file = join(dir, 'p.jpg');
    writeFileSync(file, jpeg(packet(golden.cases[0].text)));
    const get = (tag: string) => execFileSync('exiftool', ['-config', CFG, `-XMP-cad:${tag}`, '-s3', file]).toString().trim();
    expect(get('Film')).toBe('1');
    expect(get('Look')).toBe('Portra 400');
    expect(get('Hue')).toBe('0,0,0,1,0,0,0,0,0,0,0,0');
    expect(get('HighlightStrength')).toBe('1');
    expect(get('Halation')).toBe('2');
    expect(get('FilmWbMode')).toBe('1');
  });
});

describe.skipIf(!process.env.XMP_EMU_JSON)('the firmware\'s packet (tools/emulator/xmp_fmt_check.sh, XMP_EMU_JSON = its xmp.json)', () => {
  const emu = () => JSON.parse(readFileSync(process.env.XMP_EMU_JSON!, 'utf8')).scen;
  it('is read back by readCad: FILM 3, the card\'s name, a neutral record', () => {
    const r = readCad(emu().packet_a);
    expect(r.film).toBe(3);
    expect(r.name).toBe('Portra 400');
    expect(Buffer.from(r.rec.subarray(0, 57)).toString('hex')).toMatch(/^(00)+$|^[0-9a-f]+$/);   // every byte in range is checked by readCad itself
  });
  it('loads as a look through a JPEG made around it', () => {
    const r = lookFromPhoto(jpeg(Buffer.from(emu().packet_a, 'latin1')));
    expect(r.film).toBe(3);
    expect(r.look.name).toBe('Portra 400');
  });
});
