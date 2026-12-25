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
const {HLE,DATA}=await import(new URL('src/lab/hle.mjs',root));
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
  for (const path of paths) {
    const {observations}=JSON.parse(readFileSync(path));
    mixes.push(observations.find(r=>r.stage==='selected').profile.mix);
  }
  console.log(JSON.stringify({sha,movieCommands,geometryChecks:indices.length,matrices:mixes.map(check)},null,2));
} finally {
  lab.close();
}
