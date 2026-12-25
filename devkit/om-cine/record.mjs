import {readFileSync, writeFileSync, renameSync} from 'node:fs';
import {execFileSync, spawn} from 'node:child_process';
import {createHash} from 'node:crypto';
import {setTimeout as delay} from 'node:timers/promises';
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

export function displayFrame(data,wide=false) {
  return execFileSync('ffmpeg',['-v','error','-f','rawvideo','-pix_fmt',wide?'rgba64le':'rgba','-s','640x360',
    '-i','-','-vf','scale=1620:912:out_range=full:out_color_matrix=bt601,pad=1620:1080:0:84',
    '-pix_fmt','yuyv422','-f','rawvideo','-'],{input:data,maxBuffer:4000000});
}

// FFmpeg emits ordinary 32-bit MP4 box lengths here. Ignore an incomplete tail.
export function mediaEnd(bytes) {
  let end = 0;
  for (let pos=0; pos+8<=bytes.length;) {
    const size = bytes.readUInt32BE(pos);
    if (size<8) throw Error('Unexpected MP4 box size');
    if (pos+size>bytes.length) break;
    if (bytes.toString('ascii',pos+4,pos+8)==='mdat') end=pos+size;
    pos+=size;
  }
  return end;
}

export async function startRecorder(load, snapshot, output, fps, codec='h264', number=1, wide=false) {
  if (!['h264','hevc'].includes(codec)) throw Error('Expected h264 or hevc');
  const encoder = codec==='hevc'
    ? ['-pix_fmt','yuv420p10le','-c:v','libx265','-preset','ultrafast','-tag:v','hvc1',
       '-x265-params','pools=none:frame-threads=1:log-level=error:open-gop=0:rc-lookahead=0:bframes=0']
    : ['-pix_fmt','yuv420p','-c:v','libx264'];
  const {cardImage,cardFromImage} = await load('src/lab/sdcard.mjs');
  const {cardPut} = await load('src/lab/cardfs.mjs');
  const {openVolume} = await load('refs/volume.mjs');
  const card = cardFromImage(snapshot);
  const volume = device => openVolume((lba,n)=>device.read(lba,n));
  if (!Number.isInteger(number) || number<1 || number>999999) throw Error('Invalid movie number');
  const path = 'DCIM/100OMCIN/OC'+String(number).padStart(6,'0')+'.MP4';
  if (volume(card).find(path)) throw Error('Movie already exists');
  const image = join(output,'movie.omsd'), file = join(output,'clean.mp4');
  const checkpoints = [];
  let saved = 0;
  function publish(bytes, frame, ns) {
    cardPut(card,[{path,bytes}]);
    const tmp = image+'.tmp';
    writeFileSync(tmp,cardImage(card),{flag:'wx'});
    const restored = volume(cardFromImage(new Uint8Array(readFileSync(tmp))));
    const entry = restored.find(path);
    if (!entry || !bytes.equals(restored.data(entry))) throw Error('Virtual card readback failed');
    renameSync(tmp,image);
    saved = bytes.length;
    checkpoints.push({frame,ns,bytes:saved,sha256:createHash('sha256').update(bytes).digest('hex')});
  }
  const color=wide ? ['-vf','format=gbrp16le,zscale=pin=bt709:tin=iec61966-2-1:min=gbr:rin=full:p=bt709:t=bt709:m=bt709:r=limited:dither=ordered,format=yuv420p10le',
    '-color_range','tv','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709'] : [];
  const child = spawn('ffmpeg',['-nostdin','-v','error','-n','-f','rawvideo','-pix_fmt',wide?'rgba64le':'rgba',
    '-s','640x360','-framerate',String(fps),'-i','pipe:0',...color,...encoder,
    '-tune','zerolatency','-g','5','-crf','15','-movflags','+empty_moov+frag_keyframe+default_base_moof',
    '-flush_packets','1',file],{stdio:['pipe','ignore','inherit']});
  let failure;
  child.stdin.on('error',err=>{failure=err;});
  child.on('error',err=>{failure=err;});
  const closed = new Promise(resolve=>child.once('close',resolve));
  return {
    async write(data, frame, ns) {
      if (failure) throw failure;
      if (data.length!==640*360*(wide?8:4)) throw Error('Incorrect recorder frame size');
      await new Promise((resolve,reject)=>child.stdin.write(data,err=>err?reject(err):resolve()));
      if (frame>0 && frame%Math.max(5,Math.ceil(frame/60)*5)===0) {
        // A pipe write can finish before the encoder publishes the first keyframe group.
        const deadline = performance.now() + (frame===15 && !saved ? 1500 : 0);
        for (;;) {
          if (failure) throw failure;
          const bytes = readFileSync(file);
          const end = mediaEnd(bytes);
          if (end>saved) {
            publish(bytes.subarray(0,end),frame,ns);
            break;
          }
          if (performance.now()>=deadline) break;
          await delay(20);
        }
      }
    },
    async finish(ns) {
      child.stdin.end();
      const code = await closed;
      if (failure || code!==0) throw failure || Error('Encoder failed: '+code);
      const bytes = readFileSync(file);
      if (!mediaEnd(bytes)) throw Error('No movie payload');
      publish(bytes,null,ns);
      return {codec,path,bytes:bytes.length,sha256:checkpoints.at(-1).sha256,checkpoints};
    },
    abort() { child.stdin.destroy(); if (child.exitCode===null) child.kill('SIGKILL'); }
  };
}
