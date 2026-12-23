import assert from 'node:assert/strict';
import test from 'node:test';
import {prepare} from './record.mjs';

const web = process.env.OM_CINE_WEB;
test('film changes take effect exactly on schedule and restore the original', async () => {
  const grade = await prepare([[1,'Portra 400'],[3,'Velvia 50'],[4,null]],5,web);
  const src = Buffer.alloc(640*360*4,100);
  const frames = Array.from({length:5},(_,i)=>grade(i,src));
  assert.deepEqual(frames.map(f=>f.name),[null,'Portra 400','Portra 400','Velvia 50',null]);
  assert.ok(!frames[0].data.equals(frames[1].data));
  assert.ok(frames[1].data.equals(frames[2].data));
  assert.ok(!frames[2].data.equals(frames[3].data));
  assert.ok(frames[4].data.equals(Buffer.alloc(src.length,100)));
});
test('reject invalid indices, duplicate changes and unknown films', async () => {
  for (const plan of [[[-1,null]],[[1,null],[1,null]],[[2,null]],[[0,'unknown film']]]) {
    await assert.rejects(prepare(plan,2,web),/Frame outside|Unknown film/);
  }
});
