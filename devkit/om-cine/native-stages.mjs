// Isolated stock E147 function calls. These do not run within a REC session.
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {lookLab} from './looklab.mjs';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import assert from 'node:assert/strict';

process.env.OM_EMU_MODEL='E147';
const [dir,...paths]=process.argv.slice(2);
if (!dir) throw Error('Expected EMU_DIR [pipeline.json ...]');
const root=pathToFileURL(resolve(dir)+'/');
const {loadImage,ORIGINAL}=await import(new URL('checks/lib/env.mjs',root));
const {HLE,DATA,CALLER}=await import(new URL('src/lab/hle.mjs',root));
const main=readFileSync(ORIGINAL);
const sha=createHash('sha256').update(main).digest('hex');
const lock=JSON.parse(readFileSync(new URL('UPSTREAM.lock.json',import.meta.url)));
assert.equal(sha,lock.firmware.MAIN_SHA);
const {mixMatrix}=await lookLab(fileURLToPath(new URL('../../webapp/src/',import.meta.url)));
const lab=new HLE({rom:loadImage(),createHash});
const base=0x60021020;
function invoke(pc,regs,frame) {
  return lab.call(pc-base+0x50000000,regs,null,frame,20000);
}
function writeMatrix(at,values) {
  const buf=Buffer.alloc(18);
  values.forEach((v,i)=>buf.writeInt16LE(v,2*i));
  lab.sim.write(at,buf);
}
function readMatrix(at) {
  const buf=Buffer.from(lab.sim.read(at,18));
  return Array.from({length:9},(_,i)=>buf.readInt16LE(2*i));
}
function matrix(mix) {
  assert.ok(mix.length===6 && mix.every(x=>Number.isInteger(x) && Math.abs(x)<=7));
  const m=Array(9).fill(0);
  for (let j=0;j<3;j++) {
    const h=mix[2*j],s=mix[2*j+1];
    m[3*((j+1)%3)+j]=8*(h-s);
    m[3*((j+2)%3)+j]=8*(0-h-s);
  }
  for (let i=0;i<3;i++) m[4*i]=256-m.slice(3*i,3*i+3).reduce((a,b)=>a+b);
  return m;
}
function check(mix) {
  const expected=matrix(mix);
  writeMatrix(DATA,expected);
  writeMatrix(DATA+32,matrix(Array(6).fill(0)));
  lab.sim.write(DATA+64,Buffer.alloc(64,0x55));
  invoke(0x60514290,{a0:DATA+64,a1:DATA,d0:DATA+32},[0xf0,116]);
  const product=readMatrix(DATA+64);
  assert.deepEqual(product,expected);
  invoke(0x605144ef,{a0:DATA+96,a1:DATA+64},[0xf0,20]);
  const normalized=readMatrix(DATA+96);
  assert.deepEqual(normalized,mixMatrix(mix).flat().map(x=>Math.round(x*128) || 0));
  return {mix,product,normalized};
}
// Synthetic queue envelope. Stop before the kernel enqueues anything.
function moviePacket(state,noise,fields) {
  const b=Buffer.alloc(288);
  const message=DATA+32, request=DATA+64, context=DATA+128, payload=DATA+224;
  for (const [i,v] of [0x2001,16,message,request,context].entries()) b.writeUInt32LE(v,i*4);
  b.writeUInt32LE(16,40);
  b.writeUInt32LE(payload,44);
  b.writeUInt32LE(message,68);
  b.writeUInt16LE(state,128);
  const source=b.subarray(224);
  source.writeInt16LE(noise,52);
  source.writeInt16LE(-2,54);
  source.writeInt16LE(1,56);
  lab.sim.write(DATA,b);
  const cache=0x62f57a78;
  lab.sim.write(cache-2,Buffer.alloc(66));
  const r=lab.call(0x604841de-base+0x50000000,{a0:DATA},null,[0x20,12],20000,
    new Set([0x604843b7,0x6004d171]));
  assert.equal(lab.sim.read(context+35,1)[0],2);
  if (state===3) {
    assert.equal(r.pc,0x604843b7);
    assert.equal(r.a3,0x60486c8c);
    assert.equal(lab.sim.read(cache-2,1)[0],1);
    assert.deepEqual(Buffer.from(lab.sim.read(cache,64)),source);
    return {state,noise,cached:true};
  }
  assert.equal(r.pc,0x6004d171);
  assert.equal(r.d0,0x2003);
  assert.equal(lab.sim.u32(r.a0+4),16);
  const msg=lab.sim.u32(r.a0);
  assert.equal(lab.sim.u32(msg),0x2002);
  assert.equal(lab.sim.u32(msg+8),21);
  const packet=Buffer.from(lab.sim.read(lab.sim.u32(msg+12),168));
  assert.deepEqual(packet.subarray(160,166),source.subarray(52,58));
  // Deliver the outgoing envelope directly to the second wrapper in state 0.
  const next=Buffer.from(b.subarray(0,224));
  next.fill(0,128);
  next.writeUInt32LE(r.d0,0);
  next.writeUInt32LE(lab.sim.u32(msg+8),4);
  next.set(lab.sim.read(msg,16),32);
  lab.sim.write(DATA,next);
  lab.sim.write(0xa32e9178,Buffer.alloc(168,0x55));
  // Replay a booted header or the four fields available in older traces.
  if (fields?.header) {
    packet.set(fields.header);
    // Initialize the SCPU clock signature. The hermetic RTC defaults to 2025.
    invoke(0x60070b4c,{d0:42},[0,0]);
  } else if (fields) {
    packet[0]=fields.selector;
    packet[4]=fields.format;
    packet.writeUInt16LE(fields.mode,6);
    packet[45]=fields.bank;
  }
  if (fields) lab.sim.write(lab.sim.u32(msg+12),packet);
  const stop=fields?0x60489adc:0x60489ac7;
  const receiver=lab.call(0x6048981e-base+0x50000000,{a0:DATA},null,[0x30,16],20000,
    new Set([fields?.header?0x6004d171:stop]));
  if (fields?.header) {
    assert.equal(receiver.pc,CALLER+7);
    assert.equal(lab.sim.u32(context)&65535,1);
  } else assert.equal(receiver.pc,stop);
  if (fields) assert.equal(receiver.d0&65535,0);
  assert.equal(lab.sim.read(context+20,1)[0],1);
  assert.deepEqual(Buffer.from(lab.sim.read(0xa32e9178,168)),packet);
  let selectorArgs;
  if (fields) {
    // Independently stop at the downstream entry to inspect all four arguments.
    const args=lab.call(0x6046f94a-base+0x50000000,{a0:0xa32e9178},null,[0xe0,60],
      20000,new Set([0x608be278]));
    assert.equal(args.pc,0x608be278);
    selectorArgs=[args.d0,args.d1,args.a0,args.a1];
    assert.deepEqual(selectorArgs,[packet[40],fields.selector,4,3]);
  }
  return {state,noise,queue:r.d0,command:21,packet,selectorArgs};
}
function moviePacking(fields) {
  return (fields?[4,6]:[3,4,6]).map(state=>{
    const off=moviePacket(state,-2,fields), high=moviePacket(state,1,fields);
    if (off.cached) return {state,cached:off.cached && high.cached};
    const changed=Array.from(off.packet.keys()).filter(i=>off.packet[i]!==high.packet[i]);
    assert.deepEqual(changed,[160,161]);
    assert.deepEqual(off.selectorArgs,high.selectorArgs);
    return {state,returned:!!fields?.header,selectorArgs:off.selectorArgs,queue:off.queue,command:off.command,receiverState:0,copiedBytes:168,changed};
  });
}
try {
  // MVR_MAIN translates a MOV_COMMAND number before looking up its handler.
  const queue=Buffer.from(lab.sim.read(0x60043622,2)).readUInt16LE();
  assert.equal(queue,0x2001);
  const movieCommands=[];
  for (const [command,index] of [[16,2],[17,4]]) {
    lab.sim.write(DATA,Buffer.alloc(4,0xff));
    const result=invoke(0x60483f46,{d0:queue,d1:command,a0:DATA},[0xf0,48]);
    assert.equal(result.d0&65535,0);
    const decoded=lab.sim.u32(DATA);
    assert.equal(decoded,index);
    movieCommands.push({queue,command,decoded});
  }
  const indices=[...Array(48).keys(),48,49,255];
  for (const i of indices) {
    const ptr=invoke(0x604ad64b,{d0:i},[0,0]).a0;
    assert.equal(ptr,0x60663674+24*(i<48?i:0));
    assert.deepEqual(Buffer.from(lab.sim.read(ptr,24)),main.subarray(ptr-base,ptr-base+24));
  }
  const mixes=[Array(6).fill(0),[7,-7,-7,7,7,7]];
  const headers=new Map();
  for (const path of paths) {
    const {observations}=JSON.parse(readFileSync(path));
    const selection=observations.find(r=>r.stage==='selected');
    if (selection.profile) mixes.push(selection.profile.mix);
    const observed=observations.find(r=>r.stage==='started')?.movieFields;
    if (observed) {
      const {header,...properties}=observed;
      assert.deepEqual(properties,{bank:1,selector:8,format:8,mode:30});
      const codec=observations.find(r=>r.stage==='started').values[0];
      if (header) {
        assert.equal(header.length,56);
        assert.equal(header[44],codec);
        assert.equal(Buffer.from(header).readUInt16LE(8),0);
      }
      const group=[codec,...selection.values.slice(3)].join('/');
      if (headers.has(group)) assert.deepEqual(observed,headers.get(group));
      headers.set(group,observed);
    }
  }
  const matrices=mixes.map(check);
  lab.install_base_stubs();
  const packing=moviePacking();
  const replay=Array.from(headers,([group,fields])=>({group,fields,results:moviePacking(fields)}));
  console.log(JSON.stringify({sha,movieCommands,geometryChecks:indices.length,matrices,moviePacking:packing,replay},null,2));
} finally {
  lab.close();
}
