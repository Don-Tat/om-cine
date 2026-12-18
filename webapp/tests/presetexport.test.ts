// Films as Lightroom presets and Capture One styles: read back with LookLab's own importers. Made-up films.
import { describe, expect, it } from 'vitest';
import { parseCaptureOne, parseLightroom } from '../src/convert';
import { blankLook, type Look } from '../src/pack';
import { lightroomHsl } from '../src/camcolour';
import { FILMS, filmLook } from '../src/om3films';
import { renderLook } from '../src/preview';
import { c1Style, extras, fromExtras, lightroomZip, lrHsl, lrPreset, lrProfilePreset } from '../src/presetexport';
import { lrProfile } from '../src/lrprofile';
import { setGrainStrength } from '../src/om3';

const film = (): Look => {
  const l = blankLook('colour', 'Test & Film');
  l.sat[3] = 4;                                    // Red stronger (UI order: Yellow, Orange, Orange-red, Red, ...)
  l.tone = { ...l.tone, shadows: 2, highlights: -2 };
  l.rgb = { r: [1, 1, 2, 2, 3], g: [0, 0, 0, 0, 0], b: [0, -1, 0, 1, 1] };
  l.mix = [1, 2, 0, 0, -1, 0];
  l.split = { sh_color: 6, sh: 2, hl_color: 1, hl: 1.5 };
  l.tone_balance = 2;
  l.film_grain = 2;
  l.vignette = -2;
  l.film_wb = { mode: 'shade' };
  return l;
};

describe('Lightroom preset', () => {
  const x = lrPreset(film(), 'Test folder'), p = parseLightroom(x, 'x.xmp');
  it('reads back with its name, folder and Camera Natural', () => {
    expect(p.name).toBe('Test & Film');
    expect(x).toContain('<rdf:li xml:lang="x-default">Test folder</rdf:li>');
    expect(p.strings.CameraProfile).toBe('Camera Natural');
    expect(x).toMatch(/<crs:Look\s+crs:Name=""\/>/);          // no profile left on from before
  });
  it('carries the colours: a stronger red reads as a stronger Red band', () => {
    expect(p.s.SaturationAdjustmentRed).toBeGreaterThanOrEqual(4);
    expect(Math.abs(p.s.SaturationAdjustmentBlue)).toBeLessThan(5);
    const flat = lrHsl(blankLook('colour', 'x'));
    expect([...flat.hue, ...flat.sat, ...flat.lum].every((v) => v === 0)).toBe(true);
  });
  it('carries the curves, split toning, grain, vignette and the WB mode', () => {
    expect(p.curves.ToneCurvePV2012.length).toBeGreaterThan(2);
    const at = (c: [number, number][], x: number) => c.reduce((m, q) => (Math.abs(q[0] - x) < Math.abs(m[0] - x) ? q : m));
    const [r, g, b] = ['Red', 'Green', 'Blue'].map((c) => p.curves[`ToneCurvePV2012${c}`]);
    expect(at(b, 70)[1]).toBeGreaterThan(at(r, 70)[1]);                                  // shadows towards blue
    expect(at(r, 190)[1]).toBeGreaterThan(at(g, 190)[1]);                                // highlights towards orange
    expect(at(g, 190)[1]).toBeGreaterThan(at(b, 190)[1]);
    // in the curves and the HSL sliders, so not a second time here
    for (const k of ['SplitToningShadowSaturation', 'SplitToningHighlightSaturation', 'RedSaturation', 'BlueHue']) expect(p.s[k]).toBe(0);
    expect(p.s.GrainAmount).toBeGreaterThan(0);
    expect(p.s.PostCropVignetteAmount).toBeLessThan(0);                                   // darker corners
    expect(p.s.Temperature).toBe(7500);
  });
});

describe('Lightroom preset against the camera', () => {
  const one = (f: (l: Look) => void) => { const l = blankLook('colour', 'x'); f(l); return l; };
  it('turns a colour the way the camera does', () => {            // camera Hue + turns orange to red, Lightroom + to yellow
    expect(lrHsl(one((l) => { l.hue[1] = 3; })).hue[1]).toBeLessThan(-20);
    expect(lrHsl(one((l) => { l.hue[1] = -3; })).hue[1]).toBeGreaterThan(20);
  });
  it('leaves less colour difference than no sliders, for every film without a Channel Swap', () => {   // HSL sliders can't swap channels
    for (const f of FILMS.filter((x) => !x.swap)) {
      const { before, after } = lightroomHsl(filmLook(f));
      expect(after, f.name).toBeLessThan(before * 0.75);
    }
  });
  it('carries Color Mix in the HSL sliders', () => {
    const mix = lightroomHsl(one((l) => { l.mix = [0, 4, 0, 0, 0, 0]; }));
    expect(mix.hsl.sat[0]).toBeGreaterThan(0);
    expect(mix.after).toBeLessThan(mix.before * 0.75);
  });
  it('carries the WB shift in the curves', () => {
    const warm = parseLightroom(lrPreset(one((l) => { l.wb = { a_b: 4, g_m: 0 }; })), 'x.xmp').curves;
    expect(warm.ToneCurvePV2012Red[6][1]).toBeGreaterThan(128);
    expect(warm.ToneCurvePV2012Blue[6][1]).toBeLessThan(128);
  });
  it('greys come out as in the preview: tone, split toning and RGB curves', () => {
    const l = one((q) => { q.tone = { ...q.tone, shadows: -3, whites: 2 }; q.advice = { contrast: 1 }; q.split = { sh_color: 6, sh: 3, hl_color: 1, hl: 2 };
      q.rgb = { r: [1, 1, 2, 2, 3], g: [0, 0, 0, 0, 0], b: [0, -1, 0, 1, 1] }; });
    const c = parseLightroom(lrPreset(l), 'x.xmp').curves;
    const on = (pts: [number, number][], x: number) => { const j = Math.max(1, pts.findIndex((q) => q[0] >= x)), [a, b] = [pts[j - 1], pts[j]]; return a[1] + ((x - a[0]) / (b[0] - a[0])) * (b[1] - a[1]); };
    const greys = Array.from({ length: 24 }, (_, i) => 10 * i + 10);
    const src = { width: 24, height: 1, data: new Uint8ClampedArray(greys.flatMap((v) => [v, v, v, 255])) } as unknown as ImageData;
    const dst = { width: 24, height: 1, data: new Uint8ClampedArray(96) } as unknown as ImageData;
    renderLook(src, dst, { ...l, lens_correction: true }, { advice: true, camera: 'om3' });
    greys.forEach((v, i) => ['Red', 'Green', 'Blue'].forEach((n, k) =>
      expect(Math.abs(on(c[`ToneCurvePV2012${n}`], on(c.ToneCurvePV2012, v)) - dst.data[4 * i + k]), `${n} ${v}`).toBeLessThan(v < 220 ? 4 : 8)));   // above: the tone clips to white
  });
  it('fromExtras reads back the grain, shading and effect that extras wrote', () => {
    for (const size of [1, 2, 3] as const) for (const n of [1, 2, 3]) {
      const x = extras(one((l) => { l.grain_size = size; setGrainStrength(l, n); l.vignette = n - 4; l.effect = { type: n === 2 ? 'clarity' : 'bloom', strength: n }; }));
      expect(fromExtras((k) => x[k] ?? 0)).toEqual({ grain: { size, strength: n }, shading: n - 4, effect: n === 2 ? n : -n });
    }
    expect(fromExtras(() => 0)).toEqual({ grain: null, shading: 0, effect: 0 });
  });
  it('a black and white film comes out grey', () => {
    expect(parseLightroom(lrPreset(one((l) => { l.swap = 6; })), 'x.xmp').s.Saturation).toBe(-100);
  });
});

describe('Lightroom preset that selects the profile', () => {
  const l = film();
  l.advice = { ...l.advice, sharpness: -2 };
  const x = lrProfilePreset(l, 'Test folder'), p = parseLightroom(x, 'x.xmp');
  const uuid = (t: string) => t.match(/crs:UUID="(\w+)"/g)!.map((m) => m.slice(10, -1));
  it('names the profile by its UUID', async () => {
    const profile = await lrProfile(l, 'Test folder');
    expect(uuid(x)[1]).toBe(uuid(profile)[0]);
    expect(uuid(x)[0]).not.toBe(uuid(profile)[0]);
    expect(x).toContain('crs:Stubbed="true"');
  });
  it('adds the WB mode, Sharp and the effects, and no colour of its own', () => {
    expect(p.name).toBe('Test & Film');
    expect(p.strings.WhiteBalance).toBe('Custom');
    expect(Number(p.s.Sharpness)).toBe(22);
    for (const [k, v] of Object.entries(extras(l))) expect(p.s[k]).toBe(v);
    expect(x).not.toMatch(/Adjustment|ToneCurve|CameraProfile/);
  });
  it('the profile leaves the effects to the preset', async () => {
    expect(await lrProfile(l)).not.toMatch(/Grain|PostCropVignette|Clarity|Sharpness/);
  });
});

it('a Lightroom download says to delete the old version first', () => {
  const text = new TextDecoder().decode(lightroomZip([{ name: 'A', xmp: '<a/>' }]));
  for (const part of ['README.txt', 'delete any older version', 'Import both', 'A.xmp', '<a/>']) expect(text).toContain(part);
});

describe('Capture One style', () => {
  const p = parseCaptureOne(c1Style(film()), 'x.costyle');
  it('reads back with its name, curves, colour balance, saturation and grain', () => {
    expect(p.name).toBe('Test & Film');
    expect(p.e.GradationCurve.split(';').length).toBeGreaterThan(2);
    expect(p.e.GradationCurveRed.split(';')[2].split(',').map(Number)[1]).toBeGreaterThan(0.5);
    const sh = p.e.ColorBalanceShadow.split(';').map(Number);
    expect(sh[2]).toBeGreaterThan(sh[0]);                                                // shadows towards blue
    expect(Number(p.e.Saturation)).toBeGreaterThan(0);
    expect(Number(p.e.FilmGrainAmount)).toBeGreaterThan(0);
    expect(Number(p.e.VignettingAmount)).toBeLessThan(0);
  });
});
