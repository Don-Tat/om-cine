import {readFileSync, writeFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {lookLab} from './looklab.mjs';

export async function prepare(schedule, count, web) {
  if (!Array.isArray(schedule)) throw Error('Expected an array of [frame, film] changes');
  const lab = await lookLab(web || fileURLToPath(new URL('../../webapp/src/',import.meta.url)));
  let previous = -1;
  const changes = schedule.map(pair => {
    if (!Array.isArray(pair) || pair.length !== 2) throw Error('Invalid change');
    const [at,name] = pair;
    if (!Number.isInteger(at) || at <= previous || at >= count) throw Error('Frame outside take or out of order');
    previous = at;
    if (name === null) return {at,name};
    const film = typeof name === 'string' && lab.filmByName(name);
    if (!film) throw Error('Unknown film: '+name);
    return {at,name,look:lab.filmLook(film)};
  });
  return (index, data) => {
    const change = changes.findLast(c => c.at <= index);
    if (!change?.look) return {name:null,data};
    const dst = {width:640,height:360,data:new Uint8ClampedArray(data.length)};
    lab.renderLook({...dst,data},dst,change.look,{camera:'om3',advice:true});
    return {name:change.name,data:Buffer.from(dst.data.buffer)};
  };
}

export function displayFrame(data) {
  return execFileSync('ffmpeg',['-v','error','-f','rawvideo','-pix_fmt','rgba','-s','640x360',
    '-i','-','-vf','scale=1620:912:out_range=full:out_color_matrix=bt601,pad=1620:1080:0:84',
    '-pix_fmt','yuyv422','-f','rawvideo','-'],{input:data,maxBuffer:4000000});
}

export async function saveCard(load, snapshot, output, raw, fps) {
  const {cardImage,cardFromImage} = await load('src/lab/sdcard.mjs');
  const {cardPut} = await load('src/lab/cardfs.mjs');
  const {openVolume} = await load('refs/volume.mjs');
  const file = join(output,'clean.mp4'), path = 'DCIM/100OMCIN/OC000001.MP4';
  execFileSync('ffmpeg',['-nostdin','-v','error','-n','-f','rawvideo','-pix_fmt','rgba',
    '-s','640x360','-framerate',String(fps),'-i',raw,'-pix_fmt','yuv420p','-c:v','libx264',
    '-crf','15','-movflags','+faststart',file]);
  const bytes = readFileSync(file);
  const card = cardFromImage(snapshot);
  const volume = device => openVolume((lba,n)=>device.read(lba,n));
  if (volume(card).find(path)) throw Error('Movie already exists');
  cardPut(card,[{path,bytes}]);
  const image = join(output,'movie.omsd');
  writeFileSync(image,cardImage(card),{flag:'wx'});
  const restored = volume(cardFromImage(new Uint8Array(readFileSync(image))));
  const entry = restored.find(path);
  if (!entry || !bytes.equals(restored.data(entry))) throw Error('Virtual card readback failed');
  return {path,bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')};
}
