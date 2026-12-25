// Use LookLab's TypeScript directly, without a browser or a separate colour model.
import { registerHooks } from 'node:module';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

export async function lookLab(dir) {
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
  const {blankLook}=await import(new URL('pack.ts',root));
  const {splitFromCode,splitOk}=await import(new URL('split.ts',root));
  const {mixMatrix}=await import(new URL('curves.ts',root));
  return { mixMatrix, splitFromCode, splitOk, blankLook, filmLook, filmByName, FILMS, renderLook };
}
