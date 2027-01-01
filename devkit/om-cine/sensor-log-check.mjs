// Compare the probe with the pinned baseline and exercise the real CADLOG task.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const [emu,baselinePath,probePath,cardPath]=process.argv.slice(2);
if (!cardPath) throw Error('Usage: node sensor-log-check.mjs EMU BASELINE_MAIN PROBE_MAIN TEST_CARD');
process.env.OM_EMU_MODEL='E147';
const root=pathToFileURL(resolve(emu)+'/');
const load=name=>import(new URL(name,root));
const {expandImage}=await load('src/fw/expand.mjs');
const {HLE,CALLER,DATA}=await load('src/lab/hle.mjs');
const {loadBlock,loadNand}=await load('checks/lib/env.mjs');
const image=path=>expandImage(new Uint8Array(readFileSync(path)));
const runtime=address=>address-0x10021020;
const ring=0xa0f59580, sectionReady=0xa32de58c, writerSite=0x60f891b9;
const cases=[
  [15,15,0,0,99], [17,60,0,0,103], [17,60,0,1,104], [17,30,0,0,104],
  [17,30,1,0,106], [18,60,0,0,108], [18,30,1,0,111],
];

function request(lab,address,sample,primaryPresent=true) {
  const [mode,rate,flag,alternate,profile]=sample;
  const data=Buffer.alloc(256,0x5a);
  data.fill(0,0,40);
  data.writeUInt32LE(address+40,12);
  data.writeUInt32LE(primaryPresent ? address+56 : 0,40);
  data.writeUInt32LE(address+160,48);
  data.writeUInt32LE(alternate ? address+52 : 0,56+32);
  data.writeUInt16LE(flag,56+44);
  data.writeUInt32LE(mode,160);
  data.writeUInt16LE(rate,160+20);
  lab.sim.write(address,data);
  const result=lab.call(runtime(0x601ba26e),{a0:address},null,[0xf0,20],20000);
  assert.equal(result.pc,CALLER+7);
  data.writeUInt32LE(profile,160+60);
  assert.deepEqual(Buffer.from(lab.sim.read(address,data.length)),data);
  return [result.d0,result.d1,result.a0,result.a1,result.psw,result.mdr,result.sp];
}

function checkRing(lab,seq,sample) {
  const [mode,rate,flag,,profile]=sample;
  const slot=ring+64+16*(seq&15);
  const row=Buffer.from(lab.sim.read(slot,16));
  assert.deepEqual([row.readUInt32LE(),row.readUInt32LE(4),row.readUInt16LE(8),
    row.readUInt16LE(10),row.readUInt32LE(12)],[(seq*2+1)>>>0,mode,rate,flag,profile]);
}

const stock=new HLE({rom:image(baselinePath),createHash});
let expected, expectedWithoutPrimary;
try {
  stock.install_base_stubs();
  expected=cases.map(sample=>request(stock,DATA,sample));
  expectedWithoutPrimary=request(stock,DATA,cases[0],false);
} finally {
  stock.close();
}
const probe=new HLE({rom:image(probePath),createHash});
try {
  probe.install_base_stubs();
  const {sim}=probe;
  assert.deepEqual(Buffer.from(sim.read(ring,320)),Buffer.alloc(320));
  sim.write(ring-4,Buffer.alloc(4,0xc5));
  sim.write(ring+320,Buffer.alloc(4,0xc5));
  const ready=Buffer.alloc(4);
  sim.write(sectionReady,ready);
  assert.deepEqual(request(probe,DATA,cases[0]),expected[0]);
  assert.equal(sim.u32(ring),0);
  ready.writeUInt32LE(32);
  sim.write(sectionReady,ready);
  for (let i=0;i<38;i++) {
    const sample=cases[i%cases.length];
    assert.deepEqual(request(probe,DATA,sample),expected[i%cases.length]);
    assert.equal(sim.u32(ring),i+1);
    checkRing(probe,i+1,sample);
  }
  for (let seq=23;seq<=38;seq++) checkRing(probe,seq,cases[(seq-1)%cases.length]);
  assert.equal(sim.u32(ring-4),0xc5c5c5c5);
  assert.equal(sim.u32(ring+320),0xc5c5c5c5);
  const noPrimary=cases[0];
  assert.deepEqual(request(probe,DATA,noPrimary,false),expectedWithoutPrimary);
  checkRing(probe,39,[noPrimary[0],noPrimary[1],65535,0,noPrimary[4]]);
  ready.writeUInt32LE(0xffffffff);
  sim.write(ring,ready);
  request(probe,DATA,cases[1]);
  assert.equal(sim.u32(ring),0);
  checkRing(probe,0,cases[1]);
  sim.write(ring,Buffer.alloc(320));
  const report=DATA+512;
  sim.write(report-4,Buffer.alloc(9864,0xc5));
  let written;
  probe.hook_rt(0x608d4da9,(lab,regs)=>{
    assert.deepEqual([regs.a0,regs.a1,regs.d0,regs.d1],[report,42,1,9856]);
    written=Buffer.from(sim.read(regs.a0,regs.d1));
    lab.finish(regs,{d0:regs.d1});
  },'observe isolated CADLOG fwrite');
  const writer=()=>{
    const result=probe.call(runtime(0x60f78d40),{a0:report,a1:42},null,[0xf0,40],20000);
    assert.equal(result.d0,9856);
    assert.deepEqual(written.subarray(0,9216),Buffer.alloc(9216,0xc5));
    assert.equal(sim.u32(report-4),0xc5c5c5c5);
    assert.equal(sim.u32(report+9856),0xc5c5c5c5);
    return written.subarray(9216).toString('ascii');
  };
  assert.equal(writer(),' '.repeat(640));
  request(probe,DATA,cases[4]);
  assert.equal(writer(),'S 00000001 00000011 001E 0001 0000006A\r\n'+' '.repeat(600));
  console.log('Seven profiles match, requests and return registers match, both ring wraps pass');
} finally {
  probe.close();
}

const {cardFromImage}=await load('src/lab/sdcard.mjs');
const {cardPut}=await load('src/lab/cardfs.mjs');
const {openVolume}=await load('refs/volume.mjs');
const {Player}=await load('src/lab/player.mjs');
const {PLAYER_PARSER}=await load('scenarios/session_replay.mjs');
const {CA_TASK_ENTRIES}=await load('src/lab/camapp.mjs');
CA_TASK_ENTRIES.push(runtime(0x60f890d0));
const card=cardFromImage(new Uint8Array(readFileSync(cardPath)));
const debugPath='OM3MOD/DEBUG.TXT', logPath='OM3MOD/CADLOG.TXT';
const volume=()=>openVolume((lba,n)=>card.read(lba,n));
assert.equal(volume().find(logPath),null,'Use a detached test card without an existing CADLOG');
if (!volume().find(debugPath)) cardPut(card,[{path:debugPath,bytes:Buffer.from('DEBUG\n')}]);
const player=new Player({...PLAYER_PARSER,no_browser:true,idle:'off',a15:'on',out:'<out>',no_wait_on_error:true},
  {rom:image(probePath),resBlock:loadBlock(),nand:loadNand(),createHash,card:{open:()=>card,save:()=>{}},
    wallClock:()=>performance.now()/1000});
try {
  player.open_session();
  const s=player.session, lab=s.lab;
  const idle=ms=>{
    const end=lab.lab_time()+ms*1e6;
    while (lab.lab_time()<end) s.idle_slice(Math.min(end,lab.lab_time()+50e6));
  };
  const key=(id,action)=>{s.key(id,action); s.camapp.pump();};
  const mode=value=>{player.run_input({type:'switch',id:'still_movie',value}); s.camapp.pump(); idle(1400);};
  let writes=0;
  lab.observe(runtime(writerSite),()=>{writes++;},'obs-sensor-cadlog-write');
  idle(1200);
  mode(1);
  key('rec','down'); idle(120); key('rec','up'); idle(400);
  assert(s.camapp.movframes && s.camapp.movframes.stopped===null);
  const address=lab.alloc(new Uint8Array(256),4);
  const first=lab.sim.u32(ring);
  // The pinned lab models capture. Inject lookups during the observed REC
  // interval and let CADLOG export the wrapped ring itself.
  const videoCases=[...cases,...cases,...cases,cases[4]];
  for (const sample of videoCases) request(lab,address,sample);
  const marker=(first+videoCases.length)>>>0;
  checkRing(lab,marker,cases[4]);
  assert.equal(writes,0);
  const take=s.camapp.movframes;
  // The firmware can ignore REC while the movie screen is still starting.
  idle(Math.max(0,(take.t0+3500e6-lab.lab_time())/1e6));
  key('rec','down'); idle(120); key('rec','up');
  for (let i=0;take.stopped===null && i<20;i++) idle(100);
  assert.notEqual(take.stopped,null);
  mode(0);
  key('s1','down'); idle(150);
  assert.equal(writes,0);
  key('s1','up'); idle(1200);
  assert.equal(writes,1);
  const fs=volume(), entry=fs.find(logPath);
  assert(entry,'CADLOG was not written');
  const report=Buffer.from(fs.data(entry));
  assert.equal(report.length,9856);
  const lines=report.subarray(9216).toString('ascii').split('\r\n');
  const hex=(n,width=8)=>n.toString(16).padStart(width,'0').toUpperCase();
  const samples=videoCases.slice(-16);
  assert.deepEqual(lines,[...samples.map(([mode,rate,flag,,profile],i)=>
    `S ${hex((marker-15+i)>>>0)} ${hex(mode)} ${hex(rate,4)} ${hex(flag,4)} ${hex(profile)}`),'']);
  console.log('CADLOG kept the lookup recorded in Movie REC and wrote it on photo half-press release');
} finally {
  if (player.session) player.close_session();
}
