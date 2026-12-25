// Run the upstream E147 session and observe its recording intervals in this process.
import { readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';

const [dir, mode, output] = process.argv.slice(2);
if (!output || !['rec', 'sq'].includes(mode)) throw Error('node movie.mjs EMU_DIR rec|sq OUTPUT.json');
process.env.OM_EMU_MODEL = 'E147';
const root = pathToFileURL(resolve(dir) + '/');
const source = new URL('src/lab/camapp.mjs', root);
if (createHash('sha256').update(readFileSync(source)).digest('hex') !==
    '759fb84b52f67e7eff8ac4fa45f04f5c4c42f00c898a449224c0b612d568ae34') throw Error('Use locked emulator index 2');
const { CamApp, movFrames } = await import(source);
const tests = await import(new URL('test/test_moviedial.mjs', root));
const takes = [];
const proto = CamApp.prototype;
if ('movframes' in proto) throw Error('Unexpected CamApp interface');
Object.defineProperty(proto, 'movframes', {
  configurable: true,
  set(initial) {
    let current = initial;
    Object.defineProperty(this, 'movframes', {
      enumerable: true, configurable: true,
      get() { return current; },
      set(value) {
        current = value;
        if (value) takes.push(value);
      }
    });
  }
});
try {
  const result = await (mode === 'rec' ? tests.movieRecSession() : tests.movieSqSession());
  if (result.bad.length) throw Error(result.bad.join('\n'));
  const clips = takes.map(({code, kind, fps, t0, stopped}) => {
    if (stopped == null || !(stopped > t0)) throw Error('Incomplete recording');
    return {code, kind, fps, playback: movFrames().fps[code], t0, stopped,
            frames: Math.floor((stopped - t0) / 1e9 * fps)};
  });
  if (!clips.length) throw Error('No recordings observed');
  const report = {model:'E147', mode, checks:result.checks, clips};
  console.log(report);
  writeFileSync(output, JSON.stringify(report, null, 2) + '\n', {flag:'wx'});
} finally {
  delete proto.movframes;
}
