import assert from 'node:assert/strict';
import test from 'node:test';
import {readProfile,retainRange,centerDigest,profileRenderer} from './pipeline.mjs';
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
  const standard=retainRange(source,true);
  const expected=Buffer.from(before);
  expected[offset+2]=0;
  assert.deepEqual(Buffer.from(standard),expected);
  assert.deepEqual(source,before);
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
  const slot=Buffer.alloc(64);
  slot.set([8,255,2,3],55);
  slot.writeInt8(-2,33);
  slot.set([1,255,2],25);
  slot.writeInt8(-1,54);
  const accessor=Buffer.from('851af244fcdccce2f660f160df0000','hex');
  const curves=Buffer.alloc(26);
  curves.set([1,0,-2,3,-4,5]);
  curves.set([2,-2,3,-3,1,-1],18);
  const session={lab:{sim:{read:(address,n)=>{
    if (n===2) return [1,0];
    if (n===15) return accessor;
    if (n===26) return address===0x60f6e2cc ? curves : Buffer.alloc(26);
    return slot;
  }}},get:()=>0};
  const loaded=readProfile(session,1);
  assert.deepEqual(loaded.splitCodes,[8,-1,2,3]);
  assert.equal(loaded.balance,-2);
  assert.equal(loaded.sharpness,-1);
  assert.equal(loaded.stockSharpness,0);
  assert.deepEqual(loaded.wb,{a_b:-1,g_m:2});
  slot[25]=0x81;
  assert.equal(readProfile(session,1).wb,null);
  assert.ok(!render(profile).equals(render({...profile,wb:loaded.wb})));
  assert.deepEqual(loaded.rgb.r,[1,-2,3,-4,5]);
  assert.deepEqual(loaded.mix,[2,-2,3,-3,1,-1]);
  assert.deepEqual(readProfile(session,6).rgb.r,[0,0,0,0,0]);
  assert.ok(!render(profile).equals(render({...profile,rgb:loaded.rgb})));
  assert.ok(!render(profile).equals(render({...profile,mix:loaded.mix})));
  assert.throws(()=>render({...loaded,mix:[1,2,3]}),/range/);
  assert.throws(()=>render({...loaded,rgb:{...loaded.rgb,b:[0,0,0,0,8]}}),/range/);
  accessor[0]=0;
  assert.throws(()=>readProfile(session,1),/accessor/);
  assert.equal(lab.splitFromCode(loaded.splitCodes[1]),0.5);
  assert.ok(!render(profile).equals(render(loaded)));
  assert.ok(!render(loaded).equals(render({...loaded,balance:3})));
  assert.throws(()=>render({...loaded,splitCodes:[12,1,2,3]}),/range/);
  src.fill(255,640*180*4,640*181*4);
  for (const change of [{sharpness:2},{shading:-3}])
    assert.ok(!render(profile).equals(render({...profile,...change})));
  assert.throws(()=>render({...profile,sharpness:3}),/range/);
  assert.throws(()=>render({...profile,hue:[0]}),/range/);
});

test('wide renderer retains sub-8-bit steps throughout a 10-bit ramp',
  {skip:!process.env.OM_CINE_WEB},async()=>{
  const lab=await lookLab(process.env.OM_CINE_WEB);
  const zeros=Array(12).fill(0);
  const render=profileRenderer(lab,{hue:zeros,light:zeros,sat:zeros,contrast:0,
    tone:{highlights:0,midtones:0,shadows:0,blacks:0,whites:0}},1024,1);
  const input=Uint16Array.from({length:4096},(_,i)=>i%4===3 ? 65535 : Math.round((i>>2)*65535/1023));
  const output=new Uint16Array(render(0,input).data.buffer);
  const gray=output.filter((_,i)=>i%4===0);
  assert.equal(new Set(gray).size,1024);
  assert.ok(gray.every((v,i)=>!i || v>gray[i-1]));
  assert.ok(output.every((v,i)=>i%4!==3 || v===65535));
  assert.throws(()=>render(0,input.subarray(4)),/Mismatched/);
});
