// LUT / Lightroom preset -> OM-3 film. All grades here are made up for the test (no real LUTs or presets).
import { describe, expect, it } from 'vitest';
import { deflateSync } from 'node:zlib';
import { renderColours } from '../src/camcolour';
import { toAdobeStandard } from '../src/lrprofile';
import { blankLook } from '../src/pack';
import { lrPreset } from '../src/presetexport';
import { blankFitLook, cubeApply, decodeAdobeB85, fitLook, hsvToRgb, lab, lightroomExtras, lightroomProfileName, lightroomTable, lightroomTransform, looksLikeLog, parseCube, parseLightroom, renderSamples, rgbToHsv, testColours, type RGB, type Transform } from '../src/convert';

/** A .cube text of `tf` at size n. */
function makeCube(tf: Transform, n = 17, title = 'Test warm'): string {
  const lines = [`TITLE "${title}"`, `LUT_3D_SIZE ${n}`];
  for (let b = 0; b < n; b++) for (let g = 0; g < n; g++) for (let r = 0; r < n; r++) {
    const o = tf([r / (n - 1), g / (n - 1), b / (n - 1)]);
    lines.push(o.map((v) => v.toFixed(6)).join(' '));
  }
  return lines.join('\n');
}
const warmFaded: Transform = ([r, g, b]) => {
  const [h, s, v] = rgbToHsv([r, g, b]);
  const c = hsvToRgb(h, s * 0.75, v);
  return [Math.min(1, c[0] * 1.06 + 0.03), Math.min(1, c[1] * 1.0 + 0.03), Math.min(1, c[2] * 0.9 + 0.05)];
};
const dE = (a: RGB, b: RGB) => { const x = lab(a), y = lab(b); return Math.hypot(x[0] - y[0], x[1] - y[1], x[2] - y[2]); };

describe('.cube', () => {
  it('reads and applies a 3D LUT (identity and a grade)', () => {
    const id = parseCube(makeCube((c) => c, 9, 'Identity'));
    expect(id.size).toBe(9); expect(id.title).toBe('Identity');
    for (const c of [[0.1, 0.5, 0.9], [0.33, 0.66, 0.2]] as RGB[]) expect(dE(cubeApply(id, c), c)).toBeLessThan(0.5);
    const w = parseCube(makeCube(warmFaded));
    for (const c of [[0.8, 0.3, 0.2], [0.2, 0.5, 0.8], [0.5, 0.5, 0.5]] as RGB[]) expect(dE(cubeApply(w, c), warmFaded(c))).toBeLessThan(1.5);
  });
  it('reads a 1D LUT and DOMAIN lines', () => {
    const one = parseCube('LUT_1D_SIZE 3\nDOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n0 0 0\n0.6 0.5 0.4\n1 1 1\n');
    expect(cubeApply(one, [0.5, 0.5, 0.5]).map((v) => +v.toFixed(2))).toEqual([0.6, 0.5, 0.4]);
  });
  it('refuses a file without a size', () => { expect(() => parseCube('0 0 0\n1 1 1')).toThrow(/LUT_3D_SIZE/); });
  it('spots Log LUTs by name and by effect', () => {
    expect(looksLikeLog('SLog3 to Rec709', (c) => c)).toBe(true);
    expect(looksLikeLog('Warm Fade', warmFaded)).toBe(false);
    const harsh: Transform = (c) => c.map((v) => Math.min(1, Math.max(0, (v - 0.5) * 2.6 + 0.5))) as RGB;
    expect(looksLikeLog('Grade', (c) => { const [h, s, v] = rgbToHsv(harsh(c)); return hsvToRgb(h, Math.min(1, s * 2), v); })).toBe(true);
  });
  it('fits a warm, faded LUT closer than the camera\'s normal look', async () => {
    const r = await fitLook((c) => cubeApply(parseCube(makeCube(warmFaded)), c), 'Warm fade');
    expect(r.after).toBeLessThan(r.before * 0.6);
    expect(r.look.wb && r.look.wb.a_b).toBeGreaterThan(0);                // warmer
    // less saturated (through the colour wheel or, since v0.30, the Color Mix): the film's colours, not its sliders
    const ring = [0, 60, 120, 180, 240, 300].map((hh) => hsvToRgb(hh, 0.7, 0.7));
    const strip = { width: ring.length, height: 1, data: new Uint8ClampedArray(ring.flatMap((c) => [...c.map((v) => v * 255 + 0.5), 255])) };
    const satOf = (cs: RGB[]) => cs.reduce((a, c) => a + rgbToHsv(c)[1], 0) / cs.length;
    expect(satOf(renderSamples(r.look, strip))).toBeLessThan(satOf(renderSamples(blankFitLook('Normal'), strip)) - 0.05);
    expect(r.look.lens_correction).toBeUndefined();                        // the film keeps the camera's own corners
  });
});

describe('fitting', () => {
  it('renders the test colours without the lens corners, so the greys keep their brightness', () => {
    // The corners darken the ends of the 1-pixel strip; the greys sit at one end (grey 0.98 came out L* 92.7, not 98.2),
    // and the fitter then brightened every imported film to make up for it.
    const { rgb } = testColours();
    const data = new Uint8ClampedArray(rgb.length * 4);
    rgb.forEach((c, i) => { data[i * 4] = c[0] * 255 + 0.5; data[i * 4 + 1] = c[1] * 255 + 0.5; data[i * 4 + 2] = c[2] * 255 + 0.5; data[i * 4 + 3] = 255; });
    const got = renderSamples(blankFitLook('Blank'), { width: rgb.length, height: 1, data });
    for (let i = 0; i < 12; i++) expect(Math.abs(lab(got[i])[0] - lab(rgb[i])[0])).toBeLessThan(1);
  });
});

const XMP = `<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
 <rdf:Description rdf:about="" xmlns:crs="http://ns.adobe.com/camera-raw-settings/1.0/"
   crs:PresetType="Normal" crs:Version="15.0" crs:IncrementalTemperature="+15" crs:Contrast2012="-20"
   crs:Shadows2012="+25" crs:SaturationAdjustmentBlue="-40" crs:HueAdjustmentGreen="-30"
   crs:SplitToningShadowHue="200" crs:SplitToningShadowSaturation="20" crs:SplitToningHighlightHue="40"
   crs:SplitToningHighlightSaturation="25" crs:GrainAmount="30" crs:PostCropVignetteAmount="-25" crs:Dehaze="10">
  <crs:Name><rdf:Alt><rdf:li xml:lang="x-default">Test Cool Shadows</rdf:li></rdf:Alt></crs:Name>
  <crs:ToneCurvePV2012><rdf:Seq><rdf:li>0, 20</rdf:li><rdf:li>128, 128</rdf:li><rdf:li>255, 240</rdf:li></rdf:Seq></crs:ToneCurvePV2012>
 </rdf:Description></rdf:RDF></x:xmpmeta>`;
const LRT = `s = {
	id = "0000", internalName = "Test Old Preset", title = "Test Old Preset", type = "Develop",
	value = { settings = { Exposure2012 = 0.2, Vibrance = -20, HueAdjustmentRed = 10, ToneCurvePV2012 = { 0, 0, 64, 50, 255, 255, }, }, uuid = "x", },
	version = 0,
}`;

describe('Lightroom presets', () => {
  it('reads an .xmp preset', () => {
    const p = parseLightroom(XMP, 'x.xmp');
    expect(p.name).toBe('Test Cool Shadows');
    expect(p.s.IncrementalTemperature).toBe(15); expect(p.s.SaturationAdjustmentBlue).toBe(-40);
    expect(p.curves.ToneCurvePV2012).toEqual([[0, 20], [128, 128], [255, 240]]);
    const ex = lightroomExtras(p);
    expect(ex.look.film_grain).toBe(1); expect(ex.look.vignette).toBe(-1);
    expect(ex.dropped).toContain('Dehaze');
  });
  it('reads an .lrtemplate preset', () => {
    const p = parseLightroom(LRT, 'old.lrtemplate');
    expect(p.name).toBe('Test Old Preset');
    expect(p.s.Exposure2012).toBe(0.2); expect(p.s.Vibrance).toBe(-20);
    expect(p.curves.ToneCurvePV2012).toEqual([[0, 0], [64, 50], [255, 255]]);
  });
  it('approximates the preset: faded blacks, warmer, bluer shadows, less blue', () => {
    const tf = lightroomTransform(parseLightroom(XMP));
    expect(tf([0, 0, 0])[1]).toBeGreaterThan(0.05);                         // the curve lifts black
    const grey = tf([0.75, 0.75, 0.75]); expect(grey[0]).toBeGreaterThan(grey[2]);   // warmer highlights
    const [, s] = rgbToHsv(tf(hsvToRgb(230, 0.8, 0.7))); expect(s).toBeLessThan(0.8);
  });
  it('fits a preset closer than the camera\'s normal look', async () => {
    const r = await fitLook(lightroomTransform(parseLightroom(XMP)), 'Cool shadows');
    expect(r.after).toBeLessThan(r.before * 0.7);
  });
  it('names the preset by its own name, not by its profile\'s', () => {
    const look = '<crs:Look><rdf:Description crs:Name="Adobe Color"/></crs:Look>';
    const p = parseLightroom(XMP.replace('<crs:Name>', `${look}<crs:Name>`));
    expect(p.name).toBe('Test Cool Shadows'); expect(p.look).toBe('Adobe Color');
  });
  it('turns a slider preset we export back into the film\'s colours', () => {
    const film = blankLook('colour', 'x'); film.hue[1] = 3; film.sat[6] = -3; film.light[10] = 2;
    const tf = lightroomTransform(parseLightroom(lrPreset(film)));
    // Lightroom's Hue slider turns a pale colour almost fully, the camera's in proportion to its chroma: a pale colour
    // can't get all the way, so each colour gets closer and the colours together get at least twice as close
    let none = 0, preset = 0;
    for (const h of [20, 40, 90, 130, 215, 240]) {
      const c = hsvToRgb(h, 0.55, 0.65), want = renderColours(film, Float32Array.from(c));
      const off = (x: ArrayLike<number>) => Math.hypot(...lab([...Array.from(x)] as RGB).map((v, i) => v - lab([want[0], want[1], want[2]])[i]));
      expect(off(tf(c))).toBeLessThan(Math.max(1, off(c)));
      none += off(c); preset += off(tf(c));
    }
    expect(preset).toBeLessThan(none / 2);
  });
  it('a preset on Adobe Standard starts from Adobe Standard\'s colours', () => {
    const on = XMP.replace('crs:Version', 'crs:CameraProfile="Adobe Standard" crs:Version'), c: RGB = [0.7, 0.3, 0.25];
    const a = lightroomTransform(parseLightroom(on))(c), b = lightroomTransform(parseLightroom(XMP))(toAdobeStandard(c));
    a.forEach((v, i) => expect(v).toBeCloseTo(b[i], 5));
  });
  it('reads the colour grading\'s shadow and highlight colours from the SplitToning keys (Lightroom 10 on)', () => {
    // Lightroom 10+ writes the shadow / highlight wheels' colour as SplitToning*, and only the mid-tones, global and
    // brightness as ColorGrade*. Before the fix, any ColorGrade value (here the mid-tone hue 360) made the importer read
    // ColorGradeHighlightHue / Sat, which don't exist, and the cool highlights were lost.
    const cg = `<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
 <rdf:Description rdf:about="" xmlns:crs="http://ns.adobe.com/camera-raw-settings/1.0/" crs:Version="18.0"
   crs:SplitToningShadowHue="30" crs:SplitToningShadowSaturation="0" crs:SplitToningHighlightHue="180"
   crs:SplitToningHighlightSaturation="40" crs:SplitToningBalance="0" crs:ColorGradeMidtoneHue="360" crs:ColorGradeMidtoneSat="0"
   crs:ColorGradeHighlightLum="-20" crs:ColorGradeBlending="50"/></rdf:RDF></x:xmpmeta>`;
    const c = lightroomTransform(parseLightroom(cg))([0.8, 0.8, 0.8]);
    expect(c[1] - c[0]).toBeGreaterThan(0.03); expect(c[2] - c[0]).toBeGreaterThan(0.03);   // cyan highlights
  });
});

describe('RGB curves and Color Mix in the fit (v0.30)', () => {
  // each channel bent on its own, black and white kept: warm mid-tones with neutral whites, which WB can't do
  const bent: Transform = ([r, g, b]) => [r ** 0.8, g, b ** 1.25];
  it('fits a grade that bends each channel, the RGB curves never making it worse', async () => {
    // Whether the step-by-step search reaches the curves here depends on its path (2026-12-17: it stops at a WB shift
    // and split toning, 1.82, while one red step on another start gives 1.21).
    const r = await fitLook(bent, 'Bent');
    if (r.look.rgb) expect(Math.max(...r.look.rgb.r, ...r.look.rgb.b.map((x) => -x))).toBeGreaterThan(0);   // red up or blue down
    expect(r.after).toBeLessThan(r.before * 0.5);
    const off = await fitLook(bent, 'Bent', undefined, { curves: false });   // older firmware: as before, no curves or mix
    expect(off.look.rgb).toBeUndefined(); expect(off.look.mix).toBeUndefined();
    expect(r.after).toBeLessThanOrEqual(off.after);
  });
  it('fits a grade that needs no WB shift', async () => {
    const r = await fitLook(([r, g, b]) => [0.05 + 0.9 * r, 0.05 + 0.9 * g, 0.05 + 0.9 * b], 'Faded');
    expect(r.after).toBeLessThan(r.before);
  });
});

// ---- Lightroom colour tables (crs:RGBTable): creative profiles and film presets keep their colours there
const B85A = '0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ.-:+=^!/*?`\'|()[]{}@%$#';
function encB85(b: Uint8Array): string {
  let s = '';
  for (let i = 0; i < b.length; i += 4) {
    const n = Math.min(4, b.length - i);
    let x = 0;
    for (let k = n - 1; k >= 0; k--) x = x * 256 + b[i + k];
    for (let k = 0; k <= n; k++) { s += B85A[x % 85]; x = Math.floor(x / 85); }
  }
  return s;
}
/** A made-up 3-D table: `f` gives each point's colour (0..1), stored as Camera Raw stores it. */
function tableXmp(div: number, f: (r: number, g: number, b: number) => number[], primaries = 0, gamma = 1, extra = ''): string {
  const n = div ** 3 * 3, buf = new DataView(new ArrayBuffer(16 + 2 * n + 28));
  [1, 1, 3, div].forEach((v, i) => buf.setUint32(4 * i, v, true));
  let o = 16;
  for (let r = 0; r < div; r++) for (let g = 0; g < div; g++) for (let b = 0; b < div; b++) {
    const out = f(r / (div - 1), g / (div - 1), b / (div - 1));
    [r, g, b].forEach((k, c) => { buf.setUint16(o, (Math.round(out[c] * 65535) - Math.round((k * 65535) / (div - 1))) & 0xffff, true); o += 2; });
  }
  buf.setUint32(o, primaries, true); buf.setUint32(o + 4, gamma, true); buf.setFloat64(o + 12, 0, true); buf.setFloat64(o + 20, 2, true);
  const raw = new Uint8Array(buf.buffer), z = deflateSync(raw), all = new Uint8Array(4 + z.length);
  new DataView(all.buffer).setUint32(0, raw.length, true); all.set(z, 4);
  return `<x:xmpmeta><rdf:RDF><rdf:Description xmlns:crs="http://ns.adobe.com/camera-raw-settings/1.0/" crs:PresetType="Look" crs:RGBTable="ABC123" crs:Table_ABC123="${encB85(all)}"${extra}/></rdf:RDF></x:xmpmeta>`;
}

describe('Lightroom colour tables', () => {
  it('decodes Adobe\'s base 85 text', () => {
    const b = new Uint8Array([0, 1, 2, 250, 255, 7, 99, 128, 3]);
    expect([...decodeAdobeB85(encB85(b))]).toEqual([...b]);
  });
  it('reads a table and applies it', async () => {
    const x = tableXmp(9, (r, g, b) => [1 - r, 1 - g, 1 - b]);   // a negative
    const t = await lightroomTable(x);
    expect(t).toMatchObject({ dims: 3, div: 9, primaries: 0, gamma: 1, amount: 1 });
    const tf = lightroomTransform({ ...parseLightroom(x, 'neg.xmp'), table: t! });
    tf([0.2, 0.5, 0.9]).forEach((v, i) => expect(v).toBeCloseTo([0.8, 0.5, 0.1][i], 2));
  });
  it('leaves colours alone with a do-nothing table in another colour space (Adobe RGB, gamma 2.2)', async () => {
    const t = await lightroomTable(tableXmp(17, (r, g, b) => [r, g, b], 1, 3));
    const tf = lightroomTransform({ ...parseLightroom(tableXmp(2, (r, g, b) => [r, g, b]), 'x.xmp'), table: t! });
    for (const c of [[0.2, 0.5, 0.9], [0.8, 0.3, 0.1], [0.5, 0.5, 0.5]] as [number, number, number][]) tf(c).forEach((v, i) => expect(v).toBeCloseTo(c[i], 1));
  });
  it('mixes by the preset\'s Amount', async () => {
    const x = tableXmp(5, () => [1, 1, 1]).replace('/></rdf:RDF>', '><crs:Look><rdf:Description crs:Name="Mine" crs:Amount="0.5"/></crs:Look></rdf:Description></rdf:RDF>');
    const t = await lightroomTable(x);
    expect(t?.amount).toBe(0.5);
  });
  it('names the profile a preset uses but doesn\'t carry', () => {
    const stub = '<rdf:Description crs:PresetType="Normal"><crs:Look><rdf:Description crs:Name="Some Film" crs:Amount="1" crs:Stubbed="True"/></crs:Look></rdf:Description>';
    expect(lightroomProfileName(stub)).toBe('Some Film');
    expect(lightroomProfileName(stub.replace('Some Film', 'Adobe Color'))).toBe('');
    expect(lightroomProfileName(tableXmp(2, (r, g, b) => [r, g, b]))).toBe('');
  });
  it('refuses a damaged table', async () => {
    await expect(lightroomTable(tableXmp(5, (r, g, b) => [r, g, b]).replace(/Table_ABC123="(.{40})/, 'Table_ABC123="$1zzzz'))).rejects.toThrow(/damaged/);
  });
});
