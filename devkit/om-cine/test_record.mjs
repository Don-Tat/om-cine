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

import {selectedFilm,dialControl,skipDialWrite} from './menu.mjs';

test('native selection requires the correct slot across all four COLOR groups',()=>{
  const names=Array.from({length:20},(_,i)=>'film '+(i+1));
  for (let i=0;i<20;i++) {
    const slots=[0,0,0,0];
    assert.throws(()=>selectedFilm(100+i,slots,names),/disagree/);
    slots[Math.floor(i/5)]=i%5+1;
    assert.equal(selectedFilm(100+i,slots,names),names[i]);
  }
  assert.throws(()=>selectedFilm(54,[1,0,0,0],names),/disagree/);
});

test('Creative Dial control checks the branch and never writes the source ROM',()=>{
  const offset=0x6109355f-0x60021020;
  const rom=Buffer.alloc(offset+4);
  rom.set([0xa8,0xc8,0x02,0xcd],offset);
  const guarded=dialControl(rom,'stock');
  assert.deepEqual([...guarded.slice(offset)],[0xa8,0xc8,0x16,0xcd]);
  assert.equal(rom[offset+2],2);
  assert.deepEqual(Buffer.from(dialControl(guarded,'caduceus')),rom);
  assert.throws(()=>dialControl(guarded,'stock'),/branch/);
  assert.throws(()=>dialControl(rom,'other'),/policy/);
  rom[offset]=0;
  assert.throws(()=>dialControl(rom,'stock'),/branch/);
});

test('stop guard only skips unchanged families on the same stopped take and position',()=>{
  const take={stopped:123};
  const stop={take,position:1};
  for (const [position,family] of [[0,988],[1,901],[2,898],[3,899],[4,900]]) {
    assert.equal(skipDialWrite({take,position},take,position,family,family),true);
    assert.equal(skipDialWrite(null,take,position,family,family),false);
  }
  assert.equal(skipDialWrite(stop,{...take},1,901,901),false);
  assert.equal(skipDialWrite(stop,take,0,988,988),false);
  assert.equal(skipDialWrite(stop,take,1,988,901),false);
  assert.equal(skipDialWrite(stop,take,1,899,899),false);
  assert.equal(skipDialWrite({take,position:2},take,2,901,901),false);
  take.stopped=null;
  assert.equal(skipDialWrite(stop,take,1,901,901),false);
});

test('remapped MONO uses the resolved family only on the same position',()=>{
  const take={stopped:10};
  const stop={take,position:0,mapping:{position:0,family:901}};
  assert.equal(skipDialWrite(stop,take,0,901,988),true);
  assert.equal(skipDialWrite(stop,take,0,988,988),false);
  assert.equal(skipDialWrite(stop,take,0,899,988),false);
  assert.equal(skipDialWrite(stop,take,1,901,901),false);
  assert.equal(skipDialWrite({...stop,mapping:null},take,0,901,988),false);
  assert.equal(skipDialWrite({...stop,mapping:{position:3,family:901}},take,0,901,988),false);
});
