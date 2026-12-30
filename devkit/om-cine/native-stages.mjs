// Isolated stock E147 function calls. These do not run within a REC session.
import {createHash} from 'node:crypto';
import {once} from 'node:events';
import {readFileSync} from 'node:fs';
import {lookLab} from './looklab.mjs';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import {compose,normalize,colorRecords,checkColorSaturation} from './native-color.mjs';
import assert from 'node:assert/strict';

process.env.OM_EMU_MODEL='E147';
const [dir,...paths]=process.argv.slice(2);
const traceGamma=paths[0]==='--gamma-trace';
const tonePreview=paths[0]==='--tone-preview';
let width,height;
if (tonePreview) {
  paths.shift();
  assert.equal(paths.length,3,'Expected --tone-preview pipeline.json WIDTH HEIGHT');
  [width,height]=paths.splice(1).map(Number);
  assert.ok([width,height].every(n=>Number.isInteger(n) && n>0 && n<=8192 && n%2===0));
}
if (traceGamma) {
  paths.shift();
  assert.ok(paths.length,'Expected instrumented pipeline.json files');
}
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
// Keep the observed flag input independent of the synthetic record rate.
function withFormatInputs(inputs,run) {
  if (!inputs) return run(); // older captures lack global observations
  const {flagRate,alternatives}=inputs;
  assert.equal(alternatives.length,2);
  const previous=Buffer.from(lab.sim.read(0x62a6a230,4));
  const oldRate=Buffer.from(lab.sim.read(0x62a6a0f6,2)).readUInt16LE();
  const pair=Buffer.alloc(4);
  alternatives.forEach((v,i)=>pair.writeUInt16LE(v,2*i));
  try {
    lab.sim.write(0x62a6a230,pair);
    invoke(0x603cf8ef,{d0:flagRate},[0,0]);
    assert.equal(lab.sim.u32(0x62a6a0f4)>>>16,flagRate);
    return run();
  } finally {
    invoke(0x603cf8ef,{d0:oldRate},[0,0]);
    lab.sim.write(0x62a6a230,previous);
  }
}

// Eight firmware startup entries construct the buffer pools used by the job.
// Model only the settings pointers required here. The booted reader supplies
// the picture mode. The independent format gate input stays zero.
const modeCell=DATA+120000;
const pools={};
function initMovieResources() {
  for (let i=0;i<8;i++) invoke(lab.sim.u32(0x60718770+4*i),{},[0,0]);
  const ptr=Buffer.alloc(4);
  lab.sim.write(modeCell,Buffer.alloc(8));
  ptr.writeUInt32LE(modeCell+4);
  lab.sim.write(0xa32e8030,ptr);
  ptr.writeUInt32LE(modeCell);
  lab.sim.write(0xa32e7fd8,ptr);
  lab.sim.write(0xa32e7f9c,Buffer.from([1]));
}

// The downstream builder has five columns per format in each table pair.
function movieOutputTables() {
  const pairs=[[0x60657c88,0x60657d78],[0x60657e68,0x60657f58],[0x60658048,0x60658138]];
  return pairs.map(([x,y],branch)=>{
    const widths=Buffer.from(lab.sim.read(x,24*5*2));
    const heights=Buffer.from(lab.sim.read(y,24*5*2));
    const entries=Array.from({length:120},(_,i)=>[widths.readUInt16LE(i*2),heights.readUInt16LE(i*2)]);
    assert.deepEqual(entries.slice(5,10),Array.from({length:5},()=>[0,0]));
    const maxHeight=Math.max(...entries.map(([,height])=>height));
    assert.equal(maxHeight,branch===1?2449:2916);
    return {branch,maxHeight};
  });
}

// These are separate calls on an allocated job. Supply the candidate
// geometry row explicitly. The live row producer is still unknown.
const bufferChecks=[];
function inspectMovieBuffer(job,id) {
  const row=({1:0,13:27,14:28,18:32,19:33})[id];
  const dst=DATA+160000;
  const aux=DATA+165000;
  const extra=Buffer.from(lab.sim.read(job+740,256));
  const branch=Buffer.from(lab.sim.read(job+400,1));
  const buffers=[];
  try {
    for (const jobType of [0,5,6,21]) {
      lab.sim.write(job+400,Buffer.from([jobType]));
      const variants=[];
      for (const [setting,level] of [[3,0],[6,0],[6,100],[8,0],[9,0]]) {
        const block=Buffer.alloc(4096);
        block[102]=setting;
        block[138]=row;
        lab.sim.write(dst,block);
        extra.writeUInt16LE(level,14);
        lab.sim.write(aux,extra);
        const status=invoke(0x6046cb9e,{a0:job,a1:aux,d0:dst},[0xf0,36]).d0;
        const record=Buffer.from(lab.sim.read(dst+180,28));
        const address=lab.sim.u32(job-56+28);
        assert.equal(record.readUInt32LE(),address);
        assert.equal(lab.sim.u32(0xa32de700),address);
        assert.equal(lab.sim.u32(0xa32de744),17971200);
        const dimensions=[10,12,14,16,18].map(i=>record.readUInt16LE(i));
        const half=[24,26].map(i=>record.readUInt16LE(i));
        const output=dimensions.slice(3);
        const crop=jobType===5 || jobType===21;
        assert.equal(status,id===1 ? 40197 : 0);
        assert.deepEqual(half,id===1 ? [0,0] : dimensions.slice(1,3).map(n=>n/2));
        if (id===1) assert.deepEqual(output,[5184,3888]);
        else if (crop) assert.ok(output.every((n,i)=>n>0 && n<half[i]*2));
        else assert.ok(output.every(n=>n>0));
        variants.push({status,dimensions,half});
      }
      for (const variant of variants) assert.deepEqual(variant,variants[0]);
      buffers.push({jobType,variants:variants.length,...variants[0]});
    }
  } finally {
    lab.sim.write(job+400,branch);
  }
  return {row,buffers};
}

// Retain four independent allocations without simulating DMA. Free a
// non-head slot and make sure no still-held handle is reassigned.
function checkPoolPressure(input,id,codec,pictureMode) {
  const held=[];
  function allocate(n) {
    const c=DATA+150000+n*2048;
    lab.sim.write(c,input);
    const status=invoke(0x6070b65e,{a0:c,d0:0},[0x30,24]).d0;
    const bytes=Buffer.from(lab.sim.read(c+66,10));
    const handles=[0,2,4,6,8].map(i=>bytes.readUInt16LE(i)).filter(Boolean);
    if (n===4) {
      assert.equal(status,1);
      assert.deepEqual(handles,[]);
      assert.equal(lab.sim.u32(c+28),0);
      return;
    }
    assert.equal(status,0);
    assert.equal(handles.length,4);
    const pointer=lab.sim.u32(c+28);
    for (const prev of held) {
      assert.ok(handles.every(h=>!prev.handles.includes(h)));
      assert.ok(Math.abs(pointer-prev.pointer)>=17971200);
    }
    held.push({job:c+56,handles,pointer});
  }
  for (let i=0;i<=4;i++) allocate(i);
  const buffer=inspectMovieBuffer(held[0].job,id);
  const freed=held.splice(1,1)[0];
  releaseMovieResources(freed.job,4);
  allocate(5);
  assert.equal(held[3].pointer,freed.pointer);
  assert.deepEqual(held[3].handles,freed.handles);
  while (held.length) releaseMovieResources(held.pop().job,held.length+1);
  bufferChecks.push({id,codec,pictureMode,...buffer,held:4,fifthRejected:true,slotReused:true});
}

function releaseMovieResources(job,occupied=1) {
  const selector=lab.sim.u32(job+364);
  const ids=Buffer.from(lab.sim.read(job+10,10));
  const handles=[0,2,4,6,8].map(i=>ids.readUInt16LE(i));
  assert.deepEqual(handles.map(id=>id>>>8),[selector ? 92 : 7,45,0,113,114]);
  for (const id of handles) {
    if (!id) continue;
    const index=id>>>8;
    const pool=lab.sim.u32(0x606e21a4+8*index);
    const capacity=lab.sim.u32(pool+24)&65535;
    const free=()=>lab.sim.u32(pool+20)&65535;
    const mask=lab.sim.u32(pool+4), bit=1<<((id&255)-1);
    assert.equal(free(),capacity-occupied);
    assert.equal(mask&bit,bit);
    assert.equal(invoke(0x60541de6,{d0:id,a0:0},[0xf0,40]).d0,0);
    assert.equal(free(),capacity-occupied+1);
    assert.equal(lab.sim.u32(pool+4),mask^bit);
    pools[index]??={capacity,slotBytes:lab.sim.u32(pool+12),released:0};
    pools[index].released++;
  }
}

function segment(pc,regs,stack,stop) {
  const r=lab.call(pc-base+0x50000000,regs,null,[0,0],10000,new Set([stop]),[CALLER,stack]);
  assert.equal(r.pc,stop);
  return r;
}

// Event 1 supplies the primary request tail to the registered callbacks.
// Run through slot selection and stop before the stock allocator. Resume with
// the harness buffer, retaining the callback's stack and record pointer.
let dispatchCount=0;
function dispatchControls(start,controls,src,dest) {
  const sp=DATA+90000;
  const sequence=Buffer.alloc(4);
  sequence.writeUInt32LE(++dispatchCount);
  lab.sim.write(src+40,sequence);
  const alloc=segment(0x60706408,{a0:start,d1:1},sp,0x60701caa);
  assert.equal(lab.sim.u32(0x62a6c3f0),dispatchCount);
  assert.equal(lab.sim.u32(0x62a6a5ac)&15,1);
  assert.equal(alloc.a1,src);
  assert.equal(alloc.a2,dest);
  // Continue through slot registration, admission and the preparer. Its
  // a1 is the request tail, not the beginning of the primary buffer.
  const prepared=segment(0x60701cb1,{a0:controls,a2:alloc.a2},alloc.sp,0x60702816);
  assert.equal(prepared.a2,controls);
  assert.equal(prepared.a3,src);
  assert.equal(lab.sim.u32(prepared.sp+4),dest);
  assert.equal(lab.sim.u32(prepared.sp+20),start);
  assert.equal(lab.sim.u32(0x62a6a680+392),controls+836);
  return prepared;
}

// Replay the contiguous control writes with a synthetic source record.
// Zero frame places our stack arguments directly at the block's live offsets.
function prepareControls(controls,rawKind,rawRate,dest=0,start) {
  const src=start ? lab.sim.u32(start+48)+804 : controls+10000;
  const input=Buffer.alloc(64);
  input.writeUInt32LE(rawKind);
  input.writeUInt16LE(rawRate,16);
  input.writeUInt16LE(rawRate===24 ? 24000 : rawRate,18);
  input.writeUInt16LE(rawRate===24 ? 1001 : 1,20);
  input.writeUInt32LE(dest,8);
  lab.sim.write(src,input);
  let prepared;
  if (start) prepared=dispatchControls(start,controls,src,dest);
  else {
    const stack=Buffer.alloc(60);
    stack.writeUInt32LE(controls,24-4);
    stack.writeUInt32LE(src,28-4);
    const stop=lab.call(0x60701cbc-base+0x50000000,{d0:controls,a0:controls,a2:dest},stack,
      [0,0],1000,new Set([0x60701df3]));
    assert.equal(stop.pc,0x60701df3);
  }
  const out=Buffer.from(lab.sim.read(controls,28));
  assert.equal(out.readUInt16LE(8),rawRate);
  const kind=out.readUInt32LE(24), rate=out.readUInt16LE(14);
  assert.equal(kind,({1:0,5:4,7:6})[rawKind]??rawKind);
  assert.equal(rate,Math.floor(rawRate/(({1:6,5:4,7:3,40:2})[rawKind]??1)));
  const copy=Buffer.from(lab.sim.read(controls+1384,50));
  assert.deepEqual(copy.subarray(0,4),Buffer.from(lab.sim.read(0x62a6a230,4)));
  assert.deepEqual(copy.subarray(10,12),Buffer.from(lab.sim.read(0x62a6a0f6,2)));
  const second=dest && lab.sim.read(dest+89,1)[0]===1;
  assert.equal(copy.readUInt16LE(48),copy.readUInt16LE(second?2:0));
  if (dest) assert.equal(copy[47],lab.sim.read(dest+92,1)[0]);
  return prepared;
}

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
// The caller places the predicate at +22 of a temporary structure.
// Test the two consumers independently with clear auxiliary fields.
function formatRequest(id,bit,alternate=false,gate=0) {
  const out=DATA+32768;
  const block=Buffer.alloc(4096);
  block.writeUInt16LE(bit,2048+22);
  block[3072+704]=gate;
  block[3072+718]=id;
  lab.sim.write(out,block);
  if (alternate) {
    lab.call(0x603eaaf2-base+0x50000000,{a0:out,a1:out+2048,d0:0x80000000+id,d1:0},
      Buffer.from([1,0,0,0]),[0xf0,48],100000);
  } else {
    invoke(0x60702d2f,{a0:out,a1:out+3072,d0:out+2048},[0x30,16]);
  }
  return Buffer.from(lab.sim.read(out,1024));
}

// Exercise the descriptor branch conditions independently of camera settings.
// Skip the error handler entries of the 32-way kind dispatch.
function selectionMap(formats) {
  const kinds=[0,2,3,4,6,8,9,10,11,12,13,14,15,16,17,18,21,22,30,31];
  const selected=new Set(),direct=[];
  let checks=0;
  for (const kind of kinds) for (let bits=0;bits<128;bits++) {
    const b=Buffer.alloc(16);
    b.writeUInt32LE(kind);
    b.writeUInt16LE(bits&1,4);
    b.writeUInt16LE(bits&2 ? 140 : 100,6);
    b.writeUInt16LE(bits&4 ? 31 : 30,8);
    b[10]=(bits>>3)&1;
    b[11]=(bits>>4)&1;
    b[12]=(bits>>5)&1;
    b[13]=(bits>>6)&1;
    lab.sim.write(DATA,b);
    const mode=invoke(0x604594b2,{a0:DATA},[0x80,24]).d0;
    selected.add(mode);
    checks++;
    if (bits===8 && [10,11].includes(kind)) {
      assert.equal(mode,kind===10?16:20);
      const req=formatRequest(mode,0,false,1);
      const dimensions=[16,18,20].map(i=>req.readUInt16LE(i));
      assert.deepEqual(dimensions,kind===10?[3904,2160,3840]:[4160,2160,4096]);
      direct.push({kind,mode,dimensions});
    }
  }
  const missing=formats.filter(f=>!selected.has(f.id)).map(f=>f.id);
  const extra=[...selected].filter(id=>!formats.some(f=>f.id===id)).sort((a,b)=>a-b);
  assert.deepEqual(extra,[16,20]);
  assert.deepEqual(missing,[1]);
  let gateChecks=0;
  for (const kind of [9,10,11,12]) for (let bits=0;bits<8;bits++) {
    for (const state of [0,1,2,3]) {
      const input=Buffer.alloc(20);
      input.writeUInt32LE(bits&1);
      input[4]=(bits>>1)&1;
      input.writeUInt32LE(kind,8);
      input.writeUInt32LE(bits&4,12);
      input.writeUInt32LE(state,16);
      lab.sim.write(DATA,input);
      const gate=invoke(0x6047196e,{a0:DATA},[0,0]).d0;
      assert.equal(gate,bits===7 && [10,11].includes(kind) && [1,2].includes(state) ? state : 0);
      if (gate) {
        const {mode,dimensions}=direct.find(d=>d.kind===kind);
        const req=formatRequest(mode,0,false,gate);
        assert.deepEqual([16,18,20].map(i=>req.readUInt16LE(i)),dimensions);
      }
      gateChecks++;
    }
  }
  return {checks,gateChecks,missing,extra,direct};
}

function formatMap() {
  const formats=[];
  for (let id=0;id<256;id++) {
    const ptr=invoke(0x6070c981,{d0:id},[0x80,4]).a0;
    if (!ptr) continue;
    assert.equal(lab.sim.read(ptr,1)[0],id);
    const dimensions=Buffer.from(lab.sim.read(ptr+6,6));
    const matches=[];
    for (let i=0;i<48;i++) {
      const row=invoke(0x604ad64b,{d0:i},[0,0]).a0;
      if (dimensions.equals(Buffer.from(lab.sim.read(row+8,6)))) matches.push(i);
    }
    for (const alternate of [false,true]) {
      const before=formatRequest(id,0,alternate);
      const after=formatRequest(id,1,alternate);
      assert.deepEqual(before.subarray(16,22),dimensions);
      const changes=Array.from(before.keys()).filter(i=>before[i]!==after[i]);
      assert.deepEqual(changes,alternate || id===1 ? [] : [58]);
      if (changes.length) assert.equal(after.readUInt16LE(58),1);
    }
    formats.push({id,matches});
  }
  assert.equal(formats.length,19);
  assert.equal(formats.filter(f=>f.matches.length).length,17);
  for (const [id,row] of [[11,19],[12,22],[13,27],[14,28],[19,33]])
    assert.deepEqual(formats.find(f=>f.id===id).matches,[row]);
  return formats;
}

// Isolate the later descriptor copy. The surrounding scheduler and its
// destination allocation are not present in this harness.
function checkDescriptorCopy(job) {
  const dst=DATA+96000, sp=DATA+98000;
  const args=Buffer.alloc(16);
  args.writeUInt32LE(job);
  args.writeUInt32LE(dst,4);
  args.writeUInt32LE(job+4,12);
  lab.sim.write(sp+32,args);
  lab.sim.write(dst,Buffer.alloc(928,0x55));
  segment(0x604639da,{},sp,0x60463a2d);
  assert.deepEqual(lab.sim.read(dst+640,4),lab.sim.read(job+706,4));
  assert.deepEqual(lab.sim.read(dst+248,16),lab.sim.read(job+384,16));
  return lab.sim.u32(dst+640)&65535;
}

// Preserve the formatter's actual destination. The stock caller reads it
// via a synthetic request graph and passes the predicate result internally.
function buildFormatFromRecord(dest,mode,rate,route,kind,pictureMode,trialId,repeat=false) {
  const start=DATA+49152, controls=start+1024;
  const primary=start+4096,alternate=start+8192;
  const block=Buffer.alloc(12288);
  block.writeUInt32LE(primary,48);
  block.writeUInt32LE(alternate,52);
  if (kind===undefined) {
    block.writeUInt16LE(1,1024);
    block[1024+56+718]=mode;
    block.writeUInt16LE(rate,1024+1394);
  } else {
    // Retain the request body on repeat. Independent trials use the stock
    // invalid kind sentinel so the callback detects a format change.
    if (repeat) block.set(lab.sim.read(primary,804),4096);
    else lab.sim.write(0x62a6a240,Buffer.alloc(4,255));
    lab.sim.write(modeCell,Buffer.from([pictureMode]));
  }
  block.writeUInt32LE(dest,route===1 ? 4096+812 : 8192+360);
  lab.sim.write(start,block);
  const address=0x62a6a0f5;
  const saved=Buffer.from(lab.sim.read(address,1));
  try {
    lab.sim.write(address,Buffer.from([route]));
    let descriptorField;
    if (kind!==undefined) {
      const prepared=prepareControls(controls,kind,rate,dest,start);
      assert.equal(lab.sim.read(controls+56+718,1)[0],mode);
      assert.deepEqual(lab.sim.read(controls+56+384,2),lab.sim.read(dest+90,2));
      // Optional isolated RAM experiment, after observing the stock choice.
      if (trialId!==undefined) lab.sim.write(controls+56+718,Buffer.from([trialId]));
      const id=trialId??mode, codec=lab.sim.read(dest+92,1)[0];
      const [selector,rangeEnabled]=lab.sim.read(dest+89,2);
      const probe=!repeat && rate===24 && selector===1 && rangeEnabled===0
        && !bufferChecks.some(c=>c.id===id && c.codec===codec && c.pictureMode===pictureMode);
      const input=probe ? Buffer.from(lab.sim.read(controls,1536)) : null;
      const built=segment(0x60702816,{a2:controls,a3:prepared.a3,d2:prepared.d2,d3:prepared.d3},prepared.sp,0x6070293b);
      assert.equal(built.a2,controls);
      assert.equal(lab.sim.read(controls+56+386,1)[0],pictureMode);
      assert.equal(lab.sim.read(controls+56+712,1)[0],codec);
      releaseMovieResources(controls+56);
      if (input) checkPoolPressure(input,id,codec,pictureMode);
      descriptorField=checkDescriptorCopy(controls+56);
      assert.equal(descriptorField,trialId===1 ? 0 : 255);
      // Reset slots between isolated events. This does not model consumer release.
      invoke(0x607073dd,{},[0,0]);
    } else invoke(0x60702964,{a0:start,a1:controls},[0xf0,76]);
    const selected=route===1 ? primary : alternate;
    return {
      descriptorField,changed:lab.sim.u32(controls)&65535,
      phase:lab.sim.u32(controls+1360)&65535,
      job:controls+56,
      geometry:Buffer.from(lab.sim.read(selected+16,6)),
      flag:lab.sim.u32(selected+56)>>>16,
      selector:lab.sim.read(primary+894,1)[0],
      codec:lab.sim.read(primary+895,1)[0],
      range:lab.sim.read(primary+897,1)[0]
    };
  } finally {
    lab.sim.write(address,saved);
  }
}

// Replay just the observed fields. Source bank zero and the two control
// structures for the final predicate are synthetic. Keep the codec byte
// separate from the picture mode used by cachedRangeJob.
function rangeRecord(fields,formats,pictureMode,formatInputs) {
  // Independent selector cases begin idle. Preserve state across frames.
  invoke(0x6045cd8d,{d0:0},[0,0]);
  const [selector,codec,enable,member]=fields;
  const source=DATA+1024,dest=DATA+20480,aux=DATA+8192;
  const record=Buffer.alloc(148);
  record[72]=selector;
  record[76]=codec;
  record[137]=enable;
  record[138]=member;
  lab.sim.write(0x62b0f098,Buffer.from([0]));
  lab.sim.write(0x62b0f09c,record);
  lab.sim.write(DATA,Buffer.alloc(28672));
  invoke(0x6059ac07,{a0:source+132,a1:source+8},[0xf0,60]);
  assert.deepEqual(Array.from(lab.sim.read(source+41,2)),[enable,member]);
  const stack=Buffer.alloc(8);
  stack.writeUInt32LE(aux);
  stack.writeUInt32LE(dest,4);
  lab.call(0x6057f9ed-base+0x50000000,{a0:source,a1:aux,d0:0,d1:0},stack,[0xf0,28],100000);
  const packed=Array.from(lab.sim.read(dest+89,4));
  assert.deepEqual(packed,[selector,selector===1?enable:0,member,codec]);
  const nonzero=[];
  const expectedRange=packed[1] ? [0,254,255,253,252,251].indexOf(member) : 0;
  let calls=0;
  for (const {id:mode} of formats) for (let rate=0;rate<=61;rate++) {
    lab.sim.write(aux+718,Buffer.from([mode]));
    lab.sim.write(aux+2048+1394,Buffer.from([rate,0]));
    const value=invoke(0x603cf8f8,{a0:aux,a1:aux+2048,d0:dest},[0x20,4]).d0;
    const match=(codec===1?[253,255]:[251,252,255]).includes(member);
    assert.equal(value,Number([11,12].includes(mode) && [0,1,2,3,6,8,12,15,24,25,30,50,60].includes(rate) && !!packed[1] && match));
    const request=formatRequest(mode,value);
    assert.equal(request.readUInt16LE(58),value);
    for (const route of [1,2]) {
      const result=buildFormatFromRecord(dest,mode,rate,route);
      assert.deepEqual(result.geometry,request.subarray(16,22));
      assert.equal(result.flag,route===1 ? value : 0);
      assert.deepEqual([result.selector,result.codec,result.range],[selector,codec,expectedRange]);
      calls++;
    }
    if (value) nonzero.push([mode,rate]);
  }
  const observedFlagModes=[];
  if (formatInputs) {
    const controls=aux+2048;
    prepareControls(controls,10,24,dest);
    for (const {id} of formats) {
      lab.sim.write(aux+718,Buffer.from([id]));
      const flag=invoke(0x603cf8f8,{a0:aux,a1:controls,d0:dest},[0x20,4]).d0;
      assert.equal(flag,Number(nonzero.some(([mode,rate])=>mode===id && rate===formatInputs.flagRate)));
      if (flag) observedFlagModes.push(id);
    }
  }
  const selections=[];
  let key;
  for (const kind of [10,11]) for (const rate of [24,25,30,31,50,60]) {
    const mode=(kind===10?13:18)+(codec===1 && rate<=30 ? 1 : 0);
    const result=buildFormatFromRecord(dest,mode,rate,1,kind,pictureMode);
    assert.deepEqual(result.geometry,formatRequest(mode,0).subarray(16,22));
    assert.equal(result.flag,0);
    assert.deepEqual([result.selector,result.codec,result.range],[selector,codec,expectedRange]);
    const group=packed.slice(1,3);
    const jobKey=cachedRangeJob(result.job,pictureMode,expectedRange,group);
    const selection={kind,rate,mode,descriptorField:result.descriptorField,dimensions:[0,2,4].map(i=>result.geometry.readUInt16LE(i))};
    assert.deepEqual([result.changed,result.phase],[1,0]);
    const minute=rate===24 && kind===10 && selector===1 && !enable;
    function repeatMinute(first,trialId) {
      const reference=gammaProbe(pictureMode,expectedRange,0,jobKey);
      for (let frame=1;frame<1440;frame++) {
        const warm=buildFormatFromRecord(dest,mode,rate,1,kind,pictureMode,trialId,true);
        assert.equal(warm.changed,0);
        assert.equal(warm.phase,(frame*8)%240);
        assert.deepEqual(warm.geometry,first.geometry);
        assert.deepEqual([warm.selector,warm.codec,warm.range],[selector,codec,expectedRange]);
        const next=cachedRangeJob(warm.job,pictureMode,expectedRange,group);
        assert.deepEqual(next,jobKey);
        assert.deepEqual(gammaProbe(pictureMode,expectedRange,0,next),reference);
      }
      return {frames:1440,fps:[24000,1001],phaseStep:8,curves:reference.curves,luma:reference.luma,color:reference.color};
    }
    if (minute) selection.stockMinute=repeatMinute(result);
    if (codec===0 && rate<=30) {
      // An ID change alone does not signal a new format on a warm request.
      const late=buildFormatFromRecord(dest,mode,rate,1,kind,pictureMode,mode+1,true);
      assert.equal(late.changed,0);
      assert.deepEqual(late.geometry,result.geometry);
      const trial=buildFormatFromRecord(dest,mode,rate,1,kind,pictureMode,mode+1);
      assert.deepEqual(trial.geometry,formatRequest(mode+1,0).subarray(16,22));
      assert.notDeepEqual(trial.geometry,result.geometry);
      assert.deepEqual([trial.changed,trial.phase],[1,0]);
      assert.deepEqual([trial.selector,trial.codec,trial.range,trial.flag],[selector,0,expectedRange,0]);
      assert.deepEqual(cachedRangeJob(trial.job,pictureMode,expectedRange,group),jobKey);
      selection.avcTrial=mode+1;
      selection.lateChangeRetainedGeometry=true;
      if (minute) {
        selection.trialMinute=repeatMinute(trial,mode+1);
        assert.deepEqual(selection.trialMinute.curves,selection.stockMinute.curves);
        // Positive control on the same retained body. A nominal rate change
        // without the override must rebuild the smaller stock geometry.
        const reset=buildFormatFromRecord(dest,mode,25,1,kind,pictureMode,undefined,true);
        assert.deepEqual([reset.changed,reset.phase],[1,0]);
        assert.deepEqual(reset.geometry,result.geometry);
      }
    }
    if (minute) {
      // ID 1 is absent from the selector sweep. Exercise the request only
      // in isolated RAM, with no sensor, DMA or encoder behind the builder.
      const full=buildFormatFromRecord(dest,mode,rate,1,kind,pictureMode,1);
      const dimensions=[0,2,4].map(i=>full.geometry.readUInt16LE(i));
      assert.deepEqual(dimensions,[5360,3912,5220]);
      assert.deepEqual([full.selector,full.codec,full.range,full.changed],[selector,codec,expectedRange,1]);
      assert.deepEqual(cachedRangeJob(full.job,pictureMode,expectedRange,group),jobKey);
      selection.fullHeight={dimensions,descriptorField:full.descriptorField,...repeatMinute(full,1)};
      assert.deepEqual(selection.fullHeight.curves,selection.stockMinute.curves);
    }
    selections.push(selection);
    key??=jobKey.readUInt16LE(2);
    assert.equal(jobKey.readUInt16LE(2),key);
  }
  return {packed,nonzero,observedFlagModes:formatInputs ? observedFlagModes : undefined,calls,selections,jobKey:key};
}

function rangeJob(mode,range,gate,override,flag,mask) {
  const input=Buffer.alloc(4096);
  input[386]=mode;
  input[914]=range;
  input[218]=gate;
  input[751]=override;
  input[830]=flag;
  input[908]=mask;
  lab.sim.write(DATA+4096,input);
  const forced=gate===1 && !range && !override && !(flag===1 && (mask&4));
  return readRangeKey(mode,range,forced);
}

function cachedRangeJob(src,mode,range,group) {
  const dest=DATA+4096;
  assert.deepEqual(Array.from(lab.sim.read(src+384,3)),[...group,mode]);
  invoke(0x604847ec,{a0:src,a1:src+740},[0x30,12]);
  lab.sim.write(dest,Buffer.alloc(8192));
  invoke(0x60484821,{a0:dest},[0x20,16]);
  assert.deepEqual(Array.from(lab.sim.read(dest+384,3)),[...group,mode]);
  lab.sim.write(dest+914,Buffer.from([0x55]));
  invoke(0x60488a23,{a0:dest},[0xf0,32]);
  assert.equal(lab.sim.read(dest+914,1)[0],range);
  return readRangeKey(mode,range,false);
}

function readRangeKey(mode,range,forced) {
  // Stop after the key store. Later steps require peripherals outside HLE.
  const result=lab.call(0x6046b5e0-base+0x50000000,{a0:DATA+4096},null,[0xb0,92],100000,
    new Set([0x6046bd2f]));
  assert.equal(result.pc,0x6046bd2f);
  assert.equal(result.d2,Number(forced));
  const key=forced ? 2 : range>=1 && range<=5 ? 1999+range : mode;
  assert.equal(lab.sim.u32(result.a2+8),key<<16);
  return Buffer.from(lab.sim.read(result.a2+8,4));
}

// Synthetic adapter. The REC header and the development descriptor have
// different layouts. No delivery from the recorder to this stage is assumed.
function toneTable(scratch,out) {
  const mask=Buffer.alloc(4);
  mask.writeUInt32LE(0x4134063e);
  lab.sim.write(scratch+60,mask);
  invoke(0x60518db2,{a0:scratch},[0xf0,176]);
  const ptr=lab.sim.u32(out+3828);
  assert.ok((ptr>=base && ptr+512<=base+main.length) || ptr===out+3832);
  const bytes=Buffer.from(lab.sim.read(ptr,512));
  for (let i=0;i<256;i++) assert.ok(bytes.readUInt16LE(i*2)<=1023);
  return bytes;
}

// Host application of the native luminance table to the Y plane of
// full-range yuv420p10le. Use the identity table anchors for interpolation.
async function streamTone(table) {
  const map=Array.from({length:1024},(_,value)=>{
    const i=Math.min(value>>2,254), x=i*4;
    const span=i===254 ? 7 : 4;
    const y0=table.readUInt16LE(i*2), y1=table.readUInt16LE((i+1)*2);
    return Math.round(y0+(value-x)*(y1-y0)/span);
  });
  assert.ok(map.every((v,i)=>i===0 || v>=map[i-1]));
  const lumaBytes=width*height*2;
  const frame=Buffer.alloc(width*height*3);
  let offset=0,count=0,changed=0;
  const input=createHash('sha256'), output=createHash('sha256');
  for await (const chunk of process.stdin) {
    for (let start=0;start<chunk.length;) {
      const copied=chunk.copy(frame,offset,start);
      offset+=copied;
      start+=copied;
      if (offset!==frame.length) continue;
      input.update(frame);
      let different=false;
      for (let i=0;i<lumaBytes;i+=2) {
        const value=frame.readUInt16LE(i), mapped=map[value];
        if (mapped===undefined) throw Error('Expected 10-bit little-endian samples');
        if (mapped!==value) {
          frame.writeUInt16LE(mapped,i);
          different=true;
        }
      }
      output.update(frame);
      if (!process.stdout.write(Buffer.from(frame))) await once(process.stdout,'drain');
      offset=0;
      count++;
      if (different) changed++;
    }
  }
  assert.ok(count>0 && offset===0,'Empty or truncated YUV stream');
  return {frames:count,changed,input:input.digest('hex'),output:output.digest('hex')};
}

function gammaProbe(mode,range,variant,jobKey=rangeJob(mode,range,1,1,0,0),readTone) {
  const scratch=DATA+110000; // Keep the movie formatter record live across frames.
  const req=scratch+4096,out=scratch+16384;
  const b=Buffer.alloc(32768);
  b.writeUInt32LE(req,4);
  b.writeUInt32LE(out,12);
  jobKey.copy(b,4096+8);
  b.writeUInt16LE(4096,4096+14);
  b.writeUInt16LE(2048,4096+36);
  b[4096+56]=variant;
  lab.sim.write(scratch,b);
  const key=range ? 1999+range : mode;
  assert.equal(lab.sim.u32(req+8),key<<16);
  const word=Buffer.alloc(4);
  word.writeUInt32LE(key);
  lab.sim.write(scratch+48,word);
  const status=invoke(0x605163f8,{a0:req,a1:scratch+128,d0:scratch+132,d1:scratch+136},[0xf0,28]);
  assert.equal(status.d0,1);
  const objects=[128,132,136].map(offset=>lab.sim.u32(scratch+offset));
  lab.call(0x60516ad9-base+0x50000000,{a0:scratch},null,[0xf0,16],500000);
  const curves=objects.map((ptr,i)=>{
    assert.ok(ptr>=base && ptr+656<=base+main.length);
    const dest=out+1252+640*i;
    const bytes=Buffer.from(lab.sim.read(dest,640));
    assert.deepEqual(bytes.subarray(0,512),Buffer.from(lab.sim.read(ptr+144,512)));
    assert.deepEqual(bytes.subarray(512),Buffer.from(lab.sim.read(ptr+16,128)));
    return createHash('sha256').update(bytes).digest('hex');
  });
  assert.equal(new Set(curves).size,range>=4 ? 3 : 1);
  const luma=toneTable(scratch,out);
  if (readTone) readTone(luma);
  const records=colorRecords(lab,DATA+180000,key);
  const color=createHash('sha256').update(records).digest('hex');
  return {mode,range,variant,key,objects,curves,color,luma:createHash('sha256').update(luma).digest('hex')};
}

// Replay both stock call sites. The outer descriptor admits development
// independently of the format class inside the request.
function sharpnessDispatch() {
  const scratch=DATA+180000, req=scratch+4096, out=scratch+16384;
  const descriptor=scratch+512;
  const routes=[
    {entry:0x60495013,skip:0x60495038,developed:0x60495030,registers:{d2:scratch}},
    {entry:0x60495368,skip:0x6049538a,developed:0x60495382,registers:{a3:scratch}},
  ];
  let sharedCaller;
  lab.hook_rt(0x605196b4,({sim},regs)=>{
    sharedCaller=regs.mdr;
    sim.run([],true);
  },'observe development routine caller',true);
  const rows=[];
  for (const {entry,skip,developed,registers} of routes) {
    for (const outerClass of [0,1,2]) for (const requestType of [0,15]) for (const formatClass of [1,2]) {
      const expectedCaller=outerClass ? (formatClass===1 ? 0x60519e4e : 0x60519e69) : undefined;
      const writesGain=outerClass!==0 && formatClass===1;
      const setsClassTwoFlags=outerClass!==0 && formatClass===2;
      for (const [key,expected] of [[11,[0,115,115]],[2000,[0,82,115]]]) {
        const job=Buffer.alloc(32768);
        job.writeUInt32LE(req,4);
        job.writeUInt32LE(out,12);
        job.writeUInt32LE(descriptor,20);
        job.writeUInt32LE(key,48);
        job.writeUInt16LE(outerClass<<10,512+16);
        job.writeUInt32LE(key<<16,4096+8);
        job.writeUInt16LE(48,4096+14);
        job[4096+16]=requestType;
        job.writeUInt16LE(formatClass<<10,4096+36);
        job.writeUInt32LE(0xfffe0000,16384+8);
        const sharpness=[-7,0,2];
        const gains=sharpness.map(sharp=>{
          job.writeInt8(sharp,4096+1624+100);
          lab.sim.write(scratch,job);
          sharedCaller=undefined;
          const result=lab.call(entry-base+0x50000000,registers,null,[0,0],
            100000,new Set([skip,developed]));
          assert.equal(result.pc,outerClass ? developed : skip);
          assert.equal(sharedCaller,expectedCaller);
          assert.equal(lab.sim.u32(out)&7,setsClassTwoFlags ? 3 : 0);
          assert.equal((lab.sim.u32(out+1188)>>>16)&127,setsClassTwoFlags ? 127 : 0);
          const word=lab.sim.u32(out+8);
          if (!writesGain) assert.equal(word,0xfffe0000);
          return writesGain ? word>>>16 : null;
        });
        assert.deepEqual(gains,writesGain ? expected : [null,null,null]);
        rows.push({entry,outerClass,requestType,formatClass,key,sharpness,gains,setsClassTwoFlags});
      }
    }
  }
  return rows;
}

// Compare boot-time selection with isolated calls. Aggregated counts do
// not establish whether the consumer is the live display or the encoder.
function checkGammaTrace(events,header,gamma) {
  const rows=site=>events.filter(e=>e.site===site);
  const totals=(site,field)=>{
    const counts={};
    for (const e of rows(site)) {
      const key=e.phase+'/'+field(e);
      counts[key]=(counts[key]??0)+e.hits;
    }
    return counts;
  };
  const keys=totals('gammaKey',e=>{
    assert.equal(e.caller,'605597f3');
    lab.sim.write(DATA,Buffer.from(e.fields));
    invoke(0x604a6787,{a0:DATA+32,a1:DATA},[0x30,8]);
    return lab.sim.u32(DATA+32);
  });
  assert.deepEqual(keys,totals('gammaKeyResult',e=>e.key));
  assert.ok(rows('gammaKeyResult').some(e=>['standard','configured'].includes(e.phase)
    && e.key===header[10]<<16));
  const objects=rows('gammaSelectResult').filter(e=>e.phase==='movie');
  const requests=rows('gammaSelect').filter(e=>e.phase==='movie');
  assert.ok(requests.length && objects.length);
  for (const e of requests) {
    assert.equal(e.caller,'605176fb');
    assert.deepEqual(e.fields,[0,0,2,0,0,0,0,16]);
  }
  const hits=list=>list.reduce((n,e)=>n+e.hits,0);
  assert.equal(hits(objects),hits(requests));
  const observed=new Set(objects.map(e=>e.objects.join(',')));
  const expected=new Set(gamma.filter(g=>g.mode===2 && g.range===0).map(g=>g.objects.join(',')));
  assert.deepEqual(observed,expected);
  return {mode:header[10],codec:header[44],movieLookups:hits(objects),keys};
}

// Reuse the converter's measured inputs. The movie task that normally
// connects them to this encoder context is absent from isolated replay.
function encoderParameters(input) {
  const context=DATA+240000, parameters=context+512, track=parameters+192;
  const attributes=track+32;
  const seed=Buffer.alloc(192);
  seed.writeUInt32LE(input[10],36);
  seed.writeUInt32LE(input.readUInt16LE(4),40);
  seed.writeUInt32LE(input.readUInt16LE(2),44);
  seed[65]=input[1];
  seed[71]=input[11];
  seed[74]=input[8];
  lab.sim.write(context,seed);
  lab.sim.write(parameters,Buffer.alloc(148));
  invoke(0x6053e5a7,{a0:context,a1:parameters},[0xf0,40]);
  const block=Buffer.from(lab.sim.read(parameters,148));
  const size=[16,20].map(i=>block.readUInt32LE(i));
  const secondarySize=[24,28].map(i=>block.readUInt32LE(i));
  assert.deepEqual(secondarySize,[4096,2160]);

  // Supply the size to the track writer's separate input fields. Verify
  // it also generates the same encoder parameter block via its native call.
  seed.writeUInt32LE(size[0],92);
  seed.writeUInt32LE(size[1],96);
  lab.sim.write(context,seed);
  lab.sim.write(track,Buffer.alloc(352));
  invoke(0x6053ea69,{a0:context,a1:track,d0:attributes},[0xf0,28]);
  assert.deepEqual(lab.sim.read(attributes+104,148),lab.sim.read(parameters,148));
  assert.deepEqual([8,12].map(i=>lab.sim.u32(track+i)),size);
  return {code:input[10],size,secondarySize,rateCode:input.readUInt16LE(4),
    rateField:block.readUInt32LE(8),bps:block.readUInt32LE(0)};
}

// Direct setup call on the copied context. The normal booted lab does
// not deliver MOV_COMMAND to CPU 2. Monitor CPU reads, not host copies.
function rateSetup(packet) {
  const lo=0xa32e9178, reads=[];
  lab.sim.m.setWatchpoints([{id:1,lo,hi:lo+168,kind:1}],{onLog:r=>{
    for (let i=0;i<r.size;i++) reads.push(r.addr+i-lo);
  }});
  let setup;
  try {
    setup=lab.call(0x6046efba-base+0x50000000,{a0:DATA+2048,a1:lo},null,
      [0xf0,128],20000,new Set([0x6053c36d]));
  } finally {
    lab.sim.m.setWatchpoints([]);
  }
  assert.equal(setup.pc,0x6053c36d);
  assert.ok(reads.includes(44));
  const input=Buffer.from(lab.sim.read(setup.a0,16));
  assert.equal(input[11],packet[44]);
  return {input,reads};
}

function rateProbe(packet) {
  const {input,reads}=rateSetup(packet);
  // The standalone lab lacks the booted lookup. Call the rate arithmetic
  // independently with exactly the input assembled by the stock setup.
  const scratch=DATA+4096;
  lab.sim.write(scratch,Buffer.alloc(32));
  lab.sim.write(scratch,input);
  const sum=lab.call(0x6053c1bd-base+0x50000000,{a0:scratch},null,
    [0xf0,24],20000,new Set([0x6053c32d]));
  assert.equal(sum.pc,0x6053c32d);
  assert.equal(sum.d3,packet[44]?75000000:100000000);
  const encoder=encoderParameters(input);
  assert.equal(encoder.bps,sum.d3);
  if (packet[0]===8) assert.deepEqual(encoder.size,[3840,2160]);

  const cases=[];
  const lo=0xa32e9178;
  try {
    for (const [selector,code,width,height] of [[3,2,1280,720],[6,1,1920,1080],[8,6,3840,2160],[9,5,4096,2160]]) {
      const trial=Buffer.from(packet);
      trial[0]=selector;
      trial.writeUInt16LE(23,6);
      lab.sim.write(lo,trial);
      const observed=encoderParameters(rateSetup(trial).input);
      assert.deepEqual([observed.code,...observed.size,observed.rateCode,observed.rateField],
        [code,width,height,2398,2397]);
      cases.push({selector,...observed});
    }
  } finally {
    lab.sim.write(lo,packet);
  }
  return {input:Array.from(input),bps:sum.d3,readOffsets:[...new Set(reads)].sort((a,b)=>a-b),encoder,cases};
}

// Separate direct call to the recorder block builder with a blank auxiliary
// structure. Hold all other inputs fixed for each one-field comparison.
function recorderProbe(packet) {
  const output=DATA+8192, source=DATA+9216, aux=DATA+10240;
  function build(input) {
    lab.sim.write(source,input);
    lab.sim.write(aux,Buffer.alloc(324));
    lab.sim.write(output,Buffer.alloc(472));
    invoke(0x6047009f,{a0:output,a1:source,d0:aux},[0xf0,148]);
    const block=Buffer.from(lab.sim.read(output,472));
    // Stop after writing the fixed OMDS parameters, before thumbnail handling.
    const result=lab.call(0x6053f05d-base+0x50000000,{a0:output,a1:DATA+12000,d0:0},
      null,[0xf0,64],20000,new Set([0x6053f53e]));
    assert.equal(result.pc,0x6053f53e);
    const tag=Buffer.from(lab.sim.read(lab.sim.u32(result.sp+24),523));
    assert.equal(tag.toString('ascii',0,4),'OMDS');
    assert.equal(tag.readUInt32BE(4),519);
    assert.equal(tag.toString('ascii',8,12),'prms');
    assert.equal(tag[282],block[196]);
    assert.equal(tag[520],block[444]);
    assert.equal(tag.readUInt16BE(521),block.readUInt16LE(446));
    for (let i=0;i<6;i+=2) assert.equal(tag.readInt16BE(431+i),block.readInt16LE(352+i));
    return block;
  }
  const block=build(packet);
  const ranges=[];
  if (packet[10]===2) {
    for (const [value,index,mode] of [[254,1,15],[255,2,16],[253,3,19],[252,4,20],[251,5,21]]) {
      const select=d0=>invoke(0x6046ee51,{d0,d1:value},[0x80,4]).d0;
      assert.equal(select(0),0);
      const alternate=Buffer.from(packet);
      alternate[14]=select(1);
      assert.equal(alternate[14],index);
      const tagged=build(alternate);
      assert.equal(tagged[196],mode);
      assert.equal(tagged[444],packet[44]===0?1:index===3?18:14);
      ranges.push({value,index,mode:tagged[196],codec:tagged[444]});
    }
  }
  function compare(offset,value,expected) {
    const alternate=Buffer.from(packet);
    if (offset===160) alternate.writeInt16LE(value,offset);
    else alternate[offset]=value;
    const other=build(alternate);
    const changed=Array.from(block.keys()).filter(i=>block[i]!==other[i]);
    assert.deepEqual(changed,expected);
  }
  assert.equal(block.readInt16LE(352),packet.readInt16LE(160));
  assert.equal(block[444],packet[44]?14:1);
  const colorModeCodes=[9,10,11,17];
  const expectedMode=packet[10]===11 ? colorModeCodes[packet[12]-1]??9 : packet[10];
  assert.equal(block[196],expectedMode);
  const testedColorSlots=[];
  if (packet[10]===11) for (const [i,mode] of colorModeCodes.entries()) {
    const alternate=Buffer.from(packet);
    alternate[12]=i+1;
    const tagged=build(alternate);
    assert.equal(tagged[196],mode);
    assert.equal(tagged[444],block[444]);
    testedColorSlots.push({slot:i+1,mode});
  }
  const alternateNoise=packet.readInt16LE(160)===1?-2:1;
  const noiseBytes=Buffer.alloc(2);
  noiseBytes.writeInt16LE(alternateNoise);
  compare(160,alternateNoise,[352,353].filter((i,j)=>packet[160+j]!==noiseBytes[j]));
  compare(44,packet[44]^1,[444]);
  if ([2,3].includes(packet[10])) compare(10,packet[10]^1,[196]);
  const captureRates=[0,15,50,60,120].map(rate=>{
    const alternate=Buffer.from(packet);
    alternate.writeUInt16LE(rate,8);
    const scaled=build(alternate).readUInt16LE(446);
    assert.equal(scaled,rate*100);
    return {rate,scaled};
  });
  return {mode:block[196],codec:block[444],noise:block.readInt16LE(352),ranges,testedColorSlots,captureRates};
}

// Use a synthetic MVR_MAIN envelope around either a captured or a test payload.
// Stop before the kernel posts the packet to MVR_MOVIE.
function movieStart(state,source,bootedPacket) {
  const b=Buffer.alloc(288);
  const message=DATA+32, request=DATA+64, context=DATA+128, payload=DATA+224;
  for (const [i,v] of [0x2001,16,message,request,context].entries()) b.writeUInt32LE(v,i*4);
  b.writeUInt32LE(16,40);
  b.writeUInt32LE(payload,44);
  b.writeUInt32LE(message,68);
  b.writeUInt16LE(state,128);
  source.copy(b,224);
  lab.sim.write(DATA,b);
  const cache=0x62f57a78;
  lab.sim.write(cache-2,Buffer.alloc(66));
  const r=lab.call(0x604841de-base+0x50000000,{a0:DATA},null,[0x20,12],20000,
    new Set([0x604843b7,0x6048702d]));
  assert.equal(lab.sim.read(context+35,1)[0],2);
  if (state===3) {
    assert.equal(r.pc,0x604843b7);
    assert.equal(r.a3,0x60486c8c);
    assert.equal(lab.sim.read(cache-2,1)[0],1);
    assert.deepEqual(Buffer.from(lab.sim.read(cache,64)),source);
    return {cached:true};
  }
  assert.equal(r.pc,0x6048702d);
  assert.notEqual(r.a0,0);
  // The stock allocator leaves padding unspecified. Initialize it for an
  // isolated byte comparison without including unrelated heap contents.
  lab.sim.write(r.a0,Buffer.alloc(168));
  const pack=lab.call(0x6048702d-base+0x50000000,{a0:r.a0,a2:r.a2,a3:r.a3,d3:r.d3},null,[0,0],20000,
    new Set([0x60487034]),[CALLER,r.sp]);
  assert.equal(pack.pc,0x60487034);
  assert.deepEqual(Buffer.from(lab.sim.read(r.a0+160,6)),source.subarray(52,58));
  // The booted packer sees camera settings absent from a hermetic ROM call.
  // Use its complete output to drive the stock posting code.
  if (bootedPacket) lab.sim.write(r.a0,bootedPacket);
  const {a2,a3,d3}=pack;
  const post=lab.call(0x60487034-base+0x50000000,{a2,a3,d3},null,[0,0],20000,
    new Set([0x6004d171]),[CALLER,pack.sp]);
  assert.equal(post.pc,0x6004d171);
  assert.equal(post.d0,0x2003);
  assert.equal(lab.sim.u32(post.a0+4),16);
  const msg=lab.sim.u32(post.a0);
  assert.equal(lab.sim.u32(msg),0x2002);
  assert.equal(lab.sim.u32(msg+8),21);
  assert.equal(lab.sim.u32(msg+12),r.a0);
  const packet=Buffer.from(lab.sim.read(r.a0,168));
  assert.deepEqual(packet.subarray(160,166),source.subarray(52,58));
  return {packet,msg};
}

function moviePacket(state,noise,fields) {
  const source=Buffer.alloc(64);
  source.writeInt16LE(noise,52);
  source.writeInt16LE(-2,54);
  source.writeInt16LE(1,56);
  const {cached,packet,msg}=movieStart(state,source);
  if (cached) return {state,noise,cached};
  const context=DATA+128;
  // Deliver the outgoing envelope directly to the second wrapper in state 0.
  const next=Buffer.from(lab.sim.read(DATA,224));
  next.fill(0,128);
  next.writeUInt32LE(0x2003,0);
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
  const recorder=fields?.header?recorderProbe(packet):undefined;
  const rate=fields?.header?rateProbe(packet):undefined;
  return {state,noise,queue:0x2003,command:21,packet,selectorArgs,rate,recorder};
}
// Deliver the exact packet built from an observed TAKE_FUNC request.
// CPU 2 scheduling is represented by this explicit queue handoff.
function replayMovieQueue(observed,fields) {
  const source=Buffer.from(observed.source), bootedPacket=Buffer.from(observed.packet);
  assert.equal(source.length,64);
  assert.equal(bootedPacket.length,168);
  const {packet,msg}=movieStart(4,source,bootedPacket);
  assert.deepEqual(packet,bootedPacket);
  assert.deepEqual(Array.from(packet.subarray(0,56)),fields.header);
  const b=Buffer.alloc(224);
  const message=DATA+32, request=DATA+64, context=DATA+128;
  for (const [i,value] of [0x2003,21,message,request,context].entries()) b.writeUInt32LE(value,4*i);
  b.set(lab.sim.read(msg,16),32);
  const payload=b.readUInt32LE(44), destination=0xa32e9178;
  b.writeUInt32LE(message,68);
  lab.sim.write(DATA,b);
  lab.sim.write(destination,Buffer.alloc(168,0x55));
  invoke(0x60070b4c,{d0:42},[0,0]);
  // Ignore the bulk copy when listing individual receiver field reads.
  const reads=new Set();
  lab.sim.m.setWatchpoints([payload,destination].map((lo,i)=>({id:i+1,lo,hi:lo+168,kind:1})),{
    onLog:r=>{
      if ([0x50002909,0x60489ac0].includes(r.pc)) return;
      for (let i=0;i<r.size;i++) reads.add(r.addr-(r.id===1?payload:destination)+i);
    }
  });
  let result;
  try {
    result=invoke(0x6048981e,{a0:DATA},[0x30,16]);
  } finally {
    lab.sim.m.setWatchpoints([]);
  }
  assert.equal(result.d0&65535,0);
  assert.equal(lab.sim.u32(context)&65535,1);
  assert.equal(lab.sim.read(context+20,1)[0],1);
  assert.deepEqual(lab.sim.read(destination,168),new Uint8Array(packet));
  assert.ok(reads.has(0) && reads.has(44));
  assert.ok([...reads].every(offset=>offset<160 || offset>=166));
  return {copiedBytes:168,receiverState:1,readOffsets:[...reads].sort((a,b)=>a-b),
    recorder:recorderProbe(packet),rate:rateProbe(packet)};
}

function movieQueueBuffers() {
  return [[6,36,4386816],[8,9,17003520],[9,9,17832960]].map(([selector,slots,spacing])=>{
    invoke(0x60470661,{d0:selector},[0xc0,12]);
    assert.equal(lab.sim.u32(0x62f579dc)&65535,slots);
    const pointers=Array.from({length:slots},(_,i)=>lab.sim.u32(0x62f57928+4*i));
    for (let i=1;i<slots;i++) assert.equal(pointers[i]-pointers[i-1],spacing);
    return {selector,slots,spacing};
  });
}

function movieFrameDescriptors() {
  const job=DATA+248000, record=job+800, aux=job+740, stack=job+8192, key=stack+36;
  const cases=[
    [6,7,1920,1080,[[1920,2088960],[2016,2924544]]],
    [8,9,3840,2160,[[3968,8570880],[3936,11335680]]],
    [9,10,4096,2160,[[4224,9123840],[4128,11888640]]]
  ];
  return cases.flatMap(([selector,kind,width,height,variants])=>variants.flatMap(([pitch,planeOffset],variant)=>[0,1].map(useRing=>{
    invoke(0x60470661,{d0:selector},[0xc0,12]);
    lab.sim.write(0x62f579b8,Buffer.alloc(36));
    const seed=Buffer.alloc(4896);
    seed[712]=variant;
    seed[751]=useRing;
    seed[752]=30;
    seed[830]=1;
    seed[902]=selector;
    lab.sim.write(job,seed);
    lab.sim.write(key,Buffer.alloc(9));
    const selected=segment(0x60487383,{a2:key,a3:job},stack,0x604873ae);
    assert.equal(selected.d2&65535,0);
    assert.deepEqual(lab.sim.read(key,9),new Uint8Array([variant,1,selector,30,0,0,0,0,useRing]));
    const descriptor=lab.sim.u32(record+3264);
    assert.notEqual(descriptor,0);
    assert.deepEqual(Array.from(lab.sim.read(descriptor+12,2)),[kind,variant]);
    const address=useRing?lab.sim.u32(0x62f57928):0xe0527400;
    const result=invoke(0x6046d0e3,{a0:job,a1:aux,d0:record},[0xf0,88]);
    assert.equal(result.d0&65535,0);
    const row=Buffer.from(lab.sim.read(record+1832,16));
    assert.deepEqual([row.readUInt32LE(),row.readUInt32LE(4)], [address,address+planeOffset]);
    assert.deepEqual([10,12,14].map(i=>row.readUInt16LE(i)),[pitch,width,height]);
    assert.equal(lab.sim.u32(record+160),useRing?address:0);
    assert.equal(lab.sim.read(0x62f579b8,1)[0],useRing?4:0);
    assert.equal(lab.sim.u32(0xa32de708),address);
    const registeredBytes=lab.sim.u32(0xa32de74c);
    assert.equal(registeredBytes,pitch*height*1.5);
    if (useRing) {
      invoke(0x604707e2,{d0:address,d1:4},[0xe0,28]);
      assert.equal(lab.sim.read(0x62f579b8,1)[0],0);
    }
    return {selector,kind,variant,useRing,pitch,width,height,planeOffset,registeredBytes};
  })));
}

function movieSideOutputSizes() {
  const job=DATA+248000, key=job+8192;
  const marker=0x62f57ab9;
  const saved=lab.sim.read(marker,1);
  try {
    const checks=[];
    for (const [width,height,code,expected] of [[3840,2160,4,0],[4096,2160,5,0],[5184,3888,3,40197]]) {
      const input=Buffer.alloc(4100);
      input[752]=30;
      input[830]=1;
      input.writeUInt16LE(width,872);
      input.writeUInt16LE(height,874);
      input[902]=8;
      input.writeUInt32LE(4,908);
      lab.sim.write(job,input);
      lab.sim.write(marker,Buffer.alloc(1));
      lab.sim.write(key,Buffer.alloc(9));
      const status=invoke(0x60488dd0,{a0:job,a1:key},[0xf0,36]).d0;
      assert.equal(status,expected);
      assert.equal(lab.sim.read(key+5,1)[0],code);
      let repeatStatus;
      if (status) {
        assert.equal(lab.sim.read(marker,1)[0],1);
        repeatStatus=invoke(0x60488dd0,{a0:job,a1:key},[0xf0,36]).d0;
        assert.equal(repeatStatus,0);
        assert.equal(lab.sim.read(key+5,1)[0],code);
      }
      checks.push({width,height,code,status,repeatStatus});
    }
    return checks;
  } finally {
    lab.sim.write(marker,saved);
  }
}

function moviePacking(fields) {
  return (fields?[4,6]:[3,4,6]).map(state=>{
    const off=moviePacket(state,-2,fields), high=moviePacket(state,1,fields);
    if (off.cached) return {state,cached:off.cached && high.cached};
    const changed=Array.from(off.packet.keys()).filter(i=>off.packet[i]!==high.packet[i]);
    assert.deepEqual(changed,[160,161]);
    assert.deepEqual(off.selectorArgs,high.selectorArgs);
    assert.deepEqual(off.rate,high.rate);
    return {state,recorder:[off.recorder,high.recorder].filter(Boolean),rate:off.rate,returned:!!fields?.header,selectorArgs:off.selectorArgs,queue:off.queue,command:off.command,receiverState:0,copiedBytes:168,changed};
  });
}
try {
  // MVR_MAIN translates a MOV_COMMAND number before looking up its handler.
  const queue=Buffer.from(lab.sim.read(0x60043622,2)).readUInt16LE();
  assert.equal(queue,0x2001);
  const movieCommands=[];
  for (const [command,index] of [[1,0],[2,1],[16,2],[17,4],[23,5],[26,3]]) {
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
  // Exercise the stock scale consumer independently of movie REC.
  const scaleRows=new Set(), table=0x60663674;
  lab.sim.m.setWatchpoints([{id:1,lo:table,hi:table+48*24,kind:1}],{
    onLog:r=>scaleRows.add(Math.floor((r.addr-table)/24))
  });
  let scaleChecks=0;
  for (const index of indices) {
    for (const kind of [0,3,1]) {
      const i=kind===1 ? 10 : index<48 ? index : 0;
      const row=main.subarray(0x60663674-base+i*24,0x60663674-base+i*24+24);
      const width=row.readUInt16LE(8);
      for (const factor of [1,3,5]) {
        if (width*factor>65535) continue;
        for (const bits of [0,1,7]) {
          const context=Buffer.alloc(172), descriptor=Buffer.alloc(1600);
          context.writeUInt32LE(DATA+256,4);
          descriptor[16]=kind;
          descriptor[1585]=kind===0 ? index : 27;
          descriptor[1095]=kind===3 ? index : 31;
          descriptor[56]=(bits<<5)|31;
          descriptor.writeUInt16LE(width*factor,38);
          lab.sim.write(DATA,context);
          lab.sim.write(DATA+256,descriptor);
          scaleRows.clear();
          invoke(0x60501d7c,{a0:DATA},[0xf0,20]);
          assert.deepEqual([...scaleRows],[i]);
          const out=Buffer.from(lab.sim.read(DATA+164,8));
          const extended=kind!==1 && factor!==1;
          const x=extended && kind===0 ? 2*bits+1 : 1;
          const y=extended ? factor : 1;
          assert.deepEqual([out.readUInt32LE(),out.readUInt32LE(4)],
            [row.readUInt32LE()*row[22]*x,row.readUInt32LE(4)*row[23]*y],
            JSON.stringify({index,kind,factor,bits}));
          scaleChecks++;
        }
      }
    }
  }
  lab.sim.m.setWatchpoints([]);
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
  const matrices=Array.from(new Map(mixes.map(m=>[m.join(","),m])).values(),check);
  for (const row of [[0,0,0],[12,-12,0],[3,-7,1],[100,-50,-49],[-50,100,-49]]) {
    const input=[...row,...row,...row];
    writeMatrix(DATA,input);
    invoke(0x605144ef,{a0:DATA+32,a1:DATA},[0xf0,20]);
    assert.deepEqual(readMatrix(DATA+32),normalize(input));
  }
  lab.install_base_stubs();
  initMovieResources();
  // Let stock code assemble both callback tables, stopping before device setup.
  const tables=DATA+94000;
  segment(0x607017e3,{},tables,0x60701876);
  segment(0x60705f7f,{a1:tables+68},tables-256,0x607062c7);
  const dispatch={handler:lab.sim.u32(0x62a6a634),callback:lab.sim.u32(0x62a6a538)};
  assert.deepEqual(dispatch,{handler:0x6070606b,callback:0x60701c9e});
  for (const path of paths) {
    for (const {formatDispatch:r,formatGate,eventAdmission,jobMode,movieFields} of JSON.parse(readFileSync(path)).observations) {
      if (jobMode && movieFields) assert.deepEqual(jobMode,{source:1,mode:movieFields.header[10]});
      if (eventAdmission!==undefined) assert.equal(eventAdmission,1);
      if (formatGate) assert.deepEqual(formatGate,[0,0]);
      if (r) assert.deepEqual({handler:r.handler,callback:r.callback},dispatch);
    }
  }
  // Observed on both standard boots. A cleared byte rejects both 4K kinds.
  for (const d0 of [10,11]) assert.equal(invoke(0x603cf88e,{d0},[0,0]).d0,1);
  lab.sim.write(0x62a6a008,Buffer.from([1]));
  let controlChecks=0;
  for (let code=1;code<=41;code++) for (const rate of [24,30,60,120,121,240]) {
    prepareControls(DATA,code,rate);
    controlChecks++;
  }
  withFormatInputs({flagRate:24,alternatives:[80,125]},()=>{
    const dest=DATA+12000;
    for (const selector of [0,1]) {
      lab.sim.write(dest,Buffer.alloc(96));
      lab.sim.write(dest+89,Buffer.from([selector]));
      prepareControls(DATA,10,60,dest);
    }
  });
  const formats=formatMap();
  const outputTables=movieOutputTables();
  const selection=selectionMap(formats);
  let converterChecks=0;
  for (const d0 of [0,1]) for (let d1=0;d1<256;d1++) {
    const setup=invoke(0x60465601,{d0,d1},[0x80,4]).d0;
    const recorder=invoke(0x6046ee51,{d0,d1},[0x80,4]).d0;
    assert.equal(setup,recorder);
    converterChecks++;
  }
  let rangeChecks=0;
  for (const mode of [2,3,11]) for (const range of [0,1,2,3,4,5,6,255])
    for (const gate of [0,1]) for (const override of [0,1])
      for (const flag of [0,1]) for (const mask of [0,4]) {
        rangeJob(mode,range,gate,override,flag,mask);
        rangeChecks++;
      }
  const gamma=[];
  for (const mode of [2,3,11]) {
    for (let range=0;range<=5;range++) {
      const pair=[0,1].map(v=>gammaProbe(mode,range,v));
      assert.notDeepEqual(pair[0].curves,pair[1].curves);
      gamma.push(...pair);
    }
  }
  assert.equal(new Set(gamma.map(row=>row.curves.join(','))).size,12);
  const [natural,muted]=[2,3].map(mode=>gamma.find(g=>g.mode===mode && !g.range && !g.variant));
  assert.deepEqual(natural.curves,muted.curves);
  assert.notEqual(natural.luma,muted.luma);
  assert.notEqual(natural.color,muted.color);
  const colorScratch=DATA+180000;
  const baseColor=colorRecords(lab,colorScratch,11);
  let saturationChecks=0;
  for (let sector=0;sector<12;sector++) for (let step=-5;step<=5;step++) {
    const saturation=Array(12).fill(0);
    saturation[sector]=step;
    const out=colorRecords(lab,colorScratch,11,saturation);
    checkColorSaturation(lab,out,saturation);
    for (let record=0;record<12;record++) out.writeUInt16LE(0,24*record+20);
    assert.deepEqual(out,baseColor);
    saturationChecks++;
  }
  // Replay standard-range observations using the measured mode and codec.
  // The range-record selector is synthetic here, distinct from header[0].
  const standardJobs=[];
  for (const path of traceGamma ? [] : paths) {
    const {observations}=JSON.parse(readFileSync(path));
    const row=observations.find(r=>r.stage==='started');
    if (!row?.jobMode || !row.movieFields || row.movieFields.header[14]!==0) continue;
    const mode=row.jobMode.mode, codec=row.movieFields.header[44];
    if (standardJobs.some(j=>j.mode===mode && j.codec===codec)) continue;
    const result=withFormatInputs(row.formatInputs,()=>rangeRecord([1,codec,0,254],formats,mode,row.formatInputs));
    assert.equal(result.jobKey,mode);
    const {stockMinute}=result.selections.find(s=>s.kind===10 && s.rate===24);
    standardJobs.push({mode,codec,...stockMinute});
  }
  const gammaTraces=traceGamma ? paths.map(path=>{
    const events=JSON.parse(readFileSync(resolve(path,'../modes.json')));
    const {observations}=JSON.parse(readFileSync(path));
    const {header}=observations.find(r=>r.stage==='started').movieFields;
    const report=checkGammaTrace(events,header,gamma);
    if (observations.some(r=>'formatRoute' in r)) {
      report.routes=observations.map(r=>r.formatRoute);
      assert.ok(report.routes.every(route=>[1,2].includes(route)));
      report.formatCallerHits=events.filter(e=>e.site==='formatCaller').reduce((n,e)=>n+e.hits,0);
    }
    if (events.some(e=>e.phase.startsWith('range'))) {
      const sweep=JSON.parse(readFileSync(resolve(path,'../sweep.json')));
      const members=header[44] ? [254,255,253,252,251,0] : [254,255,252,251,0];
      assert.deepEqual(sweep.map(row=>row.stage),members.map(n=>'range'+n));
      report.sweep=sweep.map(({stage,movieFields,formatInputs,jobMode},i)=>{
        const index=movieFields.header[14];
        assert.equal(index,[0,254,255,253,252,251].indexOf(members[i]));
        assert.equal(movieFields.header[44],header[44]);
        const keys=events.filter(e=>e.phase===stage && e.site==='gammaKeyResult').map(e=>e.key>>>16);
        assert.deepEqual(keys,[11,2]);
        const group=movieFields.rangeGroup;
        assert.deepEqual(group,index ? [1,Number(stage.slice(5))] : [0,254]);
        const mode=jobMode?.mode??movieFields.header[10];
        if (jobMode) assert.deepEqual(jobMode,{source:1,mode:movieFields.header[10]});
        const records=movieFields.rangeRecords;
        assert.deepEqual(records,[0,1].map(selector=>[selector,header[44],...group]));
        for (const selector of [0,1]) {
          const calls=events.filter(e=>e.phase==='isolated-'+stage+'-'+selector && e.site==='rangeProperties');
          assert.deepEqual(calls.map(e=>e.group),[group]);
          assert.equal(calls[0].hits,1);
        }
        const decisions=withFormatInputs(formatInputs,()=>records.map(fields=>rangeRecord(fields,formats,mode,formatInputs)));
        const jobKey=Buffer.alloc(4);
        jobKey.writeUInt16LE(decisions[1].jobKey,2);
        for (const variant of [0,1]) {
          const reference=gamma.find(g=>g.mode===mode && g.range===index && g.variant===variant);
          assert.deepEqual(gammaProbe(mode,index,variant,jobKey),reference);
        }
        return {stage,index,keys,group,formatInputs,jobMode,decisions,jobKey:jobKey.readUInt16LE(2)};
      });
      report.setupHits=events.filter(e=>e.site==='rangeSetup').reduce((n,e)=>n+e.hits,0);
      report.rangeHits=events.filter(e=>e.site==='rangeKey').reduce((n,e)=>n+e.hits,0);
    }
    return report;
  }) : [];
  const selectors=[];
  let builderChecks=0, filmChecks=0, orderSensitive=0;
  for (let id=0;id<256;id++) {
    const ptr=invoke(0x60514687,{d0:id},[0,0]).a0;
    if (ptr) selectors.push(id);
    else if (id!==0) continue;
    for (const {product} of matrices) {
      writeMatrix(DATA,product);
      lab.sim.write(DATA+128,Buffer.alloc(24,0x55));
      lab.call(0x605147a2-base+0x50000000,{a0:DATA+128,a1:DATA,d0:11,d1:id},
        Buffer.alloc(20),[0xf0,84],20000);
      const expected=normalize(ptr ? compose(readMatrix(ptr),product) : product);
      assert.deepEqual(readMatrix(DATA+128),expected,JSON.stringify({id,product}));
      assert.equal(lab.sim.u32(DATA+144)>>>16,0);
      assert.equal(lab.sim.u32(DATA+148),0x55555555);
      builderChecks++;
      if (!ptr) continue;
      // Caduceus applies the mix on the left, after the stock adjustment.
      invoke(0x60514290,{a0:DATA+160,a1:DATA,d0:ptr},[0xf0,116]);
      const mixed=compose(product,readMatrix(ptr));
      assert.deepEqual(readMatrix(DATA+160),mixed);
      invoke(0x605144ef,{a0:DATA+192,a1:DATA+160},[0xf0,20]);
      const result=normalize(mixed);
      assert.deepEqual(readMatrix(DATA+192),result);
      if (result.some((x,i)=>x!==expected[i])) orderSensitive++;
      filmChecks++;
    }
  }
  assert.ok(orderSensitive>0);
  assert.deepEqual(selectors,[1,2,3,4,...[145,161,177].flatMap(start=>
    Array.from({length:8},(_,i)=>start+i))]);
  if (tonePreview) {
    assert.equal(standardJobs.length,1,'Expected a standard-range recording capture');
    const job=standardJobs[0];
    assert.ok([2,3].includes(job.mode),'Expected Natural or Muted');
    let table;
    const selected=gammaProbe(job.mode,0,0,undefined,bytes=>{table=bytes;});
    assert.equal(selected.luma,job.luma);
    const stream=await streamTone(table);
    console.error(JSON.stringify({mode:job.mode,codec:job.codec,luma:job.luma,...stream}));
  } else {
    const queueBuffers=movieQueueBuffers();
    const frameDescriptors=movieFrameDescriptors();
    const sideOutputSizes=movieSideOutputSizes();
    const queueReplay=[];
    for (const path of paths) {
      const {observations,noiseTrial,codecMenu}=JSON.parse(readFileSync(path));
      const started=observations.find(row=>row.stage==='started');
      if (!started?.movieRequest) continue;
      const requests=JSON.parse(readFileSync(resolve(path,'../movie-requests.json')));
      const configure=codecMenu?[['configure','TAKE_FUNC_CP',2,true],['configure','TAKE_FUNC_CP',1,true]]:[];
      assert.deepEqual(requests.map(r=>[r.phase,r.task,r.command,r.sync]),[...configure,
        ['record','TAKE_FUNC',16,true],['stop','TAKE_FUNC',26,true],
        ['stop','TAKE_FUNC',17,false],['stop','TAKE_FUNC',23,true]]);
      const replay=replayMovieQueue(started.movieRequest,started.movieFields);
      if (noiseTrial!==undefined) assert.equal(replay.recorder.noise,noiseTrial===3?-2:1);
      queueReplay.push({codec:started.movieFields.header[44],mode:started.movieFields.header[10],noiseTrial,
        configureCommands:configure.length?configure.map(r=>r[2]):undefined,
        commands:requests.slice(configure.length).map(r=>r.command),...replay});
    }
    const packing=moviePacking();
    const replay=Array.from(headers,([group,fields])=>({group,fields,results:moviePacking(fields)}));
    console.log(JSON.stringify({sha,selection,dispatch,pools,queueBuffers,frameDescriptors,sideOutputSizes,queueReplay,bufferChecks,outputTables,standardJobs,saturationChecks,dispatchCount,controlChecks,movieCommands,geometryChecks:indices.length,scaleChecks,formats,converterChecks,rangeChecks,gamma,gammaTraces,sharpnessDispatch:sharpnessDispatch(),builderChecks,filmChecks,orderSensitive,selectors,matrices,moviePacking:packing,replay},null,2));
  }
} finally {
  lab.close();
}
