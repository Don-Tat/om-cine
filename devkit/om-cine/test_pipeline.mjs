import assert from 'node:assert/strict';
import test from 'node:test';
import {retainRange,centerDigest,profileRenderer} from './pipeline.mjs';
import {lookLab} from './looklab.mjs';
import {createHash} from 'node:crypto';

test('range experiment isolates four bytes and rejects a different source table',()=>{
  const offset=0x605d2450-0x60021020;
  const source=Buffer.alloc(offset+28,0xaa);
  [0,252,251,253,254,255].forEach((key,i)=>{
    source.writeUInt16LE(key,offset+4*i);
    source.writeUInt16LE(key===255?255:254,offset+4*i+2);
  });
  const before=Buffer.from(source);
  const copy=Buffer.from(retainRange(source));
  assert.deepEqual(source,before);
  assert.deepEqual(copy.subarray(0,offset),source.subarray(0,offset));
  assert.deepEqual(copy.subarray(offset+24),source.subarray(offset+24));
  assert.equal(copy.subarray(offset).filter((x,i)=>x!==source[offset+i]).length,4);
  assert.throws(()=>retainRange(copy),/table/);
});

test('center hashes ignore borders and include both chroma planes',()=>{
  const screen=Buffer.alloc(900*600*3);
  const digest=()=>centerDigest(screen,b=>createHash('sha256').update(b).digest('hex'));
  const blank=digest();
  screen[0]=1;
  assert.equal(digest(),blank);
  for(const plane of [0,1,2]){
    const i=plane*900*600+300*900+450;
    screen[i]=1;
    assert.notEqual(digest(),blank);
    screen[i]=0;
  }
});

test('firmware settings drive host rendering without a named preset',
  {skip:!process.env.OM_CINE_WEB},async()=>{
  const lab=await lookLab(process.env.OM_CINE_WEB);
  const zeros=Array(12).fill(0);
  const profile={hue:zeros,light:zeros,sat:zeros,contrast:0,
    tone:{highlights:0,midtones:0,shadows:0,blacks:0,whites:0}};
  const src=Buffer.alloc(640*360*4,Buffer.from([180,100,60,255]));
  const render=p=>profileRenderer(lab,p)(0,src).data;
  assert.ok(!render(profile).equals(render({...profile,sat:Array(12).fill(-4)})));
  assert.throws(()=>render({...profile,hue:[0]}),/range/);
});
