import assert from 'node:assert/strict';

// E147 1.1 signed Q8 multiply followed by row normalization to Q7.
export function compose(left,right) {
  return left.map((_,i)=>{
    const r=i-i%3,c=i%3;
    return (left[r]*right[c]+left[r+1]*right[c+3]+left[r+2]*right[c+6])>>8;
  });
}

export function normalize(matrix) {
  const out=[];
  for (let r=0;r<3;r++) {
    const row=matrix.slice(3*r,3*r+3);
    const sum=row.reduce((a,b)=>a+b,0)||1;
    const scaled=row.map(x=>Math.max(-511,Math.min(511,Math.trunc(128*x/sum)))||0);
    scaled[r]=128-scaled[(r+1)%3]-scaled[(r+2)%3];
    out.push(...scaled);
  }
  return out;
}

// Record order alternates by ring, while the settings follow the UI wheel.
export const colorSlots=[0,2,4,6,8,10,1,3,5,7,9,11];
export const colorScratchBytes=12288;

export function colorRecords(lab,scratch,key,saturation=Array(12).fill(0)) {
  assert.equal(saturation.length,12);
  assert.ok(saturation.every(v=>Number.isInteger(v) && Math.abs(v)<=5));
  const request=scratch+256, output=scratch+4096;
  const job=Buffer.alloc(colorScratchBytes);
  job.writeUInt32LE(request,4);
  job.writeUInt32LE(output,12);
  job.writeUInt32LE(key,48);
  job.writeUInt32LE(0x4134063e,60);
  job.writeUInt16LE(key,256+10);
  job.writeUInt16LE(4096,256+14);
  job.writeUInt16LE(2048,256+36);
  saturation.forEach((value,i)=>job.writeInt8(value,256+1739+i));
  job.fill(0xa5,4096+832,4096+836);
  lab.sim.write(scratch,job);
  lab.call(0x504f7553,{a0:scratch},null,[0xf0,28],20000);
  assert.equal(lab.sim.u32(output+832),0xa5a5a5a5);
  assert.ok(lab.sim.u32(output+4344)!==0);
  return Buffer.from(lab.sim.read(output+836,288));
}

function halfword(lab,address) {
  return Buffer.from(lab.sim.read(address,2)).readInt16LE();
}

// Compare the stock calculation against the captured records. The table
// references read the caller's verified local firmware image in place.
export function checkColorSaturation(lab,records,saturation) {
  for (const [record,slot] of colorSlots.entries()) {
    const base=0x606ba608+28*record;
    const level=saturation[slot];
    const step=lab.sim.u32(0x606d413c+4*record)+(level<0 ? 2 : 0);
    const gain=halfword(lab,base+14);
    assert.equal(records.readInt16LE(24*record+20),Math.trunc(level*((halfword(lab,step)*gain)>>8)/5));
  }
}
