import { once } from 'node:events';
import { lookLab } from './looklab.mjs';

const [dir, name] = process.argv.slice(2);
const { filmLook, filmByName, FILMS, renderLook } = await lookLab(dir);
if (!name) {
  console.log(FILMS.map(f => f.name).join('\n'));
  process.exit(0);
}
const film = filmByName(name);
if (!film) throw Error('Unknown LookLab film: ' + name);
const look = filmLook(film);
const frame = () => ({width:640, height:360, data:new Uint8ClampedArray(640*360*4)});
const src = frame(), dst = frame();
let pos = 0;
for await (const chunk of process.stdin) {
  for (let offset = 0; offset < chunk.length;) {
    const n = Math.min(chunk.length - offset, src.data.length - pos);
    src.data.set(chunk.subarray(offset, offset+n), pos);
    offset += n;
    pos += n;
    if (pos === src.data.length) {
      renderLook(src, dst, look, {camera:'om3', advice:true});
      if (!process.stdout.write(Buffer.from(dst.data))) await once(process.stdout, 'drain');
      pos = 0;
    }
  }
}
if (pos) throw Error('Incomplete RGBA frame');
