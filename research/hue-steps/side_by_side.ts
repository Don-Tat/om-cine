// #172 side by side (bundle from webapp/: esbuild ../research/hue-steps/side_by_side.ts --bundle --platform=node --format=esm): a film
// three ways, on raw RGBA (usage: node OUT.mjs IN.rgba W H "Film name" OUT_PREFIX): the flat firmware (up to v0.41), the
// even firmware with the same Hue numbers, the even firmware with hueToEven numbers.
import { renderLook, hueToEven } from '../../webapp/src/preview';
import { filmLook, filmByName } from '../../webapp/src/om3films';
import * as fs from 'fs';
const [, , rawIn, w, h, name, outPrefix] = process.argv;
const W = +w, H = +h;
const src: any = { width: W, height: H, data: new Uint8ClampedArray(fs.readFileSync(rawIn)) };
const film = filmByName(name)!;
const look = { ...filmLook(film), hue: [...(film.hue_flat ?? film.hue)] };   // the flat firmware's numbers
const conv = { ...look, hue: hueToEven(look.hue) };
console.log(JSON.stringify({ hue: look.hue, converted: conv.hue }));
const run = (l: any, hs: 'flat' | 'even', tag: string) => {
  const dst: any = { width: W, height: H, data: new Uint8ClampedArray(W * H * 4) };
  renderLook(src, dst, l, { advice: true, camera: 'om3', hueSteps: hs });
  fs.writeFileSync(`${outPrefix}-${tag}.rgba`, Buffer.from(dst.data.buffer));
};
run(look, 'flat', 'before'); run(look, 'even', 'even'); run(conv, 'even', 'converted');
