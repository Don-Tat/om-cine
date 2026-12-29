// Emulator-only reproduction of the historical PR 51 range rule, on a private copy.
export function retainRange(rom,standardOnly=false) {
  const copy=new Uint8Array(rom);
  const view=new DataView(copy.buffer);
  const offset=0x605d2450-0x60021020;
  const keys=[0,252,251,253,254,255];
  for (const [i,key] of keys.entries()) {
    const at=offset+i*4;
    if (view.getUint16(at,true)!==key || view.getUint16(at+2,true)!==(key===255?255:254))
      throw Error('Unexpected E147 range table');
    if (!standardOnly || key===0) view.setUint16(at+2,key,true);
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
  // cv_lk in rgbcurves.inc addresses cv_ram + CV_LV + 26*k.
  const accessor=Buffer.from(s.lab.sim.read(0x60f6df55,15));
  if (accessor.toString('hex')!=='851af244fcdccce2f660f160df0000')
    throw Error('Unexpected E147 curve slot accessor');
  const curves=Buffer.from(s.lab.sim.read(accessor.readUInt32LE(6)+26*k,26));
  const points=start=>[0,2,3,4,5].map(i=>curves.readInt8(start+i));
  const rgb={r:points(0),g:points(6),b:points(12)};
  const mix=Array.from({length:6},(_,i)=>curves.readInt8(18+i));
  const sectors=at=>Array.from({length:12},(_,i)=>slot.readInt8(at+i));
  const get=id=>(s.get(id)<<24)>>24;
  return {rgb,mix,hue:sectors(0),light:sectors(12),sat:Array.from({length:12},(_,i)=>get(928+12*k+i)),
    // pf_bt copies the encoded strength bytes unchanged. Negative codes are half steps.
    splitCodes:[slot[55],slot.readInt8(56),slot[57],slot.readInt8(58)],balance:slot.readInt8(33),
    wb:(slot[25]&0x81)===1 ? {a_b:slot.readInt8(26),g_m:slot.readInt8(27)} : null,
    // pf_bt copies record +52 to slot +54. The stock slider is separate.
    stockSharpness:get(904+k),sharpness:slot.readInt8(54),noiseFilter:slot[51],
    contrast:get(908+k),shading:get(912+k),
    tone:{shadows:get(978+3*k),midtones:get(977+3*k),highlights:get(976+3*k),
      blacks:slot.readInt8(47),whites:slot.readInt8(48)}};
}

export function profileRenderer(lab,profile,width=640,height=360) {
  const {sharpness=0,shading=0,balance=0,splitCodes=[0,0,0,0]}=profile;
  const inRange=(v,n)=>Number.isInteger(v) && Math.abs(v)<=n;
  const {rgb,mix,wb}=profile;
  if (wb && (!inRange(wb.a_b,7) || !inRange(wb.g_m,7))) throw Error('Out-of-range WB shift');
  const valid=(a,n)=>Array.isArray(a) && a.length===n && a.every(v=>inRange(v,7));
  if ((rgb!==undefined && !['r','g','b'].every(c=>valid(rgb?.[c],5))) ||
      (mix!==undefined && !valid(mix,6))) throw Error('Out-of-range curve or mix');
  const [sh_color,shadow,hl_color,highlight]=splitCodes;
  const split={sh_color,sh:lab.splitFromCode(shadow),hl_color,hl:lab.splitFromCode(highlight)};
  if (!inRange(balance,5) || !inRange(shadow,5) || !inRange(highlight,5) || !lab.splitOk(split) ||
      !Number.isInteger(sharpness) || sharpness < -5 || sharpness > 2 || !inRange(shading,5) ||
      ![profile.hue,profile.light,profile.sat].every(a=>a.length===12 && a.every(v=>inRange(v,5))) ||
      !Object.values(profile.tone).every(v=>inRange(v,7)) || !inRange(profile.contrast,2))
    throw Error('Out-of-range firmware profile');
  const look=lab.blankLook('colour','Firmware settings');
  Object.assign(look,{wb:wb ?? null,rgb:rgb && Object.values(rgb).some(a=>a.some(Boolean)) ? rgb : undefined,
    mix:mix?.some(Boolean) ? mix : undefined,hue:profile.hue,light:profile.light,sat:profile.sat,tone:profile.tone,
    split:shadow || highlight ? split : undefined,tone_balance:balance,
    vignette:shading,advice:{contrast:profile.contrast,sharpness},lens_correction:true});
  return (index,data)=>{
    const Pixels=data instanceof Uint16Array ? Uint16Array : Uint8ClampedArray;
    const dst={width,height,data:new Pixels(data.length)};
    lab.renderLook({...dst,data},dst,look,{camera:'om3',advice:true});
    return {name:'firmware-model',data:Buffer.from(dst.data.buffer)};
  };
}
