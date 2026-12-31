// E147 display experiment. The emulator owns the live-view bank and composition.
import {openSync, readSync, closeSync, writeFileSync, mkdirSync, statSync, mkdtempSync, rmSync, readFileSync} from 'node:fs';
import {resolve, join} from 'node:path';
import {endianness,tmpdir} from 'node:os';
import {pathToFileURL,fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';

import {lookLab} from './looklab.mjs';
import {colorRecords,colorSlots,colorScratchBytes,checkColorSaturation} from './native-color.mjs';
import {retainRange,centerDigest,readProfile,profileRenderer} from './pipeline.mjs';
import {menuBoot,movieCodecMenu,pickFilm,dialControl,skipDialWrite} from './menu.mjs';
import {prepare, displayFrame, startRecorder} from './record.mjs';
const [dir, input, output, plan, web] = process.argv.slice(2);
if (!output) throw Error('node live.mjs EMU_DIR SOURCE.mp4 NEW_DIRECTORY [SCHEDULE.json [WEB_SRC]]');
process.env.OM_EMU_MODEL = 'E147';
const root = pathToFileURL(resolve(dir)+'/');
const load = path => import(new URL(path, root));
const hash = data => createHash('sha256').update(data).digest('hex');
if (hash(readFileSync(new URL('src/lab/camapp.mjs',root))) !==
    '759fb84b52f67e7eff8ac4fa45f04f5c4c42f00c898a449224c0b612d568ae34') throw Error('Use locked emulator index 2');
const cfg = plan ? JSON.parse(readFileSync(plan,'utf8')) : [];
const options = !Array.isArray(cfg);
if (options && (!cfg || ('film' in cfg) === ('schedule' in cfg))) throw Error('Choose film or schedule');
const menuMode = options && 'film' in cfg;
const codec = options ? cfg.codec ?? 'h264' : 'h264';
const limit = options ? cfg.frames ?? 60 : 60;
if (!Number.isInteger(limit) || limit<2 || limit>(cfg.encodeRepeats ? 180 : 900) || !['hevc','h264'].includes(codec)) throw Error('Invalid codec or frame limit');
const env = await load("checks/lib/env.mjs");
const control = options ? cfg.control : undefined;
if (control!==undefined && (menuMode || !['stock-card','caduceus-card'].includes(control)))
  throw Error('Controls require a schedule and stock-card or caduceus-card');
const detailTrial=cfg.noiseTrial!==undefined || cfg.sharpnessTrial!==undefined;
if (detailTrial && (!cfg.pipeline || cfg.film!==1 || cfg.model || cfg.recall ||
    (cfg.noiseTrial!==undefined && cfg.sharpnessTrial!==undefined)))
  throw Error('Vary one detail setting in an ungraded, native film 1 probe');
const boot = menuMode || control ? await menuBoot(load,cfg.noiseTrial,cfg.sharpnessTrial) : null;
if (control==='stock-card') boot.env.rom=env.loadImage();
const probe=cfg.pipeline===true;
const standard=cfg.standard===true;
if (cfg.gammaSweep && (!standard || !!cfg.standardGroup!==!!cfg.cameraCodec || cfg.standardStep))
  throw Error('Gamma sweep requires standard AVC or grouped HEVC without a picker step');
if (cfg.standardGroup && (!probe || cfg.cameraCodec!==1 || cfg.retainRange))
  throw Error('Grouped standard mode needs HEVC and the unchanged range table');
if (cfg.standardStep!==undefined && (!standard || !['left','right'].includes(cfg.standardStep)))
  throw Error('Standard step requires a standard mode and a direction');
if (standard && (!probe || control!=='caduceus-card' || cfg.model ||
    JSON.stringify(cfg.schedule)!=='[[0,null]]')) throw Error('Standard requires an ungraded pipeline control');
if (cfg.model && !probe) throw Error('Firmware model requires pipeline mode');
if (cfg.movieQueueProbe && !probe) throw Error('Movie queue probe requires pipeline mode');
if (cfg.codecMenu && (!probe || cfg.standardGroup || cfg.gammaSweep || cfg.recall))
  throw Error('Video Codec menu test requires a fresh movie pipeline');
if (cfg.retainRange!==undefined && ![true,false,'standard'].includes(cfg.retainRange))
  throw Error('Invalid movie range trial');
if (cfg.colorRecords && (!probe || standard))
  throw Error('Color record probe requires a film pipeline');
if (probe) {
  if ((!menuMode && !standard) || !cfg.traceModes || cfg.repeatProbe || ![0,1].includes(cfg.cameraCodec))
    throw Error('Pipeline probes require a native film or standard mode, camera codec and traceModes');
  if (cfg.retainRange) {
    if (cfg.cameraCodec!==1) throw Error('Range trial requires HEVC');
    if (boot.build==='movie-standard') {
      if (cfg.retainRange!=='standard') throw Error('The package only enables Same as Camera');
    } else boot.env.rom=retainRange(boot.env.rom,cfg.retainRange==='standard');
  }
} else if (cfg.retainRange) throw Error('Range trial requires pipeline mode');
const dial = options ? cfg.dialControl : undefined;
if (cfg.repeatProbe && (!menuMode || dial!=='stop-only')) throw Error('Repeat probe requires native stop-only mode');
const multi=cfg.encodeRepeats===true;
if (multi && (cfg.repeatProbe!=='mapped' || cfg.film!==1 || limit<30))
  throw Error('Multi-clip plan requires mapped repeats from film 1 and at least 30 frames');
const targeted=dial==='stop-only';
const standardEqual=dial==='standard-equal';
if ((targeted || standardEqual) && (!boot || control==='stock-card'))
  throw Error('Dial guard requires Caduceus');
if (!targeted && !standardEqual && dial!==undefined) {
  if (!boot || dial!==(control==='stock-card' ? 'caduceus' : 'stock'))
    throw Error('Dial control must invert the loaded ROM policy');
  boot.env.rom=dialControl(boot.env.rom,dial);
}
const {Player} = await load('src/lab/player.mjs');
const {PLAYER_PARSER} = await load('scenarios/session_replay.mjs');
const {LV_SCALED} = await load('src/lab/display.mjs');
const wide=cfg.wide===true;
let source;
if (wide) {
  if (!cfg.model || codec!=='hevc' || cfg.cameraCodec!==1 || endianness()!=='LE')
    throw Error('Wide input requires HEVC model on a little-endian host');
  [source]=JSON.parse(execFileSync('ffprobe',['-v','fatal','-select_streams','v:0','-of','json',
    '-show_entries','stream=codec_name,profile,pix_fmt,width,height,color_space,color_transfer,color_primaries,color_range,avg_frame_rate,nb_frames',resolve(input)])).streams;
  if (source?.codec_name!=='hevc' || source.profile!=='Main 10' || source.pix_fmt!=='yuv420p10le' ||
      source.color_space!=='bt2020nc' || source.color_transfer!=='bt2020-10' || source.color_primaries!=='bt2020' ||
      source.color_range!=='pc' || source.width!==3840 || source.height!==2160 || source.avg_frame_rate!=='24000/1001')
    throw Error('Expected full-range UHD Main 10 BT.2020 camera original');
}
const [w,h] = LV_SCALED.tft[0], size = plan ? 640*360*(wide?8:4) : w*h*2, fps = 15;
const ff = (...args) => execFileSync('ffmpeg',['-nostdin','-v','error','-n',...args]);
mkdirSync(output);
const tmp = mkdtempSync(join(tmpdir(),'omcine-'));
let fd, pl, recorder;
try {
  if (cfg.recall) {
    if (!menuMode || !['art','color'].includes(cfg.recall) || cfg.repeatProbe || dial!=='stop-only')
      throw Error('Use native stop-only mode with a saved art or color assignment');
    const {fileNvram}=await load('host/nvram.mjs');
    const state=join(tmp,'nvram.json');
    writeFileSync(state,readFileSync(join(process.env.OM_CINE_STATE,'nvram.json')));
    boot.env.nvram=fileNvram(state);
  }
  const path = join(tmp,'frames');
  ff('-i',resolve(input),'-map','0:v:0','-vf',
     wide ? 'fps=15,zscale=w=640:h=360:range=full:primaries=bt709:transfer=iec61966-2-1:matrix=gbr,format=gbrp16le,format=rgba64le' :
     plan ? 'fps=15,scale=640:360:force_original_aspect_ratio=decrease,pad=640:360:(ow-iw)/2:(oh-ih)/2,format=rgba' :
     `fps=${fps},scale=${w}:${h}:force_original_aspect_ratio=decrease:out_range=full:out_color_matrix=bt601,pad=${w}:${h}:(ow-iw)/2:(oh-ih)/2,format=yuyv422`,
     '-frames:v',String(multi ? limit*3 : limit),'-f','rawvideo',path);
  const available = statSync(path).size/size;
  if (multi && available!==limit*3) throw Error('Need three full source segments');
  const count = multi || cfg.loop ? limit : available;
  if (available<2 || !Number.isInteger(available)) throw Error('Missing or partial source frame');
  if (cfg.requireFull && count!==limit) throw Error('Insufficient source for requested duration');
  if (!Number.isInteger(count) || count < 2) throw Error('Need at least two frames');

  let graded;
  fd = openSync(path,'r');
  pl = new Player({...PLAYER_PARSER,no_browser:true,idle:'off',a15:'on',out:'<out>',no_wait_on_error:true},
    {...(boot?.env ?? {rom:env.loadImage()}),resBlock:env.loadBlock(),nand:env.loadNand(),createHash,wallClock:()=>performance.now()/1000});
  pl.open_session();
  const s = pl.session, lab = s.lab, ca = s.camapp;
  const now = () => lab.lab_time();
  const until = end => { while (now()<end) s.idle_slice(Math.min(end,now()+50e6)); };
  const idle = ms => until(now()+ms*1e6);
  const rec = () => { s.key('rec','down'); ca.pump(); idle(100); s.key('rec','up'); ca.pump(); };
  const modeTrace=cfg.traceModes ? [] : undefined;
  let phase='idle', pendingNoise;
  const movieQueue=[];
  let pendingMovie;
  if (cfg.movieQueueProbe) {
    const record=ca.take.record.bind(ca.take);
    ca.take.record=request=>{
      if (request.queue===0x2001) {
        const {command,task,sync,from,answer}=request;
        movieQueue.push({phase,command,task,sync,from,answer});
        if (phase==='record' && command===16) {
          if (pendingMovie || !sync || !request.parameter) throw Error('Unexpected movie start request');
          pendingMovie=Buffer.from(lab.sim.read(request.parameter,64));
        }
      }
      return record(request);
    };
  }

  if (modeTrace) {
    if (!menuMode && control!=='caduceus-card') throw Error('Use the pinned Caduceus build for mode tracing');
    for (const [pc,site] of [[0x604ad64b,'geometry'],[0x6053c32d,'rateSum'],
        [0x60501d7c,'geometryScale'],[0x604b0b75,'geometryFrom499'],
        [0x604b7217,'geometryFrom416'],[0x604b76a4,'geometryFromArray'],
        [0x604c6ff8,'geometryFixedA'],[0x604c81c6,'geometryFixedB'],
        [0x6053c36d,'rateRequest'],[0x6053c378,'rateLookup'],
        [0x6053e6d8,'encoderPair'],[0x603126d2,'sensorSelector'],
        [0x6056e4a5,'sensorCaptureConfig'],[0x605647ad,'sensorCaptureTransfer'],
        [0x6057b477,'sensorExpInput'],[0x6057f8c9,'sensorPrimaryFlag'],
        [0x60182184,'sensorSequenceRequest'],[0x601ba26e,'sensorProfileSelect'],
        ...(probe ? [[0x60f4d952,'filmSwitch'],[0x619a968f,'profileLoad'],[0x60f6df64,'curveLoad'],
          // Native development sequence documented in livetone.s and editor.s (tone).
          [0x603c8044,'noiseStore'],[0x603c8050,'noiseRange'],
          [0x603c808f,'noiseDispatch'],[0x603c8096,'noiseReturn'],
          [0x603e767f,'captureSharpness'],[0x618e4a8f,'developSharpness'],
          [0x60495440,'developmentGate'],
          [0x60513d28,'sharpnessGain'],[0x60513115,'developmentDispatch'],[0x607187cf,'profileProperty'],
          [0x605147a2,'matrixBuilder'],[0x60514290,'matrixMultiply'],[0x605144ef,'matrixScale'],
          [0x60702f9c,'formatPrepare'],[0x604594b2,'formatSelect'],[0x60703241,'formatStore'],
          [0x60702964,'formatCaller'],[0x6070c981,'formatLookup'],[0x6070c652,'formatBuild'],
          [0x603eaaf2,'alternateBuild'],[0x6070c74e,'formatFlag'],
          [0x603cf8f8,'rangeTest'],[0x605a98ab,'rangeProperties'],[0x6059acc9,'rangeTransfer'],
          [0x60458784,'jobInput'],[0x604847ec,'jobCache'],
          [0x60488a23,'rangeSetup'],[0x60488a95,'rangeStored'],
          [0x6046c084,'rangeKey'],[0x6046bd2f,'rangeKeyResult'],
          [0x605597f3,'gammaKeyResult'],[0x605176fb,'gammaSelectResult'],
          [0x604a6787,'gammaKey'],[0x605163f8,'gammaSelect'],[0x60516ad9,'gammaStage'],[0x605169a4,'gammaCopy'],[0x60518db2,'lumaBuilder'],
          [0x60518573,'colorStage'],[0x605197d7,'afterLuma'],[0x60518fa4,'toneNext'],
          [0x607187ca,'liveView'],[0x60f4e961,'liveEffects'],[0x60f70174,'photoGate']] : [])]) {
      if (lab.hooks.has(pc)) throw Error('Existing emulator hook at '+site);
      lab.observe(pc-0x60021020+0x50000000,(_,r)=>{
        const sample={phase,site,caller:r.mdr.toString(16)};
        if (site==='captureSharpness' || site==='developSharpness' || site==='profileProperty')
          sample.property=r.d0&0xffff;
        if (site==='noiseStore') sample.value=(r.d0<<16)>>16;
        if (site==='noiseRange') {
          const fields=Buffer.from(lab.sim.read(r.a1,6));
          sample.fields=[0,2,4].map(o=>fields.readInt16LE(o));
        }
        if (site==='noiseDispatch') {
          pendingNoise={cursor:ca.take.requests.length,parameter:r.a0>>>0};
          sample.destination=r.d0&65535;
          sample.command=r.d1>>>0;
          const payload=Buffer.from(lab.sim.read(r.a0+52,6));
          sample.fields=[0,2,4].map(o=>payload.readInt16LE(o));
        }
        if (site==='noiseReturn') {
          sample.result=r.d0&65535;
          if (pendingNoise) {
            const {cursor,parameter}=pendingNoise;
            sample.requests=ca.take.requests.slice(cursor)
              .filter(q=>q.dir==='out' && q.parameter===parameter)
              .map(({task,name,queue,command,sync,via,answer})=>({task,name,queue,command,sync,via,answer}));
            pendingNoise=undefined;
          }
        }
        if (site.startsWith('geometry') && site!=='geometryScale') sample.index=r.d0&255;
        if (site==='formatSelect') sample.inputs=Array.from(lab.sim.read(r.a0,14));
        if (site==='formatStore') sample.format=r.d0&255;
        if (site==='formatLookup' || site==='formatBuild' || site==='alternateBuild') sample.format=r.d0&255;
        if (site==='rangeProperties') sample.group=Array.from(lab.sim.read(r.a0+137,2));
        if (site==='rangeTransfer') sample.group=Array.from(lab.sim.read(r.a2+33,2));
        if (site==='jobInput' || site==='jobCache') sample.group=Array.from(lab.sim.read(r.a0+384,3));
        if (site==='rangeSetup') sample.group=Array.from(lab.sim.read(r.a0+384,3));
        if (site==='rangeStored') sample.range=lab.sim.read(r.d2+914,1)[0];
        if (site==='rangeKey') {
          sample.force=r.d0&255;
          sample.mode=lab.sim.read(r.a0+386,1)[0];
          sample.range=lab.sim.read(r.a0+914,1)[0];
        }
        if (site==='rangeKeyResult') sample.key=lab.sim.u32(r.a2+8);
        if (site==='gammaKeyResult') sample.key=lab.sim.u32(r.sp+48);
        if (site==='gammaSelectResult') sample.objects=[12,16,20].map(x=>lab.sim.u32(r.sp+x));
        if (site==='gammaKey') sample.fields=Array.from(lab.sim.read(r.a1,8));
        if (site==='developmentGate') {
          const descriptor=lab.sim.u32(r.a0+20), request=lab.sim.u32(r.a0+4);
          sample.descriptorFormat=Buffer.from(lab.sim.read(descriptor+16,2)).readUInt16LE();
          sample.requestFormat=Buffer.from(lab.sim.read(request+36,2)).readUInt16LE();
        }
        if (site==='gammaSelect' || site==='developmentDispatch') {
          const request=site==='gammaSelect' ? r.a0 : lab.sim.u32(r.a0+4);
          sample.fields=Array.from(lab.sim.read(request+8,8));
          sample.requestType=lab.sim.read(request+16,1)[0];
          sample.requestFormat=Buffer.from(lab.sim.read(request+36,2)).readUInt16LE();
        }
        if (site==='sensorSelector') sample.selector=r.d2&255;
        if (site==='sensorExpInput') {
          const controls=Buffer.from(lab.sim.read(r.a0,16));
          sample.mode=controls.readUInt32LE();
          sample.rates=[controls.readUInt16LE(12),controls.readUInt16LE(14)];
        }
        if (site==='sensorPrimaryFlag') sample.value=r.d0&255;
        if (site==='sensorSequenceRequest') sample.kind=r.d0&255;
        if (site==='encoderPair') sample.bps=lab.sim.u32(r.a3);
        if (site==='rateRequest') sample.fields=Array.from(lab.sim.read(r.a0,16));
        if (site==='rateLookup') sample.value=r.d0&65535;
        if (site==='rateSum') sample.d3=r.d3>>>0;
        if (site==='colorStage') {
          const req=lab.sim.u32(r.a0+4);
          sample.key=lab.sim.u32(req+8)>>>16;
        }
        if (site==='afterLuma') {
          const output=lab.sim.u32((r.d3+12)>>>0);
          const lut=output && lab.sim.u32((output+3828)>>>0);
          if (lut) sample.lumaDigest=hash(Buffer.from(lab.sim.read(lut,512)));
        }
        const key=JSON.stringify(sample);
        const old=modeTrace.find(row=>row.key===key);
        if (old) old.hits++;
        else modeTrace.push({key,hits:1});
      },'obs-cine-'+site);
    }
  }
  idle(1000);
  phase='movie';
  pl.run_input({type:'switch',id:'still_movie',value:1});
  ca.pump(); idle(1500);
  let groupBefore, codecMenu, pictureModeMenu;
  if (cfg.cameraCodec!==undefined) {
    if (!modeTrace || (!probe && control!=='caduceus-card') || ![0,1].includes(cfg.cameraCodec))
      throw Error('Camera codec probe requires a traced Caduceus control');
    phase='configure';
    if (cfg.codecMenu) {
      ({codecMenu,pictureModeMenu}=movieCodecMenu(s,idle,cfg.cameraCodec===1?[1,0,1]:[1,0],
        cfg.retainRange==='standard'));
      console.log('Video Codec menu',codecMenu);
    } else s.set(2131,cfg.cameraCodec);
    idle(1200);
    const settings=[2131,1361,1288].map(id=>s.get(id));
    if (settings[0]!==cfg.cameraCodec) throw Error('Camera codec rejected');
    writeFileSync(join(output,'settings.json'),JSON.stringify(settings));
    if (cfg.standardGroup) {
      groupBefore=settings;
      s.set_group(1361,[0,254]);
      ca.pump(); idle(1200);
      if (s.get(2131)!==1 || s.get(1361)!==0) throw Error('HEVC standard group rejected');
    }
    phase='configured';
  }
  const observations=[];
  let picker, packetScratch, rangeScratch, modeScratch, colorScratch;
  function observeSettings(stage,sweep=false) {
    if (!probe) return;
    const values=[2131,1361,1288,897,standard ? 898 : 901].map(id=>s.get(id));
    const profile=standard || stage==='configured'?undefined:readProfile(s,cfg.film);
    let movieFields, movieRequest;
    if (detailTrial || standard || cfg.standardGroup || cfg.colorRecords || cfg.movieQueueProbe || codecMenu) {
      // Read the same indexed properties as the MVR_MAIN packet builder.
      const read=(d0,d1)=>lab.call(0x50042360,{d0,d1,a0:0},null,[0xc0,12],20000).d0>>>0;
      const rangeRecords=sweep ? [0,1].map(selector=>{
        rangeScratch??=lab.alloc(new Uint8Array(164),4);
        const guard=Buffer.alloc(164,0xa5);
        guard.fill(0,8,156);
        lab.sim.write(rangeScratch,guard);
        const previous=phase;
        phase='isolated-'+previous+'-'+selector;
        lab.call(0x605a9019-0x60021020+0x50000000,{a0:rangeScratch+8,d0:selector},null,[0xf0,44],300000);
        phase=previous;
        const data=Buffer.from(lab.sim.read(rangeScratch,164));
        if (!data.subarray(0,8).equals(guard.subarray(0,8)) || !data.subarray(156).equals(guard.subarray(156)))
          throw Error('Range property guard');
        const fields=[72,76,137,138].map(offset=>data[8+offset]);
        console.log('range fields',fields);
        return fields;
      }) : undefined;
      const bank=read(0xf021,0)&255;
      const rangeGroup=sweep ? [read(37729,0)&255,read(7489,0)&255] : undefined;
      movieFields={bank,rangeGroup,rangeRecords,selector:read(0xf031,bank)&255,format:read(0xf041,bank)&255,
        mode:read(0xf061,bank)&65535};
      if (cfg.movieQueueProbe) movieFields.captureOverride=[0,1,6].map(index=>read(62490,index)&65535);
      // Isolated call beside REC with a guarded output. Use the actual
      // recorder request when available and zeroed input for older probes.
      packetScratch??=lab.alloc(new Uint8Array(240),4);
      const input=Buffer.alloc(240);
      if (stage==='started' && pendingMovie) pendingMovie.copy(input);
      input.fill(0x55,64,68);
      input.fill(0x55,236);
      lab.sim.write(packetScratch,input);
      lab.call(0x504664f6,{a0:packetScratch,a1:packetScratch+68},null,[0xf0,36],200000);
      const result=Buffer.from(lab.sim.read(packetScratch,240));
      if (!input.subarray(0,68).equals(result.subarray(0,68)) ||
          !input.subarray(236).equals(result.subarray(236))) throw Error('Movie packer guard');
      const data=result.subarray(68,236);
      if (data[0]!==movieFields.selector || data[4]!==movieFields.format ||
          data[45]!==bank || data.readUInt16LE(6)!==movieFields.mode ||
          data.readUInt16LE(8)!==(read(0x6c22,bank)&65535)) throw Error('Movie property disagreement');
      movieFields.header=Array.from(data.subarray(0,56));
      if (stage==='started' && cfg.movieQueueProbe) {
        if (!pendingMovie) throw Error('Missing movie start request');
        if (!data.subarray(160,166).equals(pendingMovie.subarray(52,58)))
          throw Error('Movie packer changed the signed settings');
        movieRequest={source:Array.from(pendingMovie),packet:Array.from(data)};
      }
    }
    const row={stage,values,profile,movieFields,movieRequest,ns:now()};
    row.formatRoute=lab.sim.read(0x62a6a0f5,1)[0];
    row.eventAdmission=lab.sim.read(0x62a6a008,1)[0];
    modeScratch??=lab.alloc(new Uint8Array(8),4);
    lab.call(0x60471cc9-0x60021020+0x50000000,{a0:modeScratch},null,[0x20,8],20000);
    row.jobMode={source:lab.sim.read(0xa32e7f9c,1)[0],mode:lab.sim.read(modeScratch,1)[0]};
    if (cfg.colorRecords && profile) {
      if (row.jobMode.mode!==11 || movieFields.header[10]!==11 || movieFields.header[14]!==0)
        throw Error('Color record probe requires standard-range COLOR');
      colorScratch??=lab.alloc(new Uint8Array(colorScratchBytes),4);
      const previous=phase;
      phase='isolated-color-'+stage;
      try {
        const records=colorRecords(lab,colorScratch,row.jobMode.mode,profile.sat);
        checkColorSaturation(lab,records,profile.sat);
        const hue=[],light=[];
        for (const [record,slot] of colorSlots.entries()) {
          hue[slot]=records.readInt16LE(record*24+18);
          light[slot]=records.readInt16LE(record*24+22);
        }
        row.colorRecords={digest:hash(records),hue,light};
      } finally {
        phase=previous;
      }
    }
    // Isolated gate query with candidate kinds and selector 1, outside REC dispatch.
    row.formatGate=[10,11].map(d0=>lab.call(0x604595d0-0x60021020+0x50000000,
      {d0,d1:1},null,[0xe0,36],20000).d0);
    // Route 1 initial request, inspected only at fixed RAM addresses.
    row.formatDispatch={handler:lab.sim.u32(0x62a6a634),callback:lab.sim.u32(0x62a6a538),
      events:lab.sim.u32(0x62a6a5ac),kind:lab.sim.u32(0x62a699e0),rate:lab.sim.u32(0x62a699f0)&65535,
      occupied:Array.from({length:6},(_,i)=>!!lab.sim.u32(0x62a6a680+400*i+392))};
    row.formatInputs={flagRate:lab.sim.u32(0x62a6a0f4)>>>16,
      alternatives:[0,2].map(i=>Buffer.from(lab.sim.read(0x62a6a230+i,2)).readUInt16LE())};
    if (sweep) return row;
    observations.push(row);
    writeFileSync(join(output,'pipeline.json'),JSON.stringify({mainHash:boot.mainHash,noiseTrial:cfg.noiseTrial,
      sharpnessTrial:cfg.sharpnessTrial,source,wide,available,loop:!!cfg.loop,standard,picker,groupBefore,codecMenu,pictureModeMenu,retainRange:!!cfg.retainRange,
      rangePatch:cfg.retainRange==='standard'?'standard':undefined,
      hostGrade:cfg.model===true,colorRecordProbe:cfg.colorRecords===true,observations},null,2));
    console.log(stage,values);
  }
  observeSettings('configured');
  if (standard) {
    phase='standard';
    s.switch_input('creative_dial',2);
    ca.pump(); idle(1500);
    if (cfg.gammaSweep) {
      const sweep=[];
      for (const [member,expected,index] of [[254,253,1],[255,254,2],[253,255,3],[252,252,4],[251,251,5],[0,0,0]]) {
        if (!cfg.cameraCodec && member===253) continue; // HLG disabled in AVC
        phase='range'+member;
        s.set_group(1361,member?[1,member]:[0,254]);
        ca.pump(); idle(900);
        for (let pass=0;pass<2;pass++) {
          s.switch_input('creative_dial',1); ca.pump(); idle(850);
          s.switch_input('creative_dial',2); ca.pump(); idle(850);
          if (pass===0) {
            s.key('s1','down'); ca.pump(); idle(250);
            s.key('s1','up'); ca.pump(); idle(900);
          }
        }
        const row=observeSettings(phase,true);
        const header=row.movieFields.header;
        if (row.values[1]!==expected || header[10]!==2 || header[14]!==index || header[44]!==cfg.cameraCodec)
          throw Error('Unexpected range sweep result at '+phase);
        sweep.push(row);
      }
      writeFileSync(join(output,'sweep.json'),JSON.stringify(sweep,null,2));
      phase='standard';
    }
    if (cfg.standardStep) {
      const click=key=>{
        s.key(key,'down'); ca.pump(); idle(150);
        s.key(key,'up'); ca.pump(); idle(800);
      };
      const initial=s.get(898);
      click('s1'); click('ok'); click('ok');
      const state=lab.state_names.get(lab.state());
      console.log('standard picker',state);
      if (!state?.includes('PICTUREMODE')) throw Error('No picture mode picker');
      click(cfg.standardStep);
      ffStill('standard-picker',screen().yuv);
      click('ok'); click('s1');
      picker={state,initial,step:cfg.standardStep};
    }
  }
  const selection = menuMode && pickFilm(s,idle,cfg.film,boot.names,()=>ffStill('picker',screen().yuv),cfg.recall);
  const menu = selection?.evidence;
  if (menu) console.log('Native selection',menu);
  observeSettings('selected');
  let grade = plan && await prepare(probe ? [[0,null]] : menu ? [[0,menu.name]] : (options ? cfg.schedule : cfg),count,web);
  if (probe && cfg.model) {
    grade=profileRenderer(await lookLab(web || fileURLToPath(new URL('../../webapp/src/',import.meta.url))),
      observations.at(-1).profile);
  }
  let requested = 0, index = -1, rows;
  // Hold a sample across to_boundary() and any intervening histogram reads.
  const step = () => requested;
  s.scene_step = () => ({step:step(), t:now()/1e9});
  s.scene_render = () => {
    const i = step();
    if (index !== i) {
      let buf = Buffer.alloc(size);
      if (readSync(fd,buf,0,size,(i%available)*size)!==size) throw Error('Short frame');
      if (grade) {
        graded = grade(i,wide ? new Uint16Array(buf.buffer,buf.byteOffset,buf.length/2) : buf);
        buf = displayFrame(graded.data,wide);
      }
      rows = Array.from({length:h},(_,y)=>buf.subarray(y*w*2,(y+1)*w*2));
      index = i;
      s.scene.frame_no++;
    }
    return [w,h,rows];
  };
  s.scene_input({liveview:true});
  const log = [], movie = join(tmp,'preview.yuv');
  const counter = [];

  function ffStill(label,yuv) {
    const file = join(tmp,label+'.yuv');
    writeFileSync(file,yuv);
    ff('-f','rawvideo','-pix_fmt','yuv444p','-s','900x600','-i',file,
       '-frames:v','1',join(output,label+'.png'));
  }
  function screen() {
    const [width,height,raw] = s.frame('boundary',true);
    const n = width*height, yuv = Buffer.alloc(n*3);
    for (let i=0;i<n;i++) {
      yuv[i]=raw[i*4]; yuv[n+i]=raw[i*4+1]; yuv[2*n+i]=raw[i*4+2];
    }
    if (width!==900 || height!==600) throw Error('Expected E147 TFT');
    return {width,height,yuv};
  }
  function capture(label) {
    const {width,height,yuv}=screen();
    const box = createHash('sha256');
    for (let y=4;y<36;y++) box.update(yuv.subarray(y*width+120,y*width+280));
    counter.push(box.digest('hex'));
    if (label.startsWith('frame')) writeFileSync(movie,yuv,{flag:'a'});
    else ffStill(label,yuv);
    log.push({label,width,height,ns:now(),index,film:graded?.name,center:probe?centerDigest(yuv,hash):undefined,
      input:probe?hash(graded.data):undefined,hash:hash(yuv)});
    if (log.length<=2) console.log(log.at(-1));
  }
  capture('before');
  const dialEvents=[];
  if (boot) {
    // observe() takes flash notation. Neither observer replaces a movie callback.
    for (const [pc,stage] of [[0x6109355f,'compare'],[0x6109356b,'set897']]) {
      lab.observe(pc-0x60021020+0x50000000,(_,r)=>{
        dialEvents.push({stage,ns:now(),d0:r.d0,d2:r.d2});
      },'obs-creative-dial-'+stage);
    }
  }
  let stopping=null, mapping=null;
  if (targeted) {
    // dm_turn returns the resolved mode in d0. Only keep the current position.
    lab.observe(0x60f5d4c4-0x60021020+0x50000000,(_,r)=>{
      const position=[4,3,1,0][r.d2], family=[900,899,901,988][r.d0];
      mapping=position===s.cdial_index && family ? {position,family} : null;
      dialEvents.push({stage:'mapped',ns:now(),position,family,choice:r.d1});
    },'obs-dm-turn-return');
  }
  if (targeted || standardEqual) {
    const branch=0x61093560;
    const bytes=Buffer.from(lab.sim.read(branch-1,3));
    if (bytes.toString('hex')!=='a8c802' || lab.hooks.has(branch))
      throw Error('Unexpected Creative Dial hook');
    lab.hook_rt(branch,(_,r)=>{
      // Family 898 is the center position and is absent from sx_set's remapping table.
      const skip=standardEqual ? r.d0===898 && r.d2===898 :
        skipDialWrite(stopping,ca.movframes,s.cdial_index,r.d0,r.d2);
      if (!skip) return lab.passthrough(r);
      dialEvents.push({stage:'skip897',ns:now(),position:s.cdial_index,d0:r.d0,d2:r.d2});
      lab.sim.set_registers({...r,pc:branch+0x16,fault:0});
    },'OM-Cine dial equality');
  }
  const cursor=ca.take.requests.length;
  phase='record';
  rec(); idle(400);
  if (!ca.movframes || ca.movframes.stopped!==null) throw Error('REC did not start');
  const recording=ca.movframes;
  observeSettings('started');
  if (menu) menu.atStart=selection.check();
  if (grade) {
    const {cardImage} = await load('src/lab/sdcard.mjs');
    recorder = await startRecorder(load,cardImage(s.storage.card),output,fps,codec,1,wide);
  }
  const start = now();
  for (let i=0;i<count;i++) {
    until(start+Math.ceil(i*1e9/fps));
    requested = i;
    if (i%15===0) console.log('record',i,now(),ca.movframes_writes,lab.state_names.get(lab.state()));
    capture('frame'+i);
    if (index !== i) throw Error('Frame was not consumed: '+i);
    if (recorder) await recorder.write(graded.data,i,now());
  }
  observeSettings('lastFrame');
  if (menu) menu.atEnd=selection.check();
  // E147 can ignore a second REC during startup. Hold the last preview
  // for short inputs without duplicating any frames in the host movie.
  until(recording.t0+3500e6);
  phase='stop';
  stopping={take:recording,position:s.cdial_index,mapping};
  try { rec(); } finally { stopping=null; }
  for (let i=0;recording.stopped===null && i<20;i++) idle(100);
  if (recording.stopped===null || !ca.movframes_writes) throw Error('REC stop not confirmed');
  console.log('stop',recording,ca.movframes,ca.movframes_writes);
  const card = await recorder?.finish(now());
  idle(2000); capture('after');
  observeSettings('standby');
  if (targeted && menu) menu.afterStop=selection.check();
  const {width,height} = log[0];
  const {t0, stopped} = recording;
  const movieCommands=mark=>ca.take.requests.slice(mark)
    .filter(q=>q.dir==='in' && q.task==='TAKE_FUNC' && [30,31].includes(q.command))
    .map(q=>q.command);
  const commands=movieCommands(cursor);
  console.log('TAKE_FUNC movie commands',commands);
  const restarted = ca.movframes!==recording ? ca.movframes : null;
  if (restarted) console.warn('Unexpected new recording after stop',restarted.t0);
  if (log.slice(1,-1).some(f => f.ns < t0 || f.ns >= stopped)) throw Error('Outside REC');
  if (new Set(counter.slice(1,-1)).size < 2 && count >= 30) throw Error('Counter unchanged');
  ff('-f','rawvideo','-pix_fmt','yuv444p','-s',width+'x'+height,'-framerate',String(fps),'-i',movie,
     '-vf','scale=in_range=full:out_range=limited,format=yuv420p','-c:v','libx264','-crf','15',join(output,'display.mp4'));
  writeFileSync(join(output,'trace.json'),JSON.stringify({count,counter,card,menu,probe,recording,restarted,commands,control,dialControl:dial,dialEvents,log},null,2));
  if (cfg.repeatProbe) {
    const cycles=[];
    const mapped=cfg.repeatProbe==='mapped';
    if (mapped) {
      if (cfg.film!==1) throw Error('Mapped fixture starts on film 1');
      // Test-only return values at the two pinned settings reads in dm_mode and dm_turn.
      // Physical ART and COLOR both route to COLOR, with FILM6 and FILM1 respectively.
      for (const [pc,key,values] of [[0x60f5d56b,'d3',{1:3903,2:3903}],
                                     [0x60f5d4aa,'d2',{1:4016,2:4011}]]) {
        if (lab.hooks.has(pc)) throw Error('Dial fixture hook collision');
        lab.hook_rt(pc,(_,r)=>{
          const value=values[r[key]];
          if (value!==undefined) lab.sim.set_registers({...r,d0:value});
          lab.passthrough(r);
        },'OM-Cine simulated dial assignment');
      }
    }
    let previousDir=output;
    const movies=[card];
    for (const turns of (mapped ? [[3],[1]] : [[],[0,1]])) {
      const from=dialEvents.length, mark=ca.take.requests.length;
      for (const value of turns) {
        pl.run_input({type:'switch',id:'creative_dial',value});
        ca.pump(); idle(1500);
      }
      const prior=ca.movframes;
      rec(); idle(400);
      const take=ca.movframes;
      if (!take || take===prior || take.stopped!==null) throw Error('Repeat REC failed');
      const samples=[];
      const number=cycles.length+2;
      const dir=join(output,'take'+number);
      if (multi) {
        const film=menu.events.at(-1)-99;
        if (film!==(number===2 ? 6 : 1)) throw Error('Unexpected selected film');
        grade=await prepare([[0,boot.names[film-1]]],count,web);
        mkdirSync(dir);
        recorder=await startRecorder(load,new Uint8Array(readFileSync(join(previousDir,'movie.omsd'))),
          dir,fps,codec,number);
        const base=now();
        for (let i=0;i<count;i++) {
          until(base+Math.ceil(i*1e9/fps));
          requested=(number-1)*count+i;
          s.frame('boundary',true);
          if (index!==requested || ca.movframes!==take || take.stopped!==null ||
              menu.events.at(-1)!==film+99) throw Error('Invalid repeat frame');
          samples.push({ns:now(),source:index,film:graded.name});
          await recorder.write(graded.data,i,now());
        }
      }
      until(take.t0+3500e6);
      stopping={take,position:s.cdial_index,mapping};
      try { rec(); } finally { stopping=null; }
      let clip;
      if (multi) {
        if (take.stopped===null) throw Error('Missing repeat stop');
        const next=await recorder.finish(now());
        movies.push(next);
        const {cardFromImage}=await load('src/lab/sdcard.mjs');
        const {openVolume}=await load('refs/volume.mjs');
        const device=cardFromImage(new Uint8Array(readFileSync(join(dir,'movie.omsd'))));
        const volume=openVolume((lba,n)=>device.read(lba,n));
        for (const movie of movies) {
          const entry=volume.find(movie.path);
          if (!entry || hash(volume.data(entry))!==movie.sha256) throw Error('Lost movie '+movie.path);
        }
        clip={samples,card:next};
        previousDir=dir;
      }
      idle(2000);
      const cycle={clip,turns,commands:movieCommands(mark),t0:take.t0,stopped:take.stopped,
        observed:now(),restarted:ca.movframes!==take,events:dialEvents.slice(from)};
      console.log('Cycle',cycle);
      if (mapped) {
        cycle.fixture='art-color';
        cycle.filmValue=menu.events.at(-1);
        console.log('Mapped film',cycle.filmValue);
      } else cycle.slots=selection.check();
      cycles.push(cycle);
      writeFileSync(join(output,'cycles.json'),JSON.stringify(cycles,null,2));
      if (cycle.restarted || take.stopped===null) throw Error('Repeat stop failed');
    }
  }
  if (modeTrace) writeFileSync(join(output,'modes.json'),
    JSON.stringify(modeTrace.map(({key,hits})=>({...JSON.parse(key),hits})),null,2));
  if (cfg.movieQueueProbe) writeFileSync(join(output,'movie-requests.json'),JSON.stringify(movieQueue,null,2));
  console.log('Done',count,ca.movframes);
} finally {
  recorder?.abort();
  if (fd!==undefined) closeSync(fd);
  rmSync(tmp,{recursive:true,force:true});
  if (pl?.session) pl.close_session();
}
