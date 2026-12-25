// Exercise the host encoder and detached card without booting the emulator.
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {execFileSync} from 'node:child_process';
import {startRecorder} from './record.mjs';

const [emu,input,output,codec='hevc',duration='60'] = process.argv.slice(2);
if (!output) throw Error('node soak.mjs EMU_DIR FORMATTED.omsd NEW_DIRECTORY [hevc|h264] [seconds]');
const root = pathToFileURL(resolve(emu)+'/');
const fps=15, seconds=Number(duration), count=seconds*fps;
if (!Number.isSafeInteger(seconds) || seconds<2 || seconds>3600)
  throw Error('Expected 2–3600 whole seconds');
mkdirSync(output);
const recorder=await startRecorder(p=>import(new URL(p,root)),
  new Uint8Array(readFileSync(input)),output,fps,codec);
try {
  const data=Buffer.alloc(640*360*4,255);
  for (let i=0;i<count;i++) {
    const x=i*4%600;
    for (let y=0;y<360;y++) {
      const start=y*640*4;
      data.fill('202020ff',start,start+640*4,'hex');
      data.fill('ee9922ff',start+x*4,start+(x+40)*4,'hex');
    }
    await recorder.write(data,i,Math.round(i*1e9/fps));
  }
  const card=await recorder.finish(seconds*1e9);
  const stream=JSON.parse(execFileSync('ffprobe',['-v','error','-count_frames','-select_streams','v:0',
    '-show_entries','stream=codec_name,profile,pix_fmt,nb_read_frames,duration,avg_frame_rate',
    '-of','json',join(output,'clean.mp4')])).streams[0];
  if (+stream.nb_read_frames!==count || stream.codec_name!==codec || +stream.duration!==seconds ||
      stream.avg_frame_rate!=='15/1' || card.checkpoints.length<2 ||
      (codec==='hevc' && (stream.profile!=='Main 10' || stream.pix_fmt!=='yuv420p10le'))) {
    throw Error(JSON.stringify(stream));
  }
  writeFileSync(join(output,'soak.json'),JSON.stringify({seconds,card,stream},null,2));
  console.log(stream,card.checkpoints.length-1,'intermediate writes');
} finally { recorder.abort(); }
