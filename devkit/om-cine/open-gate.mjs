// E147: exercise 4:3 movie sizing in a private emulator image.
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
const {HLE,DATA,CALLER,ISR_CALLER,ISR_SP,malloc}=await import(new URL('src/lab/hle.mjs',root));
const lock=JSON.parse(readFileSync(new URL('UPSTREAM.lock.json',import.meta.url)));
assert.equal(createHash('sha256').update(readFileSync(ORIGINAL)).digest('hex'),lock.firmware.MAIN_SHA);

const base=0x60021020, ringStart=0xd6c17800, ringEnd=0xe0527400;
const flags=0x62f579b8, ringSize=0x62f579dc, ringAddresses=0x62f57928;
const poolRoot=0x606e21a4;
const processingStart=0xafd58180, smallPoolStart=0xb3717580;
const stockProcessingBytes=17971200, stockProcessingCount=4;
const allocationFailure=40199;
const workspacePool=0xa31f95e8, workspaceStart=0xbfb00000;
const stockWorkspaceBytes=177152, trialWorkspaceBytes=191360;
const processorBase=0x9c500000, labStub=0x89900000;
const clockWrite=0x604a1ab6;

function replaceOperand(rom,address,opcode,oldValue,newValue,bytes) {
  const offset=address-base;
  assert.deepEqual(rom.subarray(offset,offset+opcode.length),Buffer.from(opcode));
  const operand=offset+opcode.length;
  assert.equal(rom.readUIntLE(operand,bytes),oldValue);
  rom.writeUIntLE(newValue,operand,bytes);
}

function initializePools(sim,call) {
  for (let i=0;i<8;i++) call(sim.u32(0x60718770+4*i),{},[0,0]);
}

function initializeWorkspacePool(lab,call) {
  const {sim}=lab;
  const initialized=call(0x60543162,{},[0,0],0x60543181);
  assert.equal(initialized.pc,0x60543181);
  assert.equal(sim.u32(workspacePool),workspaceStart);
  const pageBytes=sim.u32(workspacePool+8);
  const pages=sim.u32(workspacePool+16)&65535;
  const end=sim.u32(workspacePool+4)+pageBytes;
  assert.equal(pageBytes,94464);
  assert.equal(pages,4096);
  assert.equal(end,workspaceStart+pages*pageBytes);
  assert.ok(end<=ringStart);
  assert.ok(processingStart+stockProcessingBytes*stockProcessingCount<=workspaceStart);

  // Run native pool bookkeeping with isolated heap and synchronization.
  for (const address of [0x6047373e,0x60473754,0x605438a5,0x605438c6,0x6004d705])
    lab.hook_rt(address,(hle,regs)=>hle.finish(regs,{d0:0}),'model isolated pool synchronization');
  lab.hook_rt(0x60024068,malloc,'allocate isolated pool bookkeeping');
  lab.hook_rt(0x6002409a,(hle,regs)=>hle.finish(regs),'release isolated pool bookkeeping');
  return {pageBytes,end};
}

function checkWorkspaceReuse(call,sim,first,count,bytes,poolEnd,firstReleased) {
  const pointer=DATA+270000;
  const allocate=()=>{
    const result=call(0x60465a73,{a0:pointer,d0:1},[0xe0,56]);
    assert.equal(result.pc,CALLER+7);
    assert.equal(result.d0&65535,0);
    return sim.u32(pointer);
  };
  const release=address=>{
    const result=call(0x60465ad2,{d0:1,d1:address},[0xc0,52]);
    assert.equal(result.pc,CALLER+7);
    assert.equal(result.d0&65535,0);
  };
  if (firstReleased) assert.equal(allocate(),first);
  const held=[first,...Array.from({length:count-1},allocate)];
  const reservedBytes=held[1]-first;
  assert.ok(reservedBytes>=bytes);
  assert.deepEqual(held,Array.from({length:count},(_,i)=>first+i*reservedBytes));
  assert.ok(held.at(-1)+reservedBytes<=poolEnd);
  release(held[1]);
  assert.equal(allocate(),held[1]);
  for (const address of held.reverse()) release(address);
  return reservedBytes;
}

function observeMoviePipeline(lab,frame,onStart) {
  const {sim}=lab;
  const pipeline=sim.m.devices.imgpipe;
  const {read,write}=pipeline;
  const words=new Map();
  const status=0x128, enable=0x1b4, done=0x800000;
  let launch;
  lab.hook_rt(0x604a2b97,({sim})=>{
    assert.equal(words.size,0);
    // Use a passive register file for the movie program. The emulator's
    // image device can execute particular still-image programs only.
    pipeline.read=(offset,size,debug)=>{
      assert.ok(!debug && size===4 && [0x118,0x1ac,status,enable,0xc078,0xc07c].includes(offset));
      return words.get(offset)??0;
    };
    pipeline.write=(offset,value,size,debug)=>{
      assert.ok(!debug && size===4 && offset%4===0 && offset>=0 && offset<0x70000);
      if (offset===0x118 || offset===status)
        words.set(offset,((words.get(offset)??0)&~value)>>>0);
      else words.set(offset,value>>>0);
      if (offset===0xe8 && value===done) {
        assert.equal(launch,undefined);
        assert.equal(words.get(enable),done);
        const sizeWord=words.get(0xc1a0);
        assert.equal(sizeWord,frame.height*65536+frame.width);
        const source=words.get(0xc150)*16;
        const destinations=[0xc160,0xc174].map(register=>words.get(register)*16);
        const pitchBytes=words.get(0x90ac)*16;
        assert.equal(source,frame.source);
        assert.deepEqual(destinations,[frame.destination,frame.destination+frame.planeOffset]);
        assert.equal(pitchBytes*frame.height,frame.planeOffset);
        launch={command:23,register:0x9c20000c,value:words.get(0xc),
          startRegister:0x9c2000e8,startMask:value,dimensions:[sizeWord&65535,sizeWord>>>16],
          source,destinations,pitchBytes,programmedWords:words.size};
        onStart();
      }
    };
    sim.run([],true);
  },'observe the movie imaging program and start');
  return {
    signal(hle) {
      assert.ok(launch);
      assert.equal(words.get(enable),done);
      assert.equal(words.get(status)??0,0);
      assert.equal(words.get(0xc078)&3,3);
      words.set(status,done);
      words.set(0xc07c,1);
      const result=hle.call(0x604ad7ca-base+0x50000000,{},null,[0xf0,24],50000,null,[ISR_CALLER,ISR_SP]);
      assert.equal(result.pc,ISR_CALLER+7);
      assert.deepEqual([words.get(status),words.get(enable)],[0,0]);
      words.set(0xc07c,0);
    },
    finish() {
      pipeline.read=read;
      pipeline.write=write;
      lab.hooks.delete(0x604a2b97);
      assert.ok(launch);
      return launch;
    },
  };
}

function observeProcessor(lab, completeAuxiliary, development, frame, completeMovie) {
  const {sim}=lab;
  const nextStages=[];
  const moviePipeline=completeAuxiliary ? observeMoviePipeline(lab,frame,()=>nextStages.push('start')) : null;
  assert.equal(sim.u32(labStub),0x42555453);
  const registers=[0x98800344,0x98800364,0x98800394,0x988003b4,0x9c500004,0x9c500008,0x9c50000c,
    0x9c500018,0x9c500020,0x9c50002c,0x9c500040,0x9c500044,0x9c500048,0x9c50004c,
    0x9c500060,0x9c500070,0x9c500074].map(address=>[address,4]);
  registers.push([processorBase+0x400,4],[processorBase+0x418,852],[processorBase+0x770,4],[processorBase+0x3000,4096]);
  const entries=Buffer.alloc(registers.length*12);
  for (const [i,[address,size]] of registers.entries()) {
    entries.writeUInt32LE(address,i*12);
    entries.writeUInt32LE(size,i*12+4);
    entries.writeUInt32LE(1,i*12+8);
  }
  const allowTable=labStub+0x100;
  assert.ok(sim.read(allowTable,entries.length).every(byte=>byte===0));
  sim.write(allowTable,entries);

  const writes=new Set();
  sim.m.setMmioTrace((write,address,_value,size,_device,cpu,error)=>{
    if (write && size===4 && cpu===0 && !error) writes.add(address>>>0);
  });
  const transfers=[];
  lab.hook_rt(0x605302d5,({sim},regs)=>{
    assert.equal(regs.a0>>>0,processorBase);
    transfers.push([
      Buffer.from(sim.read(regs.a1,4)),
      Buffer.from(sim.read(regs.a1+4,852)),
      Buffer.from(sim.read(sim.u32(regs.a1+2788),4096)),
    ]);
    sim.run([],true);
  },'observe native processor register transfer');

  const event=290, mask=0x80000000, timeout=1000;
  const posts=[], waitResults=[], auxiliaryResults=[];
  const movieWaitResults=[], movieResults=[], movieRequestResults=[];
  const presetTable=labStub+0x400;
  if (completeAuxiliary) lab.hook_rt(0x6004cd97,(hle,regs)=>{
    posts.push([regs.d0,regs.d1>>>0]);
    hle.finish(regs,{d0:0});
  },'model native completion event post');
  lab.hook_rt(0x60038ea5,(hle,regs)=>{
    assert.equal(regs.mdr,0x604b0192);
    assert.deepEqual([regs.d0,regs.d1>>>0,regs.a1,sim.u32(regs.sp+44)],[event,mask,1,timeout]);
    if (nextStages.length) {
      assert.deepEqual(nextStages,['callback','request','dispatch','start']);
      if (!completeMovie) {
        sim.run([],true);
        return;
      }
      moviePipeline.signal(hle);
      assert.deepEqual(posts,[[event,mask],[event,mask]]);
      const signaled=Buffer.alloc(4);
      signaled.writeUInt32LE(mask);
      sim.write(regs.a0,signaled);
      hle.finish(regs,{d0:0});
      return;
    }
    assert.equal(sim.u32(0x98800344),0x20000);
    assert.equal(sim.u32(0x98800364),8);
    assert.deepEqual([0x18,0x20,0x2c].map(offset=>sim.u32(processorBase+offset)),[1,0,1]);
    if (!completeAuxiliary) {
      sim.run([],true);
      return;
    }

    // Give the stock interrupt handler a device done bit with write-one-to-clear
    // semantics. Run its body on the separate emulator interrupt stack.
    const preset=Buffer.alloc(16);
    preset.writeUInt32LE(processorBase+0x20);
    preset.writeUInt32LE(1,4);
    preset.writeUInt32LE(3,12);
    assert.ok(sim.read(presetTable,preset.length).every(byte=>byte===0));
    sim.write(presetTable,preset);
    const result=hle.call(0x604ada06-base+0x50000000,{},null,[0xf0,24],50000,null,[ISR_CALLER,ISR_SP]);
    assert.equal(result.pc,ISR_CALLER+7);
    assert.deepEqual(posts,[[event,mask]]);
    assert.deepEqual([0x20,0x2c].map(offset=>sim.u32(processorBase+offset)),[0,0]);
    sim.write(presetTable,Buffer.alloc(preset.length));
    const signaled=Buffer.alloc(4);
    signaled.writeUInt32LE(mask);
    sim.write(regs.a0,signaled);
    hle.finish(regs,{d0:0});
  },'dispatch modeled completion through the native interrupt handler');
  lab.hook_rt(0x604b0192,({sim},regs)=>{
    const results=nextStages.length ? movieWaitResults : waitResults;
    results.push(regs.d0|0);
    sim.run([],true);
  },'observe auxiliary wait return');
  lab.hook_rt(0x604ca1ed,({sim},regs)=>{
    auxiliaryResults.push(regs.d2&65535);
    assert.deepEqual([0x98800394,0x988003b4,processorBase+8].map(address=>sim.u32(address)),[0x20000,8,1]);
    sim.run([],true);
  },'observe auxiliary callback status');
  lab.hook_rt(0x604cb3b4,({sim},regs)=>{
    assert.equal(regs.a0>>>0,development);
    nextStages.push('callback');
    sim.run([],true);
  },'observe third development callback');
  lab.hook_rt(0x604b5d3e,({sim},regs)=>{
    assert.equal(regs.mdr,0x604cac36);
    assert.equal(regs.a0>>>0,development);
    assert.deepEqual([regs.d0,regs.a1],[1,0]);
    nextStages.push('request');
    sim.run([],true);
  },'observe subsequent imaging request');
  lab.hook_rt(0x604b5e26,({sim},regs)=>{
    assert.equal(regs.d0,23);
    nextStages.push('dispatch');
    sim.run([],true);
  },'observe subsequent imaging command');
  lab.hook_rt(0x604b01e8,({sim},regs)=>{
    if (nextStages.length) movieResults.push(regs.d0&65535);
    sim.run([],true);
  },'observe movie image pipeline wait status');
  lab.hook_rt(0x604cac36,({sim},regs)=>{
    movieRequestResults.push(regs.d0&65535);
    sim.run([],true);
  },'observe movie image request return');
  return (regions,developed)=>{
    assert.equal(transfers.length,1);
    const [mode,parameters,table]=transfers[0];
    assert.equal(mode.readUInt32LE(0),1);
    assert.ok(parameters.readUInt32LE(24)&0x1000);
    const firstRegion=[parameters.readUInt16LE(0),parameters.readUInt16LE(2)];
    assert.deepEqual(firstRegion,regions[0]);
    for (const [offset,expected] of [[0x400,mode],[0x418,parameters],[0x3000,table]]) {
      const address=processorBase+offset;
      assert.deepEqual(sim.read(address,expected.length),new Uint8Array(expected));
      for (let i=0;i<expected.length;i+=4) assert.ok(writes.has(address+i));
    }
    assert.equal(sim.u32(processorBase+0x18),1);
    assert.ok(writes.has(processorBase+0x18));
    assert.ok(writes.has(processorBase+0x20));
    assert.deepEqual(waitResults,completeAuxiliary ? [0] : [-25]);
    assert.deepEqual(auxiliaryResults,completeAuxiliary ? [0] : [40648]);
    assert.deepEqual(nextStages,completeAuxiliary ? ['callback','request','dispatch','start'] : []);
    assert.deepEqual(movieWaitResults,completeAuxiliary ? [completeMovie ? 0 : -25] : []);
    assert.deepEqual(movieResults,completeAuxiliary ? [completeMovie ? 0 : 40648] : []);
    assert.deepEqual(movieRequestResults,completeAuxiliary ? [0] : []);
    assert.equal(developed.d0&65535,0);
    for (const address of [0x605302d5,0x6004cd97,0x60038ea5,0x604b0192,0x604ca1ed,0x604cb3b4,
      0x604b5d3e,0x604b5e26,0x604b01e8,0x604cac36]) lab.hooks.delete(address);
    sim.m.setMmioTrace(null);
    sim.write(allowTable,Buffer.alloc(entries.length));
    const registerHash=createHash('sha256').update(mode).update(parameters).update(table).digest('hex');
    const completion={modeled:completeAuxiliary,waitStatus:waitResults[0],auxiliaryStatus:auxiliaryResults[0]};
    const nextImaging=moviePipeline ? {...moviePipeline.finish(),completionModeled:completeMovie,
      waitStatus:movieWaitResults[0],imagingStatus:movieResults[0],requestStatus:movieRequestResults[0]} : null;
    return {configurationWords:(mode.length+parameters.length)/4,tableWords:table.length/4,firstRegion,
      startRegister:processorBase+0x18,registerHash,completion,nextImaging};
  };
}

function initializeRecorderOutputPool(sim,call) {
  const control=sim.u32(0x606e26e4);
  assert.equal(sim.u32(0x606e26e0)&65535,41);
  assert.equal(control,0xa31f9d74);
  assert.equal(sim.u32(control+8),0);
  const initialized=call(0x60543427,{},[0,8],0x60543446);
  assert.equal(initialized.pc,0x60543446);
  const start=sim.u32(control);
  const pageBytes=sim.u32(control+8);
  const pages=sim.u32(control+16)&65535;
  assert.deepEqual([start,pageBytes,pages],[0x7f912a00,44800,4096]);
  const end=start+pageBytes*pages;
  assert.equal(sim.u32(control+4)+pageBytes,end);
  return {start,end,pageBytes,pages};
}

function checkRecorderPost(lab,call,messages,addresses) {
  const {sim}=lab;
  assert.equal(sim.u32(0x6065a784+5*4),0x6048b2f7);
  const post=DATA+320000, payload=post+32, receive=post+48;
  const state=Buffer.alloc(20);
  state.writeUInt16LE(0x200f);
  state.writeUInt32LE(payload,8);
  state.writeUInt32LE(receive,12);
  state.writeUInt32LE(0xa32e9220,16);
  const queueItem=Buffer.alloc(8);
  queueItem.writeUInt32LE(payload,4);
  sim.write(receive,queueItem);

  const freed=[], releases=[], missingBuffer=[];
  lab.hook_rt(0x60024018,(hle,regs)=>{
    assert.equal(regs.mdr,0x6048b534);
    freed.push(regs.a0>>>0);
    hle.finish(regs);
  },'release the isolated image-post messages');
  lab.hook_rt(0x60474622,({sim},regs)=>{
    assert.deepEqual([regs.a0,regs.a1],[1,3]);
    releases.push(regs.d1>>>0);
    sim.run([],true);
  },'observe native image-post buffer release');
  lab.hook_rt(0x6047469c,({sim},regs)=>{
    missingBuffer.push(regs.d2>>>0);
    sim.run([],true);
  },'observe the missing image-post buffer');
  assert.equal(call(0x6048b578,{},[0,4]).pc,CALLER+7);
  const statuses=messages.map(message=>{
    state.writeUInt32LE(message.readUInt32LE(8),4);
    sim.write(post,state);
    sim.write(payload,message);
    const result=call(0x6048b2fc,{a0:post},[0xb0,40]);
    assert.equal(result.pc,CALLER+7);
    return result.d0&65535;
  });
  assert.deepEqual(statuses,[allocationFailure,0]);
  assert.deepEqual(missingBuffer,[0]);
  assert.deepEqual(freed,messages.map(message=>message.readUInt32LE(12)));
  assert.deepEqual(releases,[addresses[1],addresses[0]]);
  for (const address of [0x60024018,0x60474622,0x6047469c]) lab.hooks.delete(address);

  // Confirm the stock allocator can reclaim both regions after the post worker's release.
  const resultPtr=post+96;
  for (const [index,address] of addresses.entries()) {
    const allocate=call(0x60474579,{a0:resultPtr,a1:3,d0:index,d1:1},[0xf0,60]);
    assert.equal(allocate.d0&65535,0);
    assert.equal(sim.u32(resultPtr),address);
  }
  for (const [index,address] of addresses.entries()) {
    const release=call(0x60474622,{a0:1,a1:3,d0:index,d1:address},[0xf0,60]);
    assert.equal(release.d0&65535,0);
  }
  return {queue:0x200f,commands:[1,2],statuses,bufferAddresses:addresses,releasedAndReused:true};
}

function checkMovieCompletion(lab,call,envelope,completedCopy,plan,output,workspace,enableRecorder,initializeOutputPool) {
  const {sim}=lab;
  if (enableRecorder) {
    assert.equal(sim.read(completedCopy+370,1)[0],0);
    sim.write(completedCopy+370,Uint8Array.of(2));
  }
  const pool=initializeOutputPool ? initializeRecorderOutputPool(sim,call) : null;
  const decoder=0x604816b9;
  assert.equal(sim.u32(0x6065a784+9*4),0x604810a3);
  assert.equal(sim.u32(0x6065a948),decoder);
  let received=0, freed=0;
  const readiness=[], outputBufferRequests=[], outputBufferStatus=[], replies=[];
  const posts=[], allocations=[];
  const firstPost=DATA+300000, cleanupPost=DATA+317000;
  if (pool) lab.hook_rt(0x60023fe6,(hle,regs)=>{
    allocations.push([regs.mdr,regs.d0]);
    hle.finish(regs,{a0:regs.mdr===0x604814fb ? firstPost : cleanupPost});
  },'supply distinct image-post allocations');
  lab.hook_rt(decoder,({sim},regs)=>{
    assert.equal(sim.u32(sim.u32(regs.a0+4)+12),completedCopy);
    const record=completedCopy+800;
    assert.equal(sim.u32(record+160),output);
    assert.deepEqual([1832,1836].map(offset=>sim.u32(record+offset)),[output,output+plan.planeOffset]);
    const geometry=Buffer.from(sim.read(record+1842,6));
    assert.deepEqual([0,2,4].map(offset=>geometry.readUInt16LE(offset)),[plan.pitch,plan.width,plan.height]);
    received++;
    sim.run([],true);
  },'verify the completed frame at the recorder consumer');
  lab.hook_rt(0x604817d5,({sim},regs)=>{
    readiness.push(regs.d0&255);
    sim.run([],true);
  },'observe the frame recording eligibility result');
  lab.hook_rt(0x604814d3,({sim},regs)=>{
    outputBufferStatus.push(regs.d0&65535);
    sim.run([],true);
  },'observe the recorder output buffer result');
  lab.hook_rt(0x6045d2ec,({sim},regs)=>{
    const bytes=sim.u32(regs.a0);
    const pool=sim.u32(regs.a0+24)&65535;
    outputBufferRequests.push({bytes,pool});
    sim.run([],true);
  },'observe the recorder output buffer request');
  lab.hook_rt(0x6004d171,(hle,regs)=>{
    const payload=sim.u32(regs.a0);
    if (regs.d0===0x200f) {
      assert.ok(pool);
      assert.deepEqual([regs.d1>>>0,regs.mdr,sim.u32(regs.a0+4)],[0xffffffff,0x6047367c,16]);
      posts.push(Buffer.from(sim.read(payload,16)));
    } else {
      assert.deepEqual([regs.d0,regs.d1,regs.mdr,sim.u32(regs.a0+4)],[0x2002,0,0x6047367c,12]);
      replies.push([0,4,8].map(offset=>sim.u32(payload+offset)));
    }
    hle.finish(regs,{d0:0});
  },'receive the recorder completion reply');
  lab.hook_rt(0x60024018,(hle,regs)=>{
    assert.equal(regs.mdr,0x60481871);
    assert.equal(regs.a0>>>0,completedCopy);
    freed++;
    hle.finish(regs);
  },'release the isolated completion copy');
  const receiver=call(0x604810a8,{a0:envelope},[0x20,12]);
  assert.equal(receiver.pc,CALLER+7);
  assert.equal(receiver.d0&65535,0);
  assert.deepEqual([received,freed],[1,1]);
  assert.deepEqual(readiness,enableRecorder ? [0] : [44]);
  const expectedRequests=enableRecorder ? [{bytes:739264,pool:41}] : [];
  if (pool) expectedRequests.push({bytes:2580480,pool:41});
  assert.deepEqual(outputBufferRequests,expectedRequests);
  assert.deepEqual(outputBufferStatus,enableRecorder ? [pool ? 0 : allocationFailure] : []);
  assert.deepEqual(replies,[[workspace,49,0]]);
  assert.equal(sim.read(flags,1)[0],0);
  for (const address of [decoder,0x604817d5,0x604814d3,0x6045d2ec,0x6004d171,0x60024018,0x60023fe6]) lab.hooks.delete(address);
  let imagePost;
  if (pool) {
    assert.deepEqual(allocations,[[0x604814fb,16448],[0x60481573,28]]);
    assert.deepEqual(posts.map(message=>[0,4,8,12].map(offset=>message.readUInt32LE(offset))),
      [[0x2002,0,1,firstPost],[0x2017,0,2,cleanupPost]]);
    const addresses=[sim.u32(firstPost+12),sim.u32(firstPost+16)];
    assert.deepEqual([sim.u32(cleanupPost+8),sim.u32(cleanupPost+4)],addresses);
    const reserved=expectedRequests.map(request=>Math.ceil(request.bytes/pool.pageBytes)*pool.pageBytes);
    assert.ok(addresses[1]>=pool.start && addresses[1]+reserved[1]<=addresses[0]);
    assert.ok(addresses[0]+reserved[0]<=pool.end);
    imagePost=checkRecorderPost(lab,call,posts,addresses);
  }
  return {queue:0x2018,decoder,dimensions:[plan.width,plan.height],eligibilityResult:readiness[0],
    outputBufferRequest:outputBufferRequests[0]??null,outputBufferStatus:outputBufferStatus[0]??null,
    replyQueue:0x2002,replyCommand:49,outputPool:pool,imagePost};
}

function framePlan(width,height,codec) {
  // Preserve stock UHD padding and match the development converter's
  // row alignment, so it won't increase the pitch after allocation.
  const alignment=[128,96][codec];
  const pitch=Math.ceil((width+alignment)/alignment)*alignment;
  const planeOffset=pitch*height*(codec ? 4/3 : 1);
  const candidate=height!==2160;
  const stride=candidate ? planeOffset*1.5 : 17003520;
  const count=candidate ? Math.floor((ringEnd-ringStart)/stride) : 9;
  return {width,height,codec,pitch,planeOffset,stride,count,candidate};
}

function checkEncoderReceiver(lab,call,mailbox,signalId,planes,codec,encoderHeight) {
  const {sim}=lab;
  const setup=DATA+276000, settings=setup+48, track=settings+160, config=track+32;
  const handle=config+304, pending=handle+96;
  const input=pending+512, command=input+32;
  sim.write(setup,Buffer.alloc(command+48-setup));
  const setupRequest=Buffer.alloc(36);
  setupRequest[1]=1;
  setupRequest[2]=8;
  setupRequest.writeUInt32LE(24,4);
  setupRequest.writeUInt16LE(23,8);
  setupRequest.writeUInt16LE(24,10);
  setupRequest[21]=4;
  setupRequest[22]=6;
  setupRequest[30]=codec;
  sim.write(setup,setupRequest);
  lab.hook_rt(0x600240ea,(hle,regs)=>{
    assert.deepEqual([regs.mdr,regs.d0],[0x6053a08e,148]);
    hle.finish(regs,{a0:settings});
  },'supply isolated encoder settings allocation');
  const initialized=call(0x6053a083,{a0:setup},[0xf0,20]);
  lab.hooks.delete(0x600240ea);
  assert.equal(initialized.pc,CALLER+7);
  assert.equal(sim.u32(0xa32ee780),settings);
  assert.equal(call(0x6053ea69,{a0:settings,a1:track,d0:config},[0xf0,28]).pc,CALLER+7);
  const dimensions=[sim.u32(config+120),sim.u32(config+124)];
  const memoryBytes=sim.u32(track+12), streamBufferBytes=sim.u32(config+32);
  assert.deepEqual(dimensions,[3840,encoderHeight]);
  assert.deepEqual([memoryBytes,streamBufferBytes],[127926272,67108864]);
  assert.equal(sim.u32(config+112),2397);

  // Replay the receiver with an isolated, already opened driver handle.
  const handleState=Buffer.alloc(64);
  handleState.writeUInt32LE(config,12);
  handleState.writeUInt32LE(1<<12,44);
  handleState.writeUInt32LE(pending,52);
  sim.write(handle,handleState);
  const pointer=Buffer.alloc(4);
  pointer.writeUInt32LE(handle);
  sim.write(0xa32ee6b4,pointer);

  const {id,bytes}=mailbox;
  lab.hook_rt(0x6053fe29,(hle,regs)=>{
    assert.deepEqual([regs.d0&65535,regs.d1,regs.a1],[signalId,0,3]);
    sim.write(regs.a0,Uint8Array.of(1,0,0,0));
    hle.finish(regs,{d0:0});
  },'deliver modeled video mailbox signal');
  let received;
  lab.hook_rt(0x6053fdf5,(hle,regs)=>{
    assert.equal(received,undefined);
    assert.deepEqual([regs.d0&65535,regs.d1,regs.a1],[id,bytes.length,0]);
    received=regs.a0;
    sim.write(received,bytes);
    hle.finish(regs,{d0:0});
  },'deliver captured video envelope');
  const locks=[];
  for (const address of [0x6053fe5a,0x6053fe77]) lab.hook_rt(address,(hle,regs)=>{
    locks.push([address,regs.d0&65535]);
    hle.finish(regs,{d0:0});
  },'model isolated encoder queue lock');
  const allocations=[];
  lab.hook_rt(0x600240ea,(hle,regs)=>{
    allocations.push([regs.mdr,regs.d0]);
    assert.ok(allocations.length<=2);
    hle.finish(regs,{a0:allocations.length===1 ? input : command});
  },'supply isolated driver input and command');
  lab.hook_rt(0x6053c634,(hle,regs)=>hle.finish(regs),'skip encoder diagnostics');
  lab.hook_rt(0x6004c404,(hle,regs)=>hle.finish(regs,{d0:3753,d1:0}),
    'supply encoder clock sample');
  for (const address of [0x60023f80,0x60535fc6]) lab.hook_rt(address,(_hle,regs)=>{
    throw Error(`Unexpected encoder diagnostic at ${regs.mdr.toString(16)} for ${regs.a0.toString(16)} (${regs.d0})`);
  },'fail on encoder diagnostic');
  const send=call(0x6053ad55,{},[0,0],0x6053fc5b);
  for (const address of [0x6053fe29,0x6053fdf5,0x6053fe5a,0x6053fe77,0x600240ea,0x6053c634,0x6004c404,
    0x60023f80,0x60535fc6])
    lab.hooks.delete(address);
  assert.equal(send.pc,0x6053fc5b);
  assert.equal(received,0xa32ed59c);
  assert.deepEqual(sim.read(0xa32ed5f0,16),sim.read(received,16));
  assert.deepEqual(locks.map(([routine])=>routine),[0x6053fe5a,0x6053fe77,0x6053fe5a,0x6053fe77]);
  assert.deepEqual(locks.slice(0,2).map(([,lock])=>lock),[0xa00d,0xa00d]);
  assert.equal(locks[2][1],locks[3][1]);
  assert.deepEqual(allocations,[[0x60535022,28],[0x6053503d,48]]);
  assert.deepEqual([0,4,8,12,16,20,24].map(offset=>sim.u32(input+offset)),
    [0,planes[0],planes[2],0,planes[1],planes[2],0]);
  assert.deepEqual([sim.u32(pending),sim.u32(pending+128)],[command,1]);
  assert.deepEqual([sim.u32(command),sim.u32(command+28),sim.u32(command+40)],[input,1,4]);
  assert.deepEqual([send.d0&65535,send.d1&65535,send.a1],[0x901c,0x9022,1]);
  assert.deepEqual([0,4,8,12].map(offset=>sim.u32(send.a0+offset)),[handle,4,command,0]);
  return {command:4,queue:send.d0&65535,signal:send.d1&65535,inputPlanes:planes,dimensions,
    memoryBytes,streamBufferBytes};
}

function checkVideoSubmission(lab,call,plan,layout,address,codecDescriptor,encoderHeight) {
  const {sim}=lab;
  const input=DATA+275000, controls=input+336, frame=controls+64;
  const request=frame+64, envelope=request+32;
  const seed=Buffer.alloc(336);
  seed.writeUInt32LE(address,12);
  seed.writeUInt32LE(codecDescriptor,320);
  sim.write(input,seed);
  const settings=Buffer.alloc(64);
  settings[0]=8;
  settings.writeUInt16LE(24,6);
  settings.writeUInt16LE(24,8);
  sim.write(controls,settings);
  sim.write(frame,Buffer.alloc(64));
  sim.write(request,Buffer.alloc(48));

  const prepared=call(0x6046f323,{a0:input,a1:controls,d0:frame},[0xf0,48]);
  assert.equal(prepared.pc,CALLER+7);
  assert.equal(prepared.d0,0);
  assert.equal(sim.u32(frame),address);
  assert.deepEqual([...sim.read(frame+18,5)],[8,0,0,0,layout.codec]);

  const allocations=[];
  lab.hook_rt(0x60024068,(hle,regs)=>{
    allocations.push([regs.mdr,regs.d0]);
    assert.ok(allocations.length<=2);
    hle.finish(regs,{a0:allocations.length===1 ? request : envelope});
  },'supply isolated video frame request and envelope');
  let mailbox;
  lab.hook_rt(0x60033c7b,(hle,regs)=>{
    assert.equal(mailbox,undefined);
    assert.deepEqual([regs.d0&65535,regs.d1,regs.a0],[0xa01b,16,envelope]);
    mailbox={id:regs.d0&65535,bytes:sim.read(regs.a0,16)};
    hle.finish(regs,{d0:0});
  },'accept native video mailbox copy');
  const signal=call(0x6046f60c,{a0:frame,d0:0,d1:0},[0xf0,84],0x60035ee7);
  lab.hooks.delete(0x60024068);
  lab.hooks.delete(0x60033c7b);
  assert.equal(signal.pc,0x60035ee7);
  assert.deepEqual([signal.d0&65535,signal.d1],[0xa016,1]);
  assert.deepEqual(allocations,[[0x60475df9,32],[0x6047583a,16]]);
  assert.deepEqual([0,4,8,12].map(offset=>sim.u32(envelope+offset)),[0x2004,24,0x1005,request]);
  assert.equal(sim.u32(request+4),request+20);
  const luma=sim.u32(request+20),chroma=sim.u32(request+24),pitchBytes=sim.u32(request+28);
  assert.deepEqual([luma,chroma,pitchBytes],[address,address+layout.planeOffset,
    layout.pitch*(layout.codec ? 4/3 : 1)]);
  assert.equal(sim.read(flags,1)[0],6);
  const encoder=plan.height<=2880
    ? checkEncoderReceiver(lab,call,mailbox,signal.d0&65535,[luma,chroma,pitchBytes],plan.codec,encoderHeight)
    : undefined;
  call(0x604707e2,{d0:address,d1:2},[0xe0,28]);
  assert.equal(sim.read(flags,1)[0],4);
  return {channel:mailbox.id,signal:signal.d0&65535,packet:0x1005,pitchBytes,luma,chroma,encoder};
}

function experimentImage(plan, resizeWorkspace, stockVideoLayout, stockEncoderGeometry) {
  const {width,height,codec,pitch,planeOffset,stride,count}=plan;
  const rom=Buffer.from(loadImage());
  const replace=(...args)=>replaceOperand(rom,...args);

  // Format 1 has no stock size entry. Use its full-height input and
  // populate only the processing column exercised by this job.
  for (const [address,value] of [[0x606572c6,5184],[0x606572c8,3888],
                               [0x60657c92,width],[0x60657d82,height]])
    replace(address,[],0,value,2);

  // Carry the new size in the UHD descriptor family in this emulator copy.
  replace(0x60488fc9,[0xfa,0xc8],3840,width,2);
  replace(0x60488fd2,[0xfa,0xc8],2160,height,2);
  replace(0x6046d280,[0x2c],3840,width,2);
  replace(0x6046d30a,[0x2d],2160,height,2);
  if (codec===0) {
    replace(0x6046d212,[0xfc,0xc3],8570880,planeOffset,4);
    replace(0x6046d22a,[0x2c],3968,pitch,2);
  } else {
    replace(0x6046d235,[0xfc,0xc3],11335680,planeOffset,4);
    replace(0x6046d24d,[0x2c],3936,pitch,2);
  }
  // The outgoing frame packet has a separate byte pitch and plane offset.
  if (!stockVideoLayout && codec===0) {
    replace(0x60475e48,[0x2c],3968,pitch,2);
    replace(0x60475e4b,[0xfc,0xc1],8570880,planeOffset,4);
  }
  if (!stockVideoLayout && codec===1) {
    replace(0x60475e57,[0x2c],5248,pitch*4/3,2);
    replace(0x60475e5a,[0xfc,0xc1],11335680,planeOffset,4);
  }
  replace(0x60470673,[0xfc,0xcf],17003520,stride,4);
  replace(0x604706ad,[0x80],9,count,1);
  if (!stockEncoderGeometry) {
    replace(0x6053e7bd,[0x2c],3840,width,2);
    replace(0x6053e7c3,[0x2c],2160,height,2);
  }
  if (resizeWorkspace) {
    // Keep the requested size and the size recorded for the worker aligned.
    replace(0x60465a89,[0xfc,0xcd],stockWorkspaceBytes,trialWorkspaceBytes,4);
    replace(0x6046ad1c,[0xfc,0xcc],stockWorkspaceBytes,trialWorkspaceBytes,4);
  }
  return rom;
}

function check(plan, {rejected=false,alternateRoute=false,resizeWorkspace=false,
  completeAuxiliary=true,completeMovie=true,enableRecorder=false,initializeOutputPool=false,
  stockVideoLayout=false,stockEncoderGeometry=false}={}) {
  const {width,height,codec,pitch,planeOffset,stride,count,candidate}=plan;
  const lab=new HLE({rom:candidate ? experimentImage(plan,resizeWorkspace,stockVideoLayout,stockEncoderGeometry)
    : loadImage(),createHash});
  const {sim}=lab;
  lab.install_base_stubs();
  const call=(pc,regs,frame,stop)=>lab.call(pc-base+0x50000000,regs,null,frame,
    50000,stop===undefined ? null : new Set([stop]));
  const half=address=>Buffer.from(sim.read(address,2)).readUInt16LE();
  try {
    initializePools(sim,call);
    const pool=alternateRoute ? initializeWorkspacePool(lab,call) : null;
    const controls=DATA+150000, job=controls+56, rec=job+800, aux=DATA+158000;
    const seed=Buffer.alloc(5100);
    // Synthetic nonzero scale input to pass the outer builder's early gate.
    seed.writeUInt16LE(1,56+236);
    seed.writeUInt32LE(1,56+364);
    seed[56+718]=candidate || rejected ? 1 : 13;
    sim.write(controls,seed);
    const settings=Buffer.alloc(200);
    settings[11]=1;
    sim.write(aux,settings);
    assert.equal(call(0x6070b65e,{a0:controls,d0:0},[0x30,24]).d0,0);
    const processingHandle=half(job+10);
    assert.equal(processingHandle>>>8,92);
    const processingBuffer=sim.u32(controls+28);
    assert.notEqual(processingBuffer,0);

    // Supply the recorder context after the processing allocation, as
    // the stock job initializer fills its own defaults for these fields.
    sim.write(job+712,Uint8Array.of(codec));
    sim.write(job+751,Uint8Array.of(1,24));
    sim.write(job+830,Uint8Array.of(1));
    sim.write(job+902,Uint8Array.of(8));
    sim.write(job+908,Uint8Array.of(4,0,0,0));
    const output=Buffer.alloc(4);
    output.writeUInt16LE(width);
    output.writeUInt16LE(height,2);
    sim.write(job+872,output);

    const stack=DATA+248000, key=stack+36;
    sim.write(key,Buffer.alloc(9));
    const lookup=lab.call(0x60487383-base+0x50000000,{a2:key,a3:job},null,[0,0],
      10000,new Set([0x604873ae]),[CALLER,stack]);
    assert.equal(lookup.pc,0x604873ae);
    assert.equal(lookup.d2&65535,0);
    assert.equal(sim.read(key+5,1)[0],4);
    assert.deepEqual([...sim.read(sim.u32(rec+3264)+12,2)],[9,codec]);

    // The test places the output at job+800 to retain the descriptor.
    // Supply its separate processing settings after the key lookup.
    sim.write(rec+102,Uint8Array.of(3));
    sim.write(rec+138,Uint8Array.of(candidate || rejected ? 0 : 27));
    sim.write(job+386,Uint8Array.of(2));
    if (alternateRoute) {
      // Drive the stock route selector and let the worker run its stages.
      sim.write(job+52,Uint8Array.of(1));
      sim.write(job+672,Uint8Array.of(0));
    }

    call(0x60470661,{d0:8},[0xc0,12]);
    sim.write(flags,Buffer.alloc(36));
    assert.equal(half(ringSize),count);
    const workspaceBytes=resizeWorkspace ? trialWorkspaceBytes : stockWorkspaceBytes;
    let workspaceAllocations=0;
    if (alternateRoute) {
      lab.hook_rt(0x605434a9,({sim},regs)=>{
        assert.deepEqual([regs.a1,regs.d0],[5,workspaceBytes]);
        workspaceAllocations++;
        sim.run([],true);
      },'observe native route 2 allocation');
    }
    const built=call(0x6046c1f8,{a0:job,a1:aux,d0:rec},[0xf0,16]);
    const workspace=sim.u32(rec+2712);
    if (alternateRoute) {
      lab.hooks.delete(0x605434a9);
      assert.equal(workspaceAllocations,1);
      assert.equal(sim.read(rec+2664,1)[0],2);
      assert.equal(workspace,workspaceStart);
      assert.equal(sim.u32(rec+2716),workspaceBytes);
    }
    const sizing=Array.from({length:5},(_,i)=>half(rec+190+2*i));
    if (rejected) {
      assert.equal(built.d0&65535,40197);
      assert.equal(sim.u32(rec+160),0);
      assert.deepEqual(sizing,[5360,5208,3912,5184,3888]);
      return {codec,status:built.d0&65535,output:sizing.slice(3)};
    }
    assert.equal(built.pc,CALLER+7);
    assert.equal(built.d0&65535,0);
    assert.deepEqual(sizing.slice(3),[width,height]);
    if (candidate) {
      assert.deepEqual(sizing.slice(0,3),[5360,5208,3912]);
      assert.deepEqual([half(rec+204),half(rec+206)],[2592,1944]);
    }
    assert.equal(sim.u32(rec+180),processingBuffer);
    assert.equal(sim.read(0xa33f3640,1)[0],0);
    const window=Array.from({length:4},(_,i)=>half(rec+2848+2*i));
    assert.deepEqual(window,[2591,5183,1943,3887]);
    assert.equal(sim.read(rec+3121,1)[0],codec+1);

    function frameAt(index) {
      const start=ringStart+index*stride;
      assert.equal(sim.u32(ringAddresses+4*index),start);
      assert.equal(sim.u32(rec+160),start);
      assert.deepEqual([sim.u32(rec+1832),sim.u32(rec+1836)],[start,start+planeOffset]);
      assert.deepEqual([1842,1844,1846].map(n=>half(rec+n)),[pitch,width,height]);
      assert.equal(sim.read(flags+index,1)[0],4);
      assert.ok(start+stride<=ringEnd);
      return start;
    }
    const slots=[frameAt(0)];
    // The stock context initializer can run with an isolated heap.
    const initialization=DATA+254000;
    assert.equal(call(0x6046bce0,{a0:initialization,a1:job},[0xf0,40]).d0,0);
    assert.equal(half(initialization+10),2);
    lab.hook_rt(0x60023fe6,malloc,'allocate isolated development context');
    const contextInit=call(0x604b374b,{a0:initialization,a1:initialization+64,d0:0},[0xf0,36]);
    lab.hooks.delete(0x60023fe6);
    assert.equal(contextInit.pc,CALLER+7);
    assert.equal(half(initialization+64),0);
    const development=contextInit.d0>>>0;
    assert.notEqual(development,0);
    const contextPointer=Buffer.alloc(4);
    contextPointer.writeUInt32LE(development);
    sim.write(rec+132,contextPointer);
    const envelope=DATA+255000, copy=DATA+256000;
    const jobPointer=Buffer.alloc(16);
    jobPointer.writeUInt32LE(job,12);
    sim.write(envelope,jobPointer);
    sim.write(copy,Buffer.alloc(4124));
    let allocationSize;
    lab.hook_rt(0x60023fe6,(hle,regs)=>{
      allocationSize=regs.d0;
      hle.finish(regs,{a0:copy});
    },'supply isolated recorder handoff buffer');
    // Keep the real frame serialization and stop at the kernel send.
    const send=call(0x6048254f,{a0:envelope,d0:1},[0xf0,96],0x6004d171);
    lab.hooks.delete(0x60023fe6);
    assert.equal(send.pc,0x6004d171);
    assert.equal(allocationSize,4124);
    assert.equal(send.d0,0x2017);
    assert.equal(send.d1>>>0,0xffffffff);
    const message=sim.u32(send.a0);
    assert.equal(sim.u32(send.a0+4),16);
    assert.equal(sim.u32(message+8),1);
    assert.equal(sim.u32(message+12),copy);
    assert.deepEqual(sim.read(copy,4096),sim.read(job,4096));
    assert.equal(sim.u32(copy+800+160),slots[0]);
    assert.equal(sim.u32(copy+800+180),processingBuffer);
    assert.deepEqual([half(copy+800+1844),half(copy+800+1846)],[width,height]);

    // Deliver the captured message to the stock worker dispatcher on
    // the same emulator instance. The task envelope normally comes
    // from the kernel receive wrapper.
    const workerMessage=envelope+32, receiveBuffer=envelope+64;
    sim.write(workerMessage,sim.read(message,16));
    const receivePointer=Buffer.alloc(8);
    receivePointer.writeUInt32LE(workerMessage,4);
    sim.write(receiveBuffer,receivePointer);
    const delivery=Buffer.alloc(20);
    delivery.writeUInt16LE(send.d0);
    delivery.writeUInt32LE(sim.u32(workerMessage+8),4);
    delivery.writeUInt32LE(receiveBuffer,12);
    sim.write(envelope,delivery);
    assert.equal(sim.u32(0x6065a784+8*4),0x60481ad1);
    const worker=0x62f5624c, processingCall=0x604820cd;
    lab.hook_rt(processingCall,({sim},regs)=>{
      assert.equal(sim.u32(regs.sp+28),copy);
      assert.equal(sim.u32(regs.sp+32),copy+800);
      assert.equal(sim.u32(regs.a0),development);
      assert.equal(sim.u32(regs.a0+4),copy+800+180);
      assert.equal(sim.u32(copy+800+180),processingBuffer);
      assert.deepEqual([half(copy+800+196),half(copy+800+198)],[width,height]);
      assert.equal(sim.u32(worker+128),slots[0]);
      assert.deepEqual(sim.read(worker+132,108),sim.read(copy+800+3152,108));
      assert.equal(sim.u32(worker+256),sim.u32(rec+3264));
      sim.run([],true);
    },'observe stock development parameter call');
    lab.hook_rt(0x604b3e06,({sim},regs)=>{
      assert.equal(regs.d0>>>0,development);
      assert.deepEqual([82,84,86,88,90].map(offset=>half(development+offset)),sizing);
      assert.deepEqual([7526,7528,7530].map(offset=>half(development+offset)),[pitch,width,height]);
      assert.equal(sim.u32(development+64),processingBuffer);
      assert.deepEqual([7508,7516].map(offset=>sim.u32(development+offset)),[slots[0],slots[0]+planeOffset]);
      sim.run([],true);
    },'observe context entering native development engine');
    let regionConversions=0;
    lab.hook_rt(0x6052d50e,({sim})=>{
      regionConversions++;
      sim.run([],true);
    },'observe development region conversions');
    let engineStatus;
    lab.hook_rt(0x6047a1c9,({sim},regs)=>{
      engineStatus=regs.d0&65535;
      sim.run([],true);
    },'observe native development status before wrapper');
    const engineReturn=0x6048212e;
    const workspaceCommands=[];
    if (alternateRoute) lab.hook_rt(0x604af7d8,({sim},regs)=>{
      if (regs.d0===18 || regs.d0===19) {
        assert.equal(regs.a0,development);
        assert.equal(sim.u32(regs.a1+4),0);
        workspaceCommands.push({command:regs.d0,offset:sim.u32(regs.a1)-workspace,bytes:sim.u32(regs.a1+8)});
      }
      sim.run([],true);
    },'observe route 2 buffer command');
    const finishProcessor=alternateRoute && (!candidate || resizeWorkspace)
      ? observeProcessor(lab,completeAuxiliary,development,
        {width,height,planeOffset,source:processingBuffer,destination:slots[0]},completeMovie) : null;
    let stop=engineReturn;
    if (alternateRoute) stop=clockWrite;
    if (finishProcessor) stop=CALLER+7;
    const completedCopy=copy+5000;
    let completedMessage;
    if (finishProcessor) {
      // Isolated diagnostics have no UART. Keep the caller's byte return.
      lab.hook_rt(0x600213f3,(hle,regs)=>hle.finish(regs,{d0:regs.d0<<24>>24}),
        'sink diagnostic UART byte');
      lab.hook_rt(0x6004d171,(hle,regs)=>{
        assert.ok(completeAuxiliary && completeMovie);
        assert.equal(completedMessage,undefined);
        assert.deepEqual([regs.d0,regs.d1>>>0,regs.mdr,sim.u32(regs.a0+4)],[0x2018,0xffffffff,0x6047367c,16]);
        completedMessage=Buffer.from(sim.read(sim.u32(regs.a0),16));
        assert.deepEqual([0,4,8,12].map(offset=>completedMessage.readUInt32LE(offset)),[0x2017,0,1,completedCopy]);
        hle.finish(regs,{d0:0});
      },'receive the native processed-frame message');
    }
    if (finishProcessor && completeAuxiliary && completeMovie) lab.hook_rt(0x60023fe6,(hle,regs)=>{
      // Keep the worker's completion copy outside the synthetic development heap.
      assert.equal(regs.mdr,0x60481bfd);
      assert.equal(regs.d0,4124);
      hle.finish(regs,{a0:completedCopy});
    },'supply distinct completion allocation');
    const developed=call(0x60481ad6,{a0:envelope},[0x20,12],stop);
    assert.equal(developed.pc,stop);
    lab.hooks.delete(0x60023fe6);
    lab.hooks.delete(0x6004d171);
    lab.hooks.delete(processingCall);
    lab.hooks.delete(0x604b3e06);
    lab.hooks.delete(0x6052d50e);
    lab.hooks.delete(0x6047a1c9);
    lab.hooks.delete(0x604af7d8);
    assert.equal(regionConversions,2);
    assert.equal(engineStatus,0);
    const engineState=sim.u32(development+10276);
    const backendRoute=sim.read(engineState+5383,1)[0];
    if (alternateRoute) {
      assert.equal(backendRoute,2);
      if (!finishProcessor) assert.equal(developed.d0,0x20000);
      const stages=half(development+10270);
      assert.equal(stages,3);
      const callbacks=Array.from({length:stages},(_,i)=>sim.u32(development+9100+12*i));
      assert.deepEqual(callbacks,[0x604cb324,0x604cb341,0x604cb3b4]);
      const regions=[152,228].map(offset=>[24,26].map(field=>half(development+64+offset+field)));
      const sourceRegions=[476,560].map(offset=>[16,18].map(field=>half(copy+800+offset+field)));
      assert.deepEqual(regions,sourceRegions);
      assert.deepEqual(sourceRegions,candidate ? [[43,31],[324,244]] : [[43,33],[123,68]]);
      const processor=finishProcessor?.(sourceRegions,developed);
      const [firstBytes,secondBytes]=sourceRegions.map(([columns,rows])=>Math.ceil(columns/64)*64*rows*2);
      assert.deepEqual(workspaceCommands,[
        {command:18,offset:0,bytes:firstBytes},
        {command:19,offset:firstBytes,bytes:secondBytes},
      ]);
      const workspaceEnd=workspaceCommands[1].offset+workspaceCommands[1].bytes;
      let recorder;
      const expectCompletion=Boolean(finishProcessor) && completeAuxiliary && completeMovie;
      assert.equal(Boolean(completedMessage),expectCompletion);
      if (completedMessage) {
        sim.write(workerMessage,completedMessage);
        delivery.writeUInt16LE(0x2018);
        delivery.writeUInt32LE(completedMessage.readUInt32LE(8),4);
        sim.write(envelope,delivery);
        recorder=checkMovieCompletion(lab,call,envelope,completedCopy,plan,slots[0],workspace,enableRecorder,
          initializeOutputPool);
      }
      lab.hooks.delete(0x600213f3);
      const reservedBytes=checkWorkspaceReuse(call,sim,workspace,count,workspaceBytes,pool.end,Boolean(finishProcessor));
      assert.equal(reservedBytes,Math.ceil(workspaceBytes/pool.pageBytes)*pool.pageBytes);
      assert.equal(workspaceEnd<=workspaceBytes,!candidate || resizeWorkspace);
      assert.equal(workspaceEnd<=reservedBytes,!candidate || resizeWorkspace);
      return {codec,width,height,pitch,backendRoute,callbacks,regions,workspaceBytes,reservedBytes,heldWorkspaces:count,
        workspaceCommands,workspaceEnd,stop,processor,recorder};
    }
    assert.equal(developed.d0&65535,0);
    assert.equal(backendRoute,0);
    const handoff={queue:send.d0,command:16,allocationSize,recordBytes:4096,window,
      processingCall,engineReturn,engineStatus,regionConversions,backendRoute,
      workerCodec:sim.read(sim.u32(worker+256)+13,1)[0]};
    assert.equal(handoff.workerCodec,codec);
    const videoLayout=stockVideoLayout ? framePlan(3840,2160,codec) : plan;
    const encoderHeight=stockEncoderGeometry ? 2160 : height;
    const videoSubmission=checkVideoSubmission(lab,call,plan,videoLayout,slots[0],sim.u32(worker+256),encoderHeight);
    if (stockVideoLayout) {
      assert.ok(videoSubmission.chroma<slots[0]+planeOffset);
      return {codec,width,height,plannedChroma:slots[0]+planeOffset,videoSubmission};
    }
    if (stockEncoderGeometry) return {codec,width,height,videoSubmission};
    if (width===5184 && codec===0) {
      // Replay the old pitch through the same stock descriptor converter.
      const unaligned=Buffer.from(sim.read(rec+1832,76));
      unaligned.writeUInt16LE(5312,10);
      sim.write(initialization+128,unaligned);
      const converted=call(0x6047b594,{a0:initialization+128,a1:initialization+256,d0:4,d1:0},[0xf0,36]);
      assert.equal(converted.pc,CALLER+7);
      assert.equal(converted.d0&65535,0);
      assert.equal(half(initialization+256+18),pitch);
    }
    for (let i=1;i<count;i++) {
      assert.equal(call(0x6046d0e3,{a0:job,a1:aux,d0:rec},[0xf0,88]).d0&65535,0);
      slots.push(frameAt(i));
    }
    const fullRingPick=call(0x604706bd,{d0:0},[0x80,8]).d0>>>0;
    assert.ok(slots.includes(fullRingPick));
    assert.ok([...sim.read(flags,count)].every(value=>value===4));

    // Model a guard in the emulator after the stock picker and before
    // the builder records or marks the returned address.
    let guarded=0;
    lab.hook_rt(0x6046d12f,({sim},regs)=>{
      const index=slots.indexOf(regs.d0>>>0);
      assert.ok(index>=0);
      if (sim.read(flags+index,1)[0]===0) {
        sim.run([],true);
        return;
      }
      const record=sim.u32(regs.sp+24);
      sim.write(record+160,Buffer.alloc(4));
      sim.set_registers({...regs,pc:0x6046d3cc,d3:allocationFailure});
      guarded++;
    },'occupied recorder frame guard');
    const full=call(0x6046c1f8,{a0:job,a1:aux,d0:rec},[0xf0,16]);
    assert.equal(full.d0&65535,allocationFailure);
    assert.equal(guarded,1);
    assert.equal(sim.u32(rec+160),0);
    assert.ok(sim.read(rec+1832,76).every(value=>value===0));
    assert.ok([...sim.read(flags,count)].every(value=>value===4));

    const release=address=>call(0x604707e2,{d0:address,d1:4},[0xe0,28]);
    release(slots[1]);
    assert.equal(sim.read(flags+1,1)[0],0);
    assert.equal(call(0x6046d0e3,{a0:job,a1:aux,d0:rec},[0xf0,88]).d0&65535,0);
    frameAt(1);
    for (const address of slots) release(address);
    assert.ok([...sim.read(flags,count)].every(value=>value===0));

    // Reuse the same processing request for one minute's worth of
    // descriptors. Model completions before the ring becomes full.
    const frames=candidate ? 1440 : 0;
    const retained=[];
    for (let i=0;i<frames;i++) {
      if (retained.length===count-1) release(retained.shift());
      const next=call(0x6046c1f8,{a0:job,a1:aux,d0:rec},[0xf0,16]);
      assert.equal(next.pc,CALLER+7);
      assert.equal(next.d0&65535,0);
      assert.deepEqual([half(rec+196),half(rec+198)],[width,height]);
      const address=sim.u32(rec+160);
      assert.ok(!retained.includes(address));
      frameAt(slots.indexOf(address));
      retained.push(address);
    }
    for (const address of retained) release(address);
    assert.ok([...sim.read(flags,count)].every(value=>value===0));

    const context=DATA+240000, parameters=context+512, track=parameters+192;
    const settingsBlock=Buffer.alloc(192);
    settingsBlock.writeUInt32LE(6,36);
    settingsBlock.writeUInt32LE(2398,40);
    settingsBlock.writeUInt32LE(24,44);
    settingsBlock[65]=1;
    settingsBlock[71]=codec;
    settingsBlock[74]=4;
    settingsBlock.writeUInt32LE(width,92);
    settingsBlock.writeUInt32LE(height,96);
    sim.write(context,settingsBlock);
    call(0x6053e5a7,{a0:context,a1:parameters},[0xf0,40]);
    const encoder=[sim.u32(parameters+16),sim.u32(parameters+20)];
    assert.deepEqual(encoder,[width,height]);
    sim.write(track,Buffer.alloc(352));
    call(0x6053ea69,{a0:context,a1:track,d0:track+32},[0xf0,28]);
    assert.deepEqual([sim.u32(track+8),sim.u32(track+12)],encoder);
    assert.deepEqual(sim.read(track+136,148),sim.read(parameters,148));
    // Enter the native caller at its frame builder call. The job and
    // output are already allocated. Upstream command handling is absent.
    for (const address of slots) call(0x6047079f,{d0:address,d1:4},[0xe0,28]);
    const handles=Array.from({length:5},(_,i)=>half(job+10+2*i)).filter(Boolean);
    const pools=handles.map(handle=>sim.u32(poolRoot+8*(handle>>>8)));
    const available=pools.map(pool=>half(pool+20));
    const callerLocals=Buffer.alloc(8);
    callerLocals.writeUInt32LE(rec);
    callerLocals.writeUInt32LE(job,4);
    lab.hook_rt(0x604829be,({sim},regs)=>{
      sim.write(regs.sp+12,callerLocals);
      sim.run([],true);
    },'seed native frame caller stack');
    let builderStatus, cleanupAddress;
    lab.hook_rt(0x604829ce,({sim},regs)=>{
      builderStatus=regs.d0&65535;
      sim.run([],true);
    },'observe rejected frame status',true);
    lab.hook_rt(0x60482af6,({sim},regs)=>{
      cleanupAddress=regs.d0>>>0;
      sim.run([],true);
    },'observe recorder release address',true);
    // The diagnostic print reaches an unmapped UART in this isolated lab.
    lab.hook_rt(0x600213f3,(hle,regs)=>hle.finish(regs,{d0:regs.d0<<24>>24}),
      'sink diagnostic UART byte');
    const cleanup=call(0x604829be,{},[0xf0,128],0x60482afd);
    assert.equal(cleanup.pc,0x60482afd);
    assert.equal(builderStatus,allocationFailure);
    assert.equal(guarded,2);
    assert.equal(cleanupAddress,0);
    assert.ok([...sim.read(flags,count)].every(value=>value===4));
    assert.deepEqual(pools.map(pool=>half(pool+20)),available.map(free=>free+1));
    for (const [index,handle] of handles.entries()) {
      assert.equal(sim.u32(pools[index]+4)&(1<<((handle&255)-1)),0);
    }
    for (const address of slots) release(address);
    assert.ok(sim.read(flags,count).every(value=>value===0));
    return {codec,sizing,pitch,planeOffset,stride,count,frames,handoff,videoSubmission,ringExtent:stride*count,
      fullRingReissuesHeldBuffer:true,guarded,fullRingStatus:builderStatus,
      cleanupAddress,processingHandlesReleased:handles.length,
      processingBufferBytes:sim.u32(0xa32de744),
      debugFrameBytes:sim.u32(0xa32de74c),encoder,secondary:[sim.u32(parameters+24),sim.u32(parameters+28)]};
  } finally {
    lab.close();
  }
}

function checkProcessingPool(bytes,count) {
  const rom=Buffer.from(loadImage());
  replaceOperand(rom,0x60540fc0,[0x80],stockProcessingCount,count,1);
  replaceOperand(rom,0x60540fdf,[0xfc,0xcd],stockProcessingBytes,bytes,4);
  replaceOperand(rom,0x6046cbfa,[0xfc,0xcd],stockProcessingBytes,bytes,4);
  const lab=new HLE({rom,createHash});
  const {sim}=lab;
  lab.install_base_stubs();
  const call=(pc,regs,frame)=>lab.call(pc-base+0x50000000,regs,null,frame,50000);
  const half=address=>Buffer.from(sim.read(address,2)).readUInt16LE();
  try {
    initializePools(sim,call);
    const pool=sim.u32(poolRoot+8*92);
    const smallPool=sim.u32(poolRoot+8*7);
    assert.deepEqual([half(pool+24),sim.u32(pool+12)],[count,bytes]);
    assert.deepEqual([half(smallPool+24),sim.u32(smallPool+12)],[4,2833152]);

    function allocate(index,poolId) {
      const job=DATA+150000+2048*index;
      const seed=Buffer.alloc(1024);
      seed[718]=13;
      sim.write(job,seed);
      const status=call(0x6046163c,{a0:job+10,d0:poolId<<8},[0xf0,72]).d0;
      const handle=half(job+10);
      const address=handle ? call(0x60458f3c,{d0:handle},[0xc0,52]).d0>>>0 : 0;
      return {status,address,handle,job};
    }
    function release({status,handle}) {
      assert.equal(status,0);
      assert.equal(call(0x60541de6,{d0:handle,a0:0},[0xf0,40]).d0,0);
    }

    const held=Array.from({length:count},(_,i)=>allocate(i,92));
    for (const {status,handle} of held) {
      assert.equal(status,0);
      assert.equal(handle>>>8,92);
    }
    assert.deepEqual(held.map(({address})=>address),
      Array.from({length:count},(_,i)=>processingStart+i*bytes));
    const refused=allocate(count,92);
    assert.deepEqual([refused.status,refused.address,refused.handle],[allocationFailure,0,0]);
    assert.equal(half(pool+20),0);

    const output=DATA+170000, aux=DATA+175000;
    sim.write(output,Buffer.alloc(4096));
    sim.write(output+102,Uint8Array.of(3));
    sim.write(output+138,Uint8Array.of(27));
    sim.write(aux,Buffer.alloc(256));
    assert.equal(call(0x6046cb9e,{a0:held[0].job,a1:aux,d0:output},[0xf0,36]).d0,0);
    assert.equal(sim.u32(output+180),processingStart);
    assert.equal(sim.u32(0xa32de700),processingStart);
    assert.equal(sim.u32(0xa32de744),bytes);

    const smallBytes=sim.u32(smallPool+12);
    const small=Array.from({length:4},(_,i)=>allocate(count+1+i,7));
    for (const {status,handle} of small) {
      assert.equal(status,0);
      assert.equal(handle>>>8,7);
    }
    assert.deepEqual(small.map(({address})=>address),
      Array.from({length:4},(_,i)=>smallPoolStart+i*smallBytes));
    const overlapWithSmallPool=Math.max(0,
      Math.min(processingStart+count*bytes,smallPoolStart+small.length*smallBytes)-smallPoolStart);
    for (const item of small) release(item);

    const freed=held.pop();
    release(freed);
    assert.equal(half(pool+20),1);
    const reused=allocate(count,92);
    assert.deepEqual([reused.address,reused.handle],[freed.address,freed.handle]);
    release(reused);
    for (const item of held) release(item);
    assert.equal(half(pool+20),count);
    assert.equal(sim.u32(pool+4),0);
    return {bytes,count,extent:bytes*count,overlapWithSmallPool,
      exhaustedStatus:refused.status,releasedSlotReused:true};
  } finally {
    lab.close();
  }
}

const stock=[],rejected=[],trial=[],backend=[],resizedBackend=[],videoLayoutControls=[],encoderGeometryControls=[];
for (const codec of [0,1]) {
  stock.push(check(framePlan(3840,2160,codec)));
  rejected.push(check(framePlan(3840,2160,codec),{rejected:true}));
  for (const [width,height] of [[3840,2880],[5184,3888]]) {
    const plan=framePlan(width,height,codec);
    trial.push(check(plan));
    videoLayoutControls.push(check(plan,{stockVideoLayout:true}));
  }
  encoderGeometryControls.push(check(framePlan(3840,2880,codec),{stockEncoderGeometry:true}));
  for (const [width,height] of [[3840,2160],[3840,2880],[5184,3888]])
    backend.push(check(framePlan(width,height,codec),{alternateRoute:true}));
  for (const [width,height] of [[3840,2880],[5184,3888]])
    resizedBackend.push(check(framePlan(width,height,codec),{alternateRoute:true,resizeWorkspace:true}));
}
const uhdProcessor=backend.filter(row=>row.height===2160).map(row=>row.processor.registerHash);
const unsignaledBackend=check(framePlan(3840,2160,0),{alternateRoute:true,completeAuxiliary:false});
const unsignaledMovie=check(framePlan(5184,3888,1),{alternateRoute:true,resizeWorkspace:true,completeMovie:false});
const recorderTrial=check(framePlan(5184,3888,1),{alternateRoute:true,resizeWorkspace:true,enableRecorder:true});
const initializedRecorderTrial=check(framePlan(5184,3888,1),{alternateRoute:true,resizeWorkspace:true,
  enableRecorder:true,initializeOutputPool:true});
const trialProcessor=resizedBackend.map(row=>row.processor.registerHash);
assert.equal(new Set(uhdProcessor).size,1);
assert.equal(new Set(trialProcessor).size,1);
assert.notEqual(uhdProcessor[0],trialProcessor[0]);
assert.equal(unsignaledBackend.processor.registerHash,uhdProcessor[0]);
assert.equal(unsignaledMovie.processor.registerHash,recorderTrial.processor.registerHash);
for (const row of [...backend.filter(row=>row.height===2160),...resizedBackend])
  assert.equal(row.processor.nextImaging.value,row.height===2160 ? 0x980d1 : 0x982d1);
// A sample-count estimate for geometry row 0. Final packing is unknown.
const sampleCount=5360*3912;
const processing=[
  checkProcessingPool(stockProcessingBytes,stockProcessingCount),
  checkProcessingPool(sampleCount,Math.floor(stockProcessingBytes*stockProcessingCount/sampleCount)),
  checkProcessingPool(sampleCount,Math.floor((smallPoolStart-processingStart)/sampleCount)),
  checkProcessingPool(2*sampleCount,Math.floor((smallPoolStart-processingStart)/(2*sampleCount))),
];
console.log(JSON.stringify({stock,rejected,trial,backend,resizedBackend,unsignaledBackend,unsignaledMovie,recorderTrial,
  initializedRecorderTrial,videoLayoutControls,encoderGeometryControls,processing},null,2));
