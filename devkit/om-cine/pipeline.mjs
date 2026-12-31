// Emulator-only reproduction of the historical PR 51 range rule, on a private copy.
export function retainRange(rom) {
  const copy=new Uint8Array(rom);
  const view=new DataView(copy.buffer);
  const offset=0x605d2450-0x60021020;
  const keys=[0,252,251,253,254,255];
  for (const [i,key] of keys.entries()) {
    const at=offset+i*4;
    if (view.getUint16(at,true)!==key || view.getUint16(at+2,true)!==(key===255?255:254))
      throw Error('Unexpected E147 range table');
    view.setUint16(at+2,key,true);
  }
  return copy;
}

export function centerDigest(yuv,hash) {
  const region=Buffer.alloc(3*160*100);
  for(let c=0;c<3;c++) for(let y=0;y<100;y++) {
    const off=c*900*600+(250+y)*900+370;
    yuv.copy(region,(c*100+y)*160,off,off+160);
  }
  return hash(region);
}

// P+32+64*k holds the active slot. pf_ids in editor.s defines the camera settings.
export function readProfile(s,number) {
  const k=Math.floor((number-1)/5);
  const offset=Buffer.from(s.lab.sim.read(0x62b4dd16,2)).readUInt16LE();
  if (!offset || offset>=0xae81 || (offset-1)%4 || k<0 || k>3) throw Error('Invalid film session');
  const base=0xa2852000+offset-1;
  const slot=Buffer.from(s.lab.sim.read(base+32+64*k,64));
  const sectors=at=>Array.from({length:12},(_,i)=>slot.readInt8(at+i));
  const get=id=>(s.get(id)<<24)>>24;
  return {hue:sectors(0),light:sectors(12),sat:Array.from({length:12},(_,i)=>get(928+12*k+i)),
    contrast:get(908+k),sharpness:get(904+k),shading:get(912+k),
    tone:{shadows:get(978+3*k),midtones:get(977+3*k),highlights:get(976+3*k),
      blacks:slot.readInt8(47),whites:slot.readInt8(48)}};
}

export function profileRenderer(lab,profile) {
  const inRange=(v,n)=>Number.isInteger(v) && Math.abs(v)<=n;
  if (![profile.hue,profile.light,profile.sat].every(a=>a.length===12 && a.every(v=>inRange(v,5))) ||
      !Object.values(profile.tone).every(v=>inRange(v,7)) || !inRange(profile.contrast,2))
    throw Error('Out-of-range firmware profile');
  const look=lab.blankLook('colour','Firmware settings');
  Object.assign(look,{hue:profile.hue,light:profile.light,sat:profile.sat,tone:profile.tone,
    advice:{contrast:profile.contrast},lens_correction:true});
  return (index,data)=>{
    const dst={width:640,height:360,data:new Uint8ClampedArray(data.length)};
    lab.renderLook({...dst,data},dst,look,{camera:'om3',advice:true});
    return {name:'firmware-model',data:Buffer.from(dst.data.buffer)};
  };
}
