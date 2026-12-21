// Compare's settings side by side (a suggestion on the Discord, 2026-12-13; owner: "Yeah! Thats a great idea!!"): Compare shows
// another film on the photo; this lists both films' settings in the editor's order and names, so you can see how two
// recipes differ, not just how they look.
import { SECTORS, type Look } from './pack';
import { SPLIT_COLOURS, toSteps } from './split';
import { CHANNELS, SWAP_NAMES } from './curves';
import { grainStrength, sharpLabel } from './om3';
import { isoName } from './filmiso';

/** One setting of one film: its group and name as in the editor, the value as text, and whether it is at its neutral. */
export interface SettingRow { key: string; group: string; label: string; text: string; neutral: boolean }
/** One setting of both films. */
export interface CompareRow { key: string; group: string; label: string; a: string; b: string; differs: boolean; neutral: boolean }

const signed = (v: number) => (v > 0 ? `+${v}` : v < 0 ? `−${-v}` : '0');
const RGB: Record<string, string> = { r: 'Red', g: 'Green', b: 'Blue' };
const NOISE: Record<string, string> = { off: 'Menu', film: 'Off', fine: 'Low', standard: 'Std', high: 'High' };
const WB_MODE: Record<string, string> = { sunny: 'Sunny', shade: 'Shade', cloudy: 'Cloudy', incandescent: 'Incandescent', fluorescent: 'Fluorescent',
  underwater: 'Underwater', flash: 'Flash', one_touch_1: 'One-touch 1', one_touch_2: 'One-touch 2', one_touch_3: 'One-touch 3', one_touch_4: 'One-touch 4' };
const TONE: [keyof Look['tone'], string][] = [['blacks', 'Blacks'], ['shadows', 'Shadows'], ['midtones', 'Midtones'], ['highlights', 'Highlights'], ['whites', 'Whites']];

/** Every setting of a look, in the editor's order. */
export function settingRows(l: Look): SettingRow[] {
  const out: SettingRow[] = [];
  const add = (key: string, group: string, label: string, text: string, neutral: boolean) => out.push({ key, group, label, text, neutral });
  const num = (key: string, group: string, label: string, v: number) => add(key, group, label, signed(v), v === 0);

  add('kind', 'Film', 'Type', l.kind === 'mono' ? 'Black & white' : 'Colour', l.kind !== 'mono');
  if (l.kind === 'mono') {
    const f = l.advice.mono_filter;
    add('mono_filter', 'Film', 'B&W filter', !f || f.colour === 'none' ? 'None' : `${f.colour[0].toUpperCase()}${f.colour.slice(1)} ${f.strength}`, !f || f.colour === 'none');
  }
  add('film_iso', 'Film', 'Film ISO', l.film_iso ? isoName(l.film_iso) : 'None', !l.film_iso);
  const wb = l.film_wb;
  add('film_wb', 'Film', 'WB mode', !wb ? 'Auto' : wb.mode === 'custom' ? `Custom ${wb.kelvin ?? 5400} K` : WB_MODE[wb.mode] ?? wb.mode, !wb);

  CHANNELS.forEach((c, j) => {
    num(`mix_${c}_sat`, 'Color Mix', `${RGB[c]} Sat`, l.mix?.[2 * j + 1] ?? 0);
    num(`mix_${c}_hue`, 'Color Mix', `${RGB[c]} Hue`, l.mix?.[2 * j] ?? 0);
  });
  add('swap', 'Channel Swap', 'Channel Swap', SWAP_NAMES[l.swap ?? 0], !l.swap);
  for (const c of CHANNELS) {
    const p = l.rgb?.[c] ?? [0, 0, 0, 0, 0];
    add(`rgb_${c}`, 'RGB Curves', `${RGB[c]} curve`, p.every((x) => !x) ? 'Flat' : p.map(signed).join('  '), p.every((x) => !x));
  }
  for (const [tab, name] of [['hue', 'Hue'], ['sat', 'Saturation'], ['light', 'Luminance']] as const)
    SECTORS.forEach((s, i) => num(`${tab}_${i}`, 'Colour wheel', `${name} · ${s}`, l[tab][i] ?? 0));

  const sp = l.split;
  const tint = (c: number, v: number) => (v ? `${SPLIT_COLOURS[c][0]} ${toSteps(v)}` : 'Off');
  add('split_sh', 'Split toning', 'Shadows', tint(sp?.sh_color ?? 0, sp?.sh ?? 0), !sp?.sh);
  add('split_hl', 'Split toning', 'Highlights', tint(sp?.hl_color ?? 0, sp?.hl ?? 0), !sp?.hl);
  num('tone_balance', 'Split toning', 'Balance', l.tone_balance ?? 0);

  const ab = l.wb?.a_b ?? 0, gm = l.wb?.g_m ?? 0;
  add('wb', 'WB shift', 'A–B / G–M', ab || gm ? `${ab ? `${ab < 0 ? 'B' : 'A'}${Math.abs(ab)}` : '0'}.${gm ? `${gm < 0 ? 'M' : 'G'}${Math.abs(gm)}` : '0'}` : '0', !ab && !gm);
  for (const [k, name] of TONE) num(`tone_${k}`, 'Highlight & Shadow', name, l.tone[k]);

  num('contrast', 'Camera', 'Contrast', l.advice.contrast ?? 0);
  add('sharpness', 'Camera', 'Sharpness', sharpLabel(l.advice.sharpness ?? 0).replace('-', '−'), !l.advice.sharpness);
  add('noise', 'Camera', 'Noise Filter', NOISE[l.grain] ?? l.grain, l.grain === 'off');
  add('lens_correction', 'Camera', 'Vignette Correction', l.lens_correction ? 'On' : 'Off', !l.lens_correction);
  num('shading', 'Camera', 'Shading Effect', l.vignette);
  const e = l.effect;
  add('glow', 'Camera', 'Glow / Clarity', !e ? '0' : e.type === 'clarity' ? `Clarity ${e.strength}` : e.type === 'bloom' ? `Glow ${e.strength}` : `${e.type} ${e.strength}`, !e);
  num('halation', 'Camera', 'Halation Effect', l.halation ?? 0);
  if (l.halation) add('halation_radius', 'Camera', 'Halation Radius', ['Bloom', 'Tight', 'Medium', 'Wide'][l.halation_radius ?? 0], !l.halation_radius);
  const g = grainStrength(l);
  add('grain', 'Camera', 'Film Grain Effect', g ? String(g) : 'Off', !g);
  if (g) add('grain_size', 'Camera', 'Grain Size', ['', 'Fine', 'Medium', 'Coarse'][l.grain_size ?? 2], (l.grain_size ?? 2) === 2);
  const bd = l.border ?? 0;
  add('border', 'Camera', 'Border', bd > 0 ? `${bd} white` : bd < 0 ? `${-bd} black` : 'None', !bd);
  return out;
}

/** Both looks' settings, row by row: a setting one film doesn't have (Grain Size with grain off) shows as "—". */
export function compareRows(a: Look, b: Look): CompareRow[] {
  const ra = settingRows(a), rb = new Map(settingRows(b).map((r) => [r.key, r]));
  const out: CompareRow[] = [];
  const row = (x: SettingRow | undefined, y: SettingRow | undefined) => {
    const r = (x ?? y)!;
    const at = x?.text ?? '—', bt = y?.text ?? '—';
    out.push({ key: r.key, group: r.group, label: r.label, a: at, b: bt, differs: at !== bt, neutral: (x?.neutral ?? true) && (y?.neutral ?? true) });
  };
  for (const x of ra) { row(x, rb.get(x.key)); rb.delete(x.key); }
  // the right film's rows the left one lacks, after the row they follow in the editor (Halation Radius, Grain Size)
  for (const y of rb.values()) {
    const before = settingRows(b), i = before.findIndex((r) => r.key === y.key);
    const prev = i > 0 ? out.findIndex((r) => r.key === before[i - 1].key) : -1;
    const r: CompareRow = { key: y.key, group: y.group, label: y.label, a: '—', b: y.text, differs: true, neutral: y.neutral };
    out.splice(prev + 1, 0, r);
  }
  return out;
}
