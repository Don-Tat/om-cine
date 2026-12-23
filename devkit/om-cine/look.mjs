// Use LookLab's TypeScript directly, without a browser or a separate colour model.
import { registerHooks } from 'node:module';
import { readFileSync } from 'node:fs';
import { once } from 'node:events';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [dir, name] = process.argv.slice(2);
const root = pathToFileURL(resolve(dir) + '/');
registerHooks({
  resolve(id, context, next) {
    if (context.parentURL?.startsWith(root.href) && id.startsWith('./')) {
      return { url: new URL(id.endsWith('.json') ? id : id + '.ts', context.parentURL).href, shortCircuit: true };
    }
    return next(id, context);
  },
  load(url, context, next) {
    if (url.startsWith(root.href) && url.endsWith('.json')) {
      return { format:'module', source:'export default ' + readFileSync(new URL(url), 'utf8'), shortCircuit:true };
    }
    return next(url, context);
  }
});
const { filmLook, filmByName, FILMS } = await import(new URL('om3films.ts', root));
const { renderLook } = await import(new URL('preview.ts', root));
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
