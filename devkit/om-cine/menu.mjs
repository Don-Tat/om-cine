// Addresses are specific to the pinned CINE-002 baseline ELF.
import {readFileSync} from 'node:fs';
import {crc32} from 'node:zlib';
import {createHash} from 'node:crypto';

function checked(bytes, digest) {
  if (createHash('sha256').update(bytes).digest('hex')!==digest) throw Error('Unrecognized E147 build or film bank');
  return bytes;
}

const builds={
  baseline:'8a71292f8ca96150d1f775c2659caded5b52e801371b1b94d5459d9cfba65d71',
  'mac-arm64':'1c27255ce434192b3251a7310240fbc7ee71345dfe232befca201be4e9a73884',
  'movie-dial':'b44612439acc7936eb8978ab9f511d9720f6a50f99d8d667beffeb31d403b968',
  'movie-standard':'5b163e5cade012130066d95d9b586ce75daec83114431f7d205aebf56a84742b'
};

export async function menuBoot(load,noiseTrial,sharpnessTrial) {
  const build=process.env.OM_CINE_BUILD ?? 'baseline';
  if (!Object.hasOwn(builds,build)) throw Error('Unknown emulator build');
  const {expandImage}=await load('src/fw/expand.mjs');
  const {cardFromImage}=await load('src/lab/sdcard.mjs');
  const {openVolume}=await load('refs/volume.mjs');
  const {CA_TASK_ENTRIES}=await load('src/lab/camapp.mjs');
  const image=checked(readFileSync(process.env.OM_CINE_MAIN),builds[build]);
  const card=cardFromImage(new Uint8Array(readFileSync(process.env.OM_CINE_CARD)));
  const volume=openVolume((lba,n)=>card.read(lba,n));
  const {openCardFs,cardDevice}=await load('src/lab/cardfs.mjs');
  if (volume.find('OM3MOD/DEBUG.TXT')) openCardFs(cardDevice(card)).rm('OM3MOD/DEBUG.TXT');
  const bank=checked(Buffer.from(volume.data(volume.find('OM3MOD/LOOKS.BIN'))),
    'ee3f1bdef6083ffcfbf88e1c9617adbea10af0594d03424214baf5ed1cd70365');
  if (noiseTrial!==undefined || sharpnessTrial!==undefined) {
    // Only film 1 in the detached virtual card. Preserve its curve/film binding.
    const curves=checked(Buffer.from(volume.data(volume.find('OM3MOD/CURVES.BIN'))),
      '4c009f9c0e2f62f00bf5eb994b13c031ce34d3f2f2f7526d5d563ba8ac352291');
    if (noiseTrial!==undefined) {
      if (![3,4].includes(noiseTrial)) throw Error('Expected Noise Filter Off or High');
      bank[32+49]=noiseTrial;
    } else {
      if (![-5,2].includes(sharpnessTrial)) throw Error('Expected Sharp Off or +2');
      bank.writeInt8(sharpnessTrial,32+52);
    }
    bank.writeUInt32LE(crc32(bank.subarray(12)),8);
    curves.writeUInt32LE(crc32(bank.subarray(32,96)),32);
    curves.writeUInt32LE(crc32(curves.subarray(12)),8);
    const fs=openCardFs(cardDevice(card));
    for (const [path,bytes] of [['OM3MOD/LOOKS.BIN',bank],['OM3MOD/CURVES.BIN',curves]]) {
      fs.rm(path);
      fs.put(path,bytes);
    }
  }
  const names=Array.from({length:20},(_,i)=>bank.toString('ascii',1312+16*i,1328+16*i).split('\0')[0]);
  CA_TASK_ENTRIES.push(0x50f680b0); // lg_wk, same debug writer as the baseline test harness
  return {build,names,mainHash:builds[build],env:{rom:expandImage(new Uint8Array(image)),card:{open:()=>card,save:()=>{}}}};
}

export function selectedFilm(value,slots,names) {
  const index=value-100;
  if (!Number.isInteger(index) || index<0 || index>=20 || !names[index] ||
      slots[Math.floor(index/5)]!==index%5+1) throw Error('Menu and active film slot disagree');
  return names[index];
}

export function movieCodecMenu(s,idle,codecs,checkPictureModes) {
  const tap=key=>{
    s.key(key,'down'); s.camapp.pump(); idle(150);
    s.key(key,'up'); s.camapp.pump(); idle(800);
  };
  const values=()=>[2131,1361,1288].map(id=>s.get(id));
  const states=[values()];
  tap('menu');
  if (s.lab.state_names.get(s.lab.state())!=='SS_MENU/ID_ST_MENU')
    throw Error('Movie menu unavailable');
  // E147 TFT coordinates of the Movie tab. A fresh session opens page 1.
  s.touch('down',404,27); s.camapp.pump(); idle(150);
  s.touch('up',404,27); s.camapp.pump(); idle(800);
  tap('down'); tap('down');
  for (const codec of codecs) {
    const before=states.at(-1)[0];
    if (![0,1].includes(codec) || before===codec) throw Error('Expected a codec change');
    tap('ok'); tap(codec===1?'right':'left'); tap('ok');
    const observed=values();
    if (observed[0]!==codec || observed[2]!==states[0][2])
      throw Error('Unexpected Video Codec menu result');
    states.push(observed);
  }
  let pictureModeMenu;
  if (checkPictureModes) {
    // On the Movie tab, Right opens page 2 at its Picture Mode row.
    // Confirm HLG, OM-Log400, then Same as Camera in the two-row picker.
    tap('right');
    pictureModeMenu=[];
    for (const [range,keys] of [[255,['right','right','down']],[254,['left']],[0,['up','left']]]) {
      tap('ok');
      keys.forEach(tap);
      tap('ok');
      const observed=values();
      if (observed[0]!==1 || observed[1]!==range || observed[2]!==states[0][2])
        throw Error('Unexpected Movie Picture Mode menu result');
      pictureModeMenu.push(observed);
    }
  }
  tap('menu');
  if (s.lab.state_names.get(s.lab.state())!=='SS_COMMON/ID_ST_CA_REQ_DISP')
    throw Error('Video Codec menu did not return to standby');
  return {codecMenu:states,pictureModeMenu};
}

export function pickFilm(s,idle,number,names,savePicker,recall) {
  if (!Number.isInteger(number) || number<1 || number>20) throw Error('Expected film 1–20');
  const lab=s.lab, events=[];
  lab.observe(0x50f2c0e3,(_,r)=>{if (r.d0===901) events.push(r.d1);},'Caduceus fl_set');
  const click=k=>{s.key(k,'down');s.camapp.pump();idle(150);s.key(k,'up');s.camapp.pump();idle(800);};
  const slots=()=>{
    const offset=Buffer.from(lab.sim.read(0x62b4dd16,2)).readUInt16LE();
    if (!offset || offset>=0xae81 || (offset-1)%4) throw Error('Invalid Caduceus session');
    return [...lab.sim.read(0xa2852000+offset-1+712,4)];
  };
  click('s1');
  let state;
  if (recall) {
    const position=recall==='art' ? 3 : 1;
    for (const value of (position===1 ? [0,1] : [3])) {
      s.switch_input('creative_dial',value);
      s.camapp.pump(); idle(1500);
    }
    state='saved-'+recall;
  } else {
    click('ok'); click('ok');
    state=lab.state_names.get(lab.state());
    if (!state?.endsWith('/ID_ST_DIRECT_PICTUREMODE_ART')) throw Error('Movie picture-mode picker unavailable');
    for(let i=0;i<number+3;i++) click('right');
    savePicker();
    click('ok'); click('s1');
  }
  const value=events.at(-1);
  if (value!==99+number) throw Error('Unexpected film selection '+value);
  const confirmed=slots();
  const name=selectedFilm(value,confirmed,names);
  const evidence={state,number,value,name,confirmed,events};
  return {evidence,check(){
    const current=slots();
    if (selectedFilm(value,current,names)!==name || events.at(-1)!==value) throw Error('Selection changed');
    return current;
  }};
}

// E147 v1.1, editor.s .hook_dmg. Make an isolated emulator copy only.
export function dialControl(rom, policy) {
  const offset=0x6109355f-0x60021020;
  const stock=policy==='stock';
  if (!stock && policy!=='caduceus') throw Error('Unknown dial policy');
  const expected=stock ? 0x02 : 0x16;
  if (rom[offset]!==0xa8 || rom[offset+1]!==0xc8 || rom[offset+2]!==expected)
    throw Error('Unexpected Creative Dial branch');
  const copy=new Uint8Array(rom);
  copy[offset+2]=stock ? 0x16 : 0x02;
  return copy;
}

// Only the synchronous REC stop transaction may use the stock equal branch.
// Position 2 resolved to standard family 898 in both E147 codec probes.
export function skipDialWrite(stop, current, position, before, requested) {
  return !!stop && stop.take===current && Number.isFinite(current?.stopped) &&
    position===stop.position && Number.isInteger(position) &&
    Number.isInteger(requested) && [988,901,898,899,900][position]===requested &&
    before===(stop.mapping?.position===position ? stop.mapping.family : requested);
}
