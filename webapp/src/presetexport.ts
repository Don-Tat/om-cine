// Films as Lightroom presets (.xmp) and Capture One styles (.costyle) (owner 2026-11-30: "I also what to be able to
// export film sims as lightroom presets and capture one presets"), for raw files in those programs.
// LookLab offers no slider preset (lrPreset): its sliders stay 3 to 5 CIEDE2000 from the camera, a profile (src/lrprofile.ts)
// about 1. It offers the profile with a preset that selects it (lrProfilePreset). lrPreset is kept for scripts/looklab.mjs,
// which makes the test presets for research/sl-steps/.
//
// Like the RapidRAW export (src/rapidraw.ts), these are approximations: Lightroom and Capture One start from their
// own raw rendering, not the OM-3's JPEG engine, so a film keeps its character, not exact colour. The Lightroom preset
// asks for the "Camera Natural" profile (Lightroom's match of the camera's Natural mode, for Olympus / OM System raws)
// so it starts as close to the camera as Lightroom can. What each takes:
//   Lightroom: the 12 colours' Hue / Saturation / Light, Color Mix and Channel Swap -> the 24 HSL sliders (measured on
//     both sides, src/camcolour.ts); tone + contrast -> the point curve; split toning + Tone Balance, RGB curves and the
//     WB shift -> the red / green / blue point curves (the camera's split toning bends the same three curves); Film
//     Grain -> Grain; Shading -> Post-Crop Vignetting; Glow / Clarity -> Clarity; the film's WB mode -> a Custom white
//     balance in kelvin (Auto: as shot). Grain and Vignetting are matched to the camera; Clarity only comes near Glow and
//     Clarity. Not taken: Halation,
//     Border, Sharp.
//   Capture One: tone + contrast -> the RGB curve; RGB curves -> the red / green / blue curves; split toning -> Color
//     Balance (shadows / highlights); the 12 colours' saturation -> Saturation as one value (the Color Editor's format
//     is not published, so the per-colour changes can't be written); Film Grain, Clarity / Glow, Shading.
import { makeZip } from './zip';
import { CHANNELS, curveDelta, isBwSwap } from './curves';
import { grainStrength } from './om3';
import { type Look } from './pack';
import { lightroomHsl, tintCurves } from './camcolour';
import { filmWbKelvin } from './preview';
import { lumaCurve } from './rapidraw';
import { SPLIT_COLOURS } from './split';

const clamp = (x: number, lo: number, hi: number) => (x < lo ? lo : x > hi ? hi : x);
export const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

// ---------------------------------------------------------------- Lightroom
export const LR_COLOURS = ['Red', 'Orange', 'Yellow', 'Green', 'Aqua', 'Blue', 'Purple', 'Magenta'] as const;
/** The 8 Lightroom HSL bands closest to the film's colours. */
export const lrHsl = (look: Look) => lightroomHsl(look).hsl;

/** A film's RGB curve as 0..255 points (5 points, at 0 / 25 / 50 / 75 / 100 %), or null when flat. */
function rgbPoints(look: Look, c: (typeof CHANNELS)[number]): [number, number][] | null {
  const v = look.rgb?.[c];
  if (!v || v.every((x) => !x)) return null;
  const d = curveDelta(v);
  return [0, 64, 128, 192, 255].map((x) => [x, Math.round(clamp(x + (d((x / 255) * 4095) * 255) / 4095, 0, 255))]);
}
// Lightroom's sliders closest to the camera's effects (preview.ts has those, measured on photos), from one photo exported
// at a range of slider values: research/notes/2026-12-17-lightroom-effects-matched-to-the-camera.md
const LR_GRAIN_SIZE = [0, 10, 25, 50];                                                          // Fine, Medium, Coarse
const LR_GRAIN = [[], [0, 21, 35, 53, 66, 79], [0, 36, 59, 88, 100, 100], [0, 48, 78, 100, 100, 100]];   // by size, then strength
const LR_SHADING = { dark: [[-42, 70], [-46, 70], [-50, 70], [-50, 65], [-56, 65]], light: [[48, 45], [52, 45], [56, 45], [56, 40], [60, 40]] };   // amount, midpoint
const LR_GLOW = [0, -12, -20, -30, -44, -58], LR_CLARITY = [0, 10, 18, 24, 32, 38];
// Sharp Off (-5) .. +2 to Lightroom's Sharpening amount (its default for raw files is 40): chosen by eye, not measured
const LR_SHARP = [0, 10, 16, 22, 30, 40, 55, 70], SHARP_OFF = -5;
export const stableId = (s: string) => {        // a UUID-like id from the name (the same film gives the same id)
  let a = 0x811c9dc5, b = 0x12345678;
  for (const ch of s) { a = Math.imul(a ^ ch.charCodeAt(0), 16777619) >>> 0; b = Math.imul(b ^ ch.charCodeAt(0), 2246822519) >>> 0; }
  // 32 hex digits, no dashes: as Lightroom writes a preset's UUID
  return [a, b, a ^ b, Math.imul(a, 31) ^ b].map((v) => (v >>> 0).toString(16).padStart(8, '0')).join('').toUpperCase();
};

/** Grain, Shading and Glow / Clarity as Lightroom settings. Strong grain is past Lightroom's largest amount. */
export function extras(look: Look): Record<string, number> {
  const a: Record<string, number> = {}, size = look.grain_size ?? 2, g = LR_GRAIN[size]?.[grainStrength(look)];
  if (g) { a.GrainAmount = g; a.GrainSize = LR_GRAIN_SIZE[size]; a.GrainFrequency = 50; }
  const v = look.vignette ? (look.vignette < 0 ? LR_SHADING.dark : LR_SHADING.light)[Math.min(5, Math.abs(look.vignette)) - 1] : null;
  if (v) { [a.PostCropVignetteAmount, a.PostCropVignetteMidpoint] = v; a.PostCropVignetteFeather = 50; a.PostCropVignetteStyle = 1; }
  const e = look.effect, n = clamp(e?.strength ?? 0, 0, 5);
  if (e?.type === 'clarity') a.Clarity2012 = LR_CLARITY[n];
  else if (e && (e.type === 'bloom' || e.type === 'halation')) a.Clarity2012 = LR_GLOW[n];
  return a;
}

/** The UUID of a film's profile (src/lrprofile.ts), which its preset names to select it. */
export const profileUuid = (look: Look, group: string) => stableId(`lrp:${group}:${look.name}`);

const alt = (name: string, text: string, pad = '   ') =>
  `${pad}<crs:${name}>\n${pad} <rdf:Alt>\n${pad}  <rdf:li xml:lang="x-default">${esc(text)}</rdf:li>\n${pad} </rdf:Alt>\n${pad}</crs:${name}>`;

/** A Lightroom preset that selects the film's profile, as Adobe's own presets name a profile by its UUID, and adds what a
 *  profile cannot hold: the film's WB mode, Sharp, Grain, Shading and Glow / Clarity. The profile has to be imported too. */
export function lrProfilePreset(look: Look, group = 'Caduceus OM-3'): string {
  const a: Record<string, string | number> = {
    PresetType: 'Normal', Cluster: '', UUID: stableId(`lrpp:${group}:${look.name}`), SupportsAmount: 'False', SupportsColor: 'True',
    SupportsMonochrome: 'False', SupportsHighDynamicRange: 'True', SupportsNormalDynamicRange: 'True', SupportsSceneReferred: 'True',
    SupportsOutputReferred: 'False', CameraModelRestriction: '', Copyright: '', ContactInfo: '', Version: '15.0', ProcessVersion: '11.0',
  };
  const k = filmWbKelvin(look.film_wb);
  if (k) { a.WhiteBalance = 'Custom'; a.Temperature = k; a.Tint = 0; }
  a.Sharpness = LR_SHARP[clamp(Math.round(look.advice.sharpness ?? 0), SHARP_OFF, 2) - SHARP_OFF];
  Object.assign(a, extras(look));
  a.HasSettings = 'True';
  return `<x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="Caduceus LookLab">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about=""
    xmlns:crs="http://ns.adobe.com/camera-raw-settings/1.0/"
${Object.entries(a).map(([k2, v]) => `   crs:${k2}="${esc(String(v))}"`).join('\n')}>
${alt('Name', look.name)}
${alt('ShortName', look.name)}
${alt('SortName', look.name)}
${alt('Group', group)}
${alt('Description', look.notes || `${look.name}, a Caduceus film for the OM-3`)}
   <crs:Look>
    <rdf:Description
     crs:Name="${esc(look.name)}"
     crs:Amount="1.000000"
     crs:UUID="${profileUuid(look, group)}"
     crs:SupportsAmount="true"
     crs:SupportsMonochrome="false"
     crs:SupportsOutputReferred="false"
     crs:Stubbed="true">
${alt('Group', group, '     ')}
    </rdf:Description>
   </crs:Look>
  </rdf:Description>
 </rdf:RDF>
</x:xmpmeta>
`;
}

/** The other way: the camera's Film Grain, Shading (-5..5) and Glow (below 0) / Clarity closest to a Lightroom preset's
 *  settings; 0 or null when "off" is closer. */
export function fromExtras(g: (key: string) => number): { grain: { size: 1 | 2 | 3; strength: number } | null; shading: number; effect: number } {
  const nearest = (table: number[], v: number) => table.reduce((b, x, i) => (Math.abs(x - v) < Math.abs(table[b] - v) ? i : b), 0);
  const size = Math.max(1, nearest(LR_GRAIN_SIZE, g('GrainSize') || 25)) as 1 | 2 | 3, strength = nearest(LR_GRAIN[size], g('GrainAmount'));
  const v = g('PostCropVignetteAmount'), shading = nearest([0, ...(v < 0 ? LR_SHADING.dark : LR_SHADING.light).map((x) => x[0])], v);
  const c = g('Clarity2012') || g('Clarity');
  return { grain: strength ? { size, strength } : null, shading: v < 0 ? -shading : shading, effect: c < 0 ? -nearest(LR_GLOW, c) : nearest(LR_CLARITY, c) };
}

/** A Lightroom / Camera Raw preset (.xmp) for one film. `group` is the preset folder Lightroom shows. The empty Look, as
 *  in Adobe's own presets, takes off a profile such as Adobe Color, which could stay on top of Camera Natural. */
export function lrPreset(look: Look, group = 'Caduceus OM-3'): string {
  const a: Record<string, string | number> = {
    PresetType: 'Normal', Cluster: '', UUID: stableId(`lr:${group}:${look.name}`), SupportsAmount: 'False', SupportsColor: 'True',
    SupportsMonochrome: 'False', SupportsHighDynamicRange: 'True', SupportsNormalDynamicRange: 'True', SupportsSceneReferred: 'True',
    SupportsOutputReferred: 'False', CameraModelRestriction: '', Copyright: '', ContactInfo: '', Version: '15.0', ProcessVersion: '11.0',
    CameraProfile: 'Camera Natural', HasSettings: 'True',
  };
  const hsl = lrHsl(look);
  LR_COLOURS.forEach((c, i) => { a[`HueAdjustment${c}`] = hsl.hue[i]; a[`SaturationAdjustment${c}`] = hsl.sat[i]; a[`LuminanceAdjustment${c}`] = hsl.lum[i]; });
  const k = filmWbKelvin(look.film_wb);
  if (k) { a.WhiteBalance = 'Custom'; a.Temperature = k; a.Tint = 0; }
  // in the curves and the HSL sliders instead: 0, so nothing is left of a preset used before
  for (const k2 of ['SplitToningShadowHue', 'SplitToningShadowSaturation', 'SplitToningHighlightHue', 'SplitToningHighlightSaturation',
    'SplitToningBalance', 'RedHue', 'RedSaturation', 'GreenHue', 'GreenSaturation', 'BlueHue', 'BlueSaturation']) a[k2] = 0;
  a.Saturation = isBwSwap(look.swap) || look.kind === 'mono' ? -100 : 0;
  Object.assign(a, extras(look));
  const attrs = Object.entries(a).map(([k2, v]) => `   crs:${k2}="${esc(String(v))}"`).join('\n');
  const seq = (name: string, pts: [number, number][]) => `   <crs:${name}>\n    <rdf:Seq>\n${pts.map(([x, y]) => `     <rdf:li>${x}, ${y}</rdf:li>`).join('\n')}\n    </rdf:Seq>\n   </crs:${name}>`;
  const luma = lumaCurve(look).map((p) => [p.x, p.y] as [number, number]);
  const tint = tintCurves(look, true);
  const curves = [seq('ToneCurvePV2012', luma), ...(['r', 'g', 'b'] as const).map((c) => seq(`ToneCurvePV2012${{ r: 'Red', g: 'Green', b: 'Blue' }[c]}`, tint[c] ?? [[0, 0], [255, 255]]))];
  return `<x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="Caduceus LookLab">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about=""
    xmlns:crs="http://ns.adobe.com/camera-raw-settings/1.0/"
${attrs}
   crs:ToneCurveName2012="Custom">
${alt('Name', look.name)}
${alt('ShortName', look.name)}
${alt('SortName', look.name)}
${alt('Group', group)}
${alt('Description', look.notes || `${look.name}, a Caduceus film for the OM-3 (an approximation for raw files)`)}
${curves.join('\n')}
   <crs:Look
    crs:Name=""/>
  </rdf:Description>
 </rdf:RDF>
</x:xmpmeta>
`;
}

const LR_README = `Caduceus films for Lightroom
============================

Each film has two files: NAME-profile.xmp (its colour) and NAME-preset.xmp (selects that profile, and adds the
film's white balance, sharpening, grain, vignetting and Clarity). Import both.

BEFORE YOU IMPORT: delete any older version of these films first.
Lightroom can keep a profile it already has instead of the new one, when the film has the same name.

Delete old films:  in Develop, open the Profile Browser, right-click the profile, then Delete. In the Presets panel,
right-click the old preset, then Delete. Both are in the folder "Caduceus OM-3", or "Caduceus" followed by the name
of your set.

Import:  unzip first. In Develop, Presets panel, click +, then Import Presets. Pick all the .xmp files.

Use:  click the film in the Presets panel. The profile alone is also in the Profile Browser.

Photos you already edited with an older version may look different without it. Check them after you delete it.
`;
/** Lightroom files as one zip, with a README: an old version of a film has to go before the new one is imported. */
export function lightroomZip(files: { name: string; xmp: string }[]): Uint8Array {
  const enc = new TextEncoder();
  return makeZip([{ name: 'README.txt', data: enc.encode(LR_README) }, ...files.map((f) => ({ name: `${f.name}.xmp`, data: enc.encode(f.xmp) }))]);
}

// ---------------------------------------------------------------- Capture One
const grainAmount = (l: Look) => [0, 15, 25, 35, 50, 65][grainStrength(l)] ?? 0;                // guesses
const grainSize = (l: Look) => ({ 1: 15, 2: 25, 3: 40 } as Record<number, number>)[l.grain_size ?? 2];
/** A Capture One style (.costyle) for one film. */
export function c1Style(look: Look): string {
  const e: [string, string][] = [];
  const curve = (pts: [number, number][]) => pts.map(([x, y]) => `${+(x / 255).toFixed(4)},${+(y / 255).toFixed(4)}`).join(';');
  e.push(['GradationCurve', curve(lumaCurve(look).map((p) => [p.x, p.y]))]);
  for (const [c, k] of [['r', 'Red'], ['g', 'Green'], ['b', 'Blue']] as const) e.push([`GradationCurve${k}`, curve(rgbPoints(look, c) ?? [[0, 0], [255, 255]])]);
  // split toning -> Color Balance in the shadows / highlights: gains toward the tint's colour (the importer's model)
  if (look.split && (look.split.sh || look.split.hl)) {
    const gains = (i: number, st: number, bal: number) => {
      const n = parseInt(SPLIT_COLOURS[((i % 12) + 12) % 12][1].slice(1), 16), c = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((v) => v / 255);
      const y = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2], amt = 0.035 * st * (1 + 0.1 * bal);
      return c.map((v) => +(1 + amt * (v - y)).toFixed(4)).join(';');
    };
    const b = look.tone_balance ?? 0;
    if (look.split.sh) e.push(['ColorBalanceShadow', gains(look.split.sh_color, look.split.sh, -b)]);
    if (look.split.hl) e.push(['ColorBalanceHighlight', gains(look.split.hl_color, look.split.hl, b)]);
  }
  const avgSat = look.sat.reduce((s, v) => s + v, 0) / 12;
  if (Math.abs(avgSat) >= 0.25) e.push(['Saturation', String(Math.round(avgSat * 8))]);
  const g = grainAmount(look);
  if (g) e.push(['FilmGrainAmount', String(g)], ['FilmGrainType', '2'], ['FilmGrainGranularity', String(grainSize(look) * 2)]);
  const ef = look.effect;
  if (ef?.type === 'clarity') e.push(['Clarity', String(ef.strength * 12)]);
  else if (ef && (ef.type === 'bloom' || ef.type === 'halation')) e.push(['Clarity', String(-ef.strength * 12)]);
  if (look.vignette) e.push(['VignettingAmount', (look.vignette * 0.3).toFixed(2)]);
  e.push(['Name', look.name], ['UUID', stableId(`c1:${look.name}`)]);
  return `<?xml version="1.0"?>\n<SL Engine="1300">\n${e.map(([k, v]) => `\t<E K="${esc(k)}" V="${esc(v)}" />`).join('\n')}\n</SL>\n`;
}
