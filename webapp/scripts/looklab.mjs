// LookLab's own code from the command line. usage (in webapp/): node scripts/looklab.mjs COMMAND ...
//   films OUT.BIN                        the 20 standard films of today's recipes as the card's OM3MOD/FILMS.BIN
//   film NAME IN OUT [RECIPES.json]      the camera model's colours for a film (renderColours). RECIPES.json: another
//                                        version of src/data/om3films.json, for photos taken with older films
//   preset FILE.xmp IN OUT               what a Lightroom preset opened in LookLab does (lightroomTransform)
//   lightroom OUTDIR [RECIPES.json]      the presets and profiles the Lightroom plug-in exports with
//                                        (research/sl-steps/lr-plugin/, then run its make_presets.py). Lightroom keeps
//                                        a file it already has by that name, so each set gets its own number
//   effects IN.rgba WIDTH OUTDIR         the preview's Glow, Clarity (1..5) and Shading (-5..5) on one photo, as
//                                        OUTDIR/NAME.rgba, and "zero" without any
// IN and OUT: float32 R, G, B values 0..1 (research/sl-steps/compare.py makes and reads them).
import { readFileSync, writeFileSync } from 'node:fs';
import { createServer } from 'vite';

const FW = 44;                                        // firmware v0.42 (src/om3.ts Fw)
const TEST_FILMS = ['Portra 160', 'Gold 200', 'Velvia 50', 'Portra 400'];      // as compare_export.lrdevplugin/Core.lua
const floats = (f) => { const b = readFileSync(f); return new Float32Array(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)); };
const save = (f, x) => writeFileSync(f, Buffer.from(x.buffer));
const COMMANDS = {
  async films(load, out) {
    const { defaultBank, profilesBin } = await load('om3'), { curvesBin } = await load('curvesbin'), { filmsBin } = await load('filmsfile');
    const bank = defaultBank({ looks: [] }, (l) => l), looks = profilesBin(bank, FW);
    if (bank.flat().some((l) => !l)) throw new Error('a standard film is missing');
    writeFileSync(out, filmsBin([{ name: 'LOOKS.BIN', data: looks }, { name: 'CURVES.BIN', data: curvesBin(looks, bank, true) }]));
    console.log(bank.flat().map((l) => l.name).join(', '));
  },
  async film(load, name, from, to, recipes) {
    const { FILMS, filmLook } = await load('om3films'), { renderColours } = await load('camcolour');
    const f = (recipes ? JSON.parse(readFileSync(recipes, 'utf8')).films : FILMS).find((x) => x.name === name);
    if (!f) throw new Error(`no film "${name}"`);
    save(to, renderColours(filmLook(f), floats(from)));
  },
  async preset(load, file, from, to) {
    const { lightroomTransform, parseLightroom } = await load('convert'), tf = lightroomTransform(parseLightroom(readFileSync(file, 'utf8'))), x = floats(from);
    for (let i = 0; i < x.length; i += 3) x.set(tf([x[i], x[i + 1], x[i + 2]]), i);
    save(to, x);
  },
  async lightroom(load, dir, recipes) {
    const { FILMS, filmLook } = await load('om3films'), { blankLook } = await load('pack');
    const { lrPreset } = await load('presetexport'), { lrProfile } = await load('lrprofile');
    const all = recipes ? JSON.parse(readFileSync(recipes, 'utf8')).films : FILMS, GROUP = 'Caduceus test';
    const set = new Date().toISOString().replace(/\D/g, '').slice(0, 14);
    const write = async (base, look, make) => { const name = `${base} #${set}`; writeFileSync(`${dir}/${name}.xmp`, await make({ ...look, name }, GROUP)); };
    const plain = blankLook('colour', '');
    await write('No film SLIDERS', plain, lrPreset);
    await write('No film STANDARD', plain, (look, group) => lrPreset(look, group).replace('"Camera Natural"', '"Adobe Standard"'));
    await write('No film PROFILE', plain, lrProfile);
    for (const film of TEST_FILMS) {
      const look = filmLook(all.find((f) => f.name === film));
      await write(`${film} SLIDERS`, look, lrPreset);
      await write(`${film} PROFILE`, look, lrProfile);
    }
  },
  async effects(load, file, width, dir) {
    const { renderLook } = await load('preview'), { blankLook } = await load('pack');
    const data = new Uint8ClampedArray(readFileSync(file)), size = { width: +width, height: data.length / 4 / width };
    const make = (name, set) => {
      const out = { ...size, data: new Uint8ClampedArray(data.length) };
      renderLook({ ...size, data }, out, { ...blankLook('colour', name), lens_correction: true, ...set }, { advice: true, camera: 'om3' });
      writeFileSync(`${dir}/${name}.rgba`, out.data);
    };
    make('zero', {});
    for (let n = 1; n <= 5; n++) {
      make(`glow${n}`, { effect: { type: 'bloom', strength: n } }); make(`clarity${n}`, { effect: { type: 'clarity', strength: n } });
      make(`shading${n}`, { vignette: n }); make(`shading-${n}`, { vignette: -n });
    }
  },
};

const [name, ...args] = process.argv.slice(2), run = COMMANDS[name];
if (!run || args.length < (['films', 'lightroom'].includes(name) ? 1 : 3)) { console.error('see the first lines of scripts/looklab.mjs'); process.exit(2); }
const vite = await createServer({ root: new URL('..', import.meta.url).pathname, configFile: false, server: { middlewareMode: true }, appType: 'custom', logLevel: 'error', optimizeDeps: { noDiscovery: true } });
try { await run((f) => vite.ssrLoadModule(`/src/${f}.ts`), ...args); } finally { await vite.close(); }
