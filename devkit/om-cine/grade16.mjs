// Stream packed RGBA64LE between two color-managed FFmpeg conversions.
import {readFileSync} from 'node:fs';
import {endianness} from 'node:os';
import {once} from 'node:events';
import {fileURLToPath} from 'node:url';
import {lookLab} from './looklab.mjs';
import {profileRenderer} from './pipeline.mjs';

const [file,w,h]=process.argv.slice(2);
const width=Number(w), height=Number(h);
if (endianness()!=='LE' || ![width,height].every(x=>Number.isInteger(x) && x>0 && x<=8192))
  throw Error('Expected a little-endian host and frame dimensions');
const {observations}=JSON.parse(readFileSync(file,'utf8'));
const selected=observations.find(x=>x.stage==='selected');
if (!selected?.profile || selected.values[3]!==901) throw Error('Need a selected COLOR film profile');
const lab=await lookLab(fileURLToPath(new URL('../../webapp/src/',import.meta.url)));
const render=profileRenderer(lab,selected.profile,width,height);
const pixels=new Uint16Array(width*height*4);
const frame=Buffer.from(pixels.buffer);
let offset=0, count=0;
for await (const chunk of process.stdin) {
  for (let start=0;start<chunk.length;) {
    const n=chunk.copy(frame,offset,start);
    offset+=n;
    start+=n;
    if (offset===frame.length) {
      if (!process.stdout.write(render(count++,pixels).data)) await once(process.stdout,'drain');
      offset=0;
    }
  }
}
if (!count || offset) throw Error('Empty or truncated RGBA64 stream');
