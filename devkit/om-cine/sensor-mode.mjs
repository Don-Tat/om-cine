// Isolated E147 replay of the camera front end's movie mode request.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const [dir]=process.argv.slice(2);
if (!dir) throw Error('Expected the pinned om-emu emu directory');
process.env.OM_EMU_MODEL='E147';
const root=pathToFileURL(resolve(dir)+'/');
const {loadImage,ORIGINAL}=await import(new URL('checks/lib/env.mjs',root));
const {HLE,DATA,CALLER}=await import(new URL('src/lab/hle.mjs',root));
const lock=JSON.parse(readFileSync(new URL('UPSTREAM.lock.json',import.meta.url)));
assert.equal(createHash('sha256').update(readFileSync(ORIGINAL)).digest('hex'),lock.firmware.MAIN_SHA);

const base=0x60021020;
const lab=new HLE({rom:loadImage(),createHash});
const {sim}=lab;
lab.install_base_stubs();
const call=(pc,regs,frame)=>lab.call(pc-base+0x50000000,regs,null,frame,20000);
const half=address=>Buffer.from(sim.read(address,2)).readUInt16LE();

function checkMode({mode,rate,primaryFlag=0,rateOverride=false,profile,tableRow,timing}) {
  const request=DATA, primary=request+192, secondary=primary+92, sensor=secondary+92;
  const input=sensor+64, settings=input+112, allocations=input+256;
  sim.write(request,Buffer.alloc(4096));
  const requestRecord=Buffer.alloc(192);
  requestRecord.writeUInt16LE(7);
  [primary,secondary,sensor].forEach((address,i)=>requestRecord.writeUInt32LE(address,4+4*i));
  sim.write(request,requestRecord);
  const first=Buffer.alloc(92,0x5a);
  first.writeInt16LE(-1,4);
  first.writeUInt32LE(rateOverride ? settings : 0,32);
  first.writeUInt16LE(primaryFlag,44);
  sim.write(primary,first);
  sim.write(secondary,Buffer.alloc(92,0xa5));

  // EXP normalizes its input into a short record, then serializes the
  // companion configuration from that record.
  const controls=Buffer.alloc(112);
  controls.writeUInt32LE(mode);
  controls.writeUInt16LE(rate,12);
  controls.writeUInt16LE(rate,14);
  sim.write(input,controls);
  assert.equal(call(0x6057ebbb,{a0:input,a1:settings,d0:0},[0xb0,16]).pc,CALLER+7);
  assert.equal(call(0x6057eee1,{a0:input,a1:settings,d0:sensor},[0xf0,40]).pc,CALLER+7);
  assert.deepEqual([sim.u32(sensor),half(sensor+20)],[mode,rate]);
  const sensorBytes=Buffer.from(sim.read(sensor,64));

  const storage=[];
  lab.hook_rt(0x6017f0fb,(hle,regs)=>{
    const address=allocations+160*storage.length;
    storage.push({bytes:regs.d0,address});
    hle.finish(regs,{a0:address});
  },'allocate isolated movie sequence records');
  lab.hook_rt(0x60075f73,(hle,regs)=>hle.finish(regs,{d0:0}),'model movie sequence lock');
  lab.hook_rt(0x60075fbc,(hle,regs)=>hle.finish(regs),'release movie sequence lock');
  lab.hook_rt(0x6017e76e,(hle,regs)=>hle.finish(regs),'sink movie sequence diagnostics');
  const posts=[];
  lab.hook_rt(0x6017e0dc,(hle,regs)=>{
    assert.equal(regs.d0,0);
    posts.push({queue:Buffer.from(sim.read(regs.a1,4)).toString('ascii'),record:sim.u32(regs.d1)});
    hle.finish(regs,{d0:0});
  },'observe native movie sequence queue post');
  sim.write(0x62a4d700,Buffer.alloc(20));
  const submitted=call(0x60182184,{a0:request,d0:1,a1:0},[0xf0,28]);
  assert.equal(submitted.pc,CALLER+7);
  assert.equal(submitted.d0,0);
  assert.deepEqual(storage.map(entry=>entry.bytes),[136,92,92,64,136,60]);
  assert.deepEqual(posts,[{queue:'INFN',record:storage[4].address},
    {queue:'SQMV',record:storage[4].address}]);
  const copied=[0x62a4d708,0x62a4d70c,0x62a4d710].map(address=>sim.u32(address));
  assert.deepEqual(copied,storage.slice(1,4).map(entry=>entry.address));
  for (const [index,bytes] of [first,Buffer.from(sim.read(secondary,92)),sensorBytes].entries())
    assert.deepEqual(Buffer.from(sim.read(copied[index],bytes.length)),bytes);
  assert.deepEqual([sim.u32(storage[5].address),sim.u32(storage[5].address+8)],[primary,sensor]);

  // Run the device request's profile lookup with the three pointers from
  // the posted INFN copy. Zero additional arguments select the base table.
  const driverRequest=allocations+1200;
  const driver=Buffer.alloc(40);
  driver.writeUInt32LE(sim.u32(posts[0].record+4),12);
  sim.write(driverRequest,driver);
  const selected=call(0x601ba26e,{a0:driverRequest},[0xf0,20]);
  assert.equal(selected.pc,CALLER+7);
  assert.equal(sim.u32(sensor+60),profile);
  assert.equal(sim.u32(copied[2]+60),0);
  let rejected=false;
  lab.hook_rt(0x6017c6ce,(hle,regs)=>{
    assert.deepEqual([regs.mdr,regs.d0,regs.d1],[0x601adb92,0x0a1b3001,866]);
    rejected=true;
    hle.finish(regs);
  },'observe unsupported sensor profile lookup');
  const index=call(0x601ad917,{d0:profile},[0x80,16]);
  assert.equal(index.pc,CALLER+7);
  assert.equal(index.d0,tableRow);
  assert.equal(rejected,tableRow===0);
  const row=call(0x601addbb,{d0:profile},[0,4]);
  lab.hooks.delete(0x6017c6ce);
  assert.equal(row.pc,CALLER+7);
  assert.equal(row.a0,sim.u32(0x602c3228+4*tableRow));
  // This term feeds a timing calculation. It does not establish active height.
  assert.equal(sim.u32(row.a0+32)>>>16,timing);
  return {mode,rate,primaryFlag,rateOverride,profile,tableRow,rejected,timing};
}

try {
  const cases=[
    {mode:15,rate:15,profile:99,tableRow:0,timing:4821},
    {mode:17,rate:60,profile:103,tableRow:96,timing:3715},
    {mode:17,rate:60,rateOverride:true,profile:104,tableRow:97,timing:3715},
    {mode:17,rate:30,profile:104,tableRow:97,timing:3715},
    {mode:17,rate:30,primaryFlag:1,profile:106,tableRow:99,timing:3912},
    {mode:18,rate:60,profile:108,tableRow:101,timing:7771},
    {mode:18,rate:30,primaryFlag:1,profile:111,tableRow:104,timing:7996},
  ];
  console.log(JSON.stringify(cases.map(checkMode),null,2));
} finally {
  lab.close();
}
