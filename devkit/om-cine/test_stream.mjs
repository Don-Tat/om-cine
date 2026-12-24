import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync,mkdtempSync,rmSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {tmpdir} from 'node:os';
import {pathToFileURL} from 'node:url';
import {execFileSync} from 'node:child_process';
import {mediaEnd,startRecorder} from './record.mjs';

test('only complete media boxes advance a checkpoint',()=>{
  const boxes = Buffer.from('000000086d6f6f660000000a6d6461740102','hex');
  assert.equal(mediaEnd(boxes.subarray(0,-1)),0);
  assert.equal(mediaEnd(Buffer.concat([boxes,boxes.subarray(0,-1)])),18);
  assert.throws(()=>mediaEnd(Buffer.alloc(8)),/box size/);
});

for (const codec of ['h264','hevc']) test(codec+' interrupted REC leaves a decodable checkpoint and protects the original card',
  {skip:!process.env.OM_CINE_CARD}, async t=>{
    const root=pathToFileURL(resolve(process.env.OM_CINE_EMU)+'/');
    const load=p=>import(new URL(p,root));
    const {openVolume}=await load('refs/volume.mjs');
    const {cardFromImage}=await load('src/lab/sdcard.mjs');
    const output=mkdtempSync(join(tmpdir(),'cine-test-'));
    t.after(()=>rmSync(output,{force:true,recursive:true}));
    const original=readFileSync(process.env.OM_CINE_CARD);
    const snapshot=new Uint8Array(original);
    const recorder=await startRecorder(load,snapshot,output,15,codec);
    try {
      for(let i=0;i<17;i++) await recorder.write(Buffer.alloc(640*360*4,i*10),i,i*100);
    } finally { recorder.abort(); }
    assert.ok(original.equals(snapshot));
    const image=new Uint8Array(readFileSync(join(output,'movie.omsd')));
    const card=cardFromImage(image);
    const volume=openVolume((lba,n)=>card.read(lba,n));
    const bytes=volume.data(volume.find('DCIM/100OMCIN/OC000001.MP4'));
    const frames=Number(execFileSync('ffprobe',['-v','error','-count_frames','-select_streams','v:0',
      '-show_entries','stream=nb_read_frames','-of','csv=p=0','pipe:0'],{input:bytes}));
    assert.ok(frames>=5 && frames<17);
    t.diagnostic('Recovered '+frames+' frames after interrupting 17 submitted samples');
    await assert.rejects(startRecorder(load,image,output,15,codec),/already exists/);
  });

test('second encoder preserves first movie and refuses reused card paths',
  {skip:!process.env.OM_CINE_CARD}, async t=>{
    const root=pathToFileURL(resolve(process.env.OM_CINE_EMU)+'/');
    const load=p=>import(new URL(p,root));
    const {openVolume}=await load('refs/volume.mjs');
    const {cardFromImage}=await load('src/lab/sdcard.mjs');
    let snapshot=new Uint8Array(readFileSync(process.env.OM_CINE_CARD));
    const files=[];
    for (const number of [1,2]) {
      const out=mkdtempSync(join(tmpdir(),'cine-take-'));
      t.after(()=>rmSync(out,{recursive:true,force:true}));
      const rec=await startRecorder(load,snapshot,out,15,'hevc',number);
      try {
        for (let i=0;i<20;i++) await rec.write(Buffer.alloc(640*360*4,number*60+i),i,i*100);
        const result=await rec.finish(2000);
        files.push([result.path,readFileSync(join(out,'clean.mp4'))]);
      } finally { rec.abort(); }
      snapshot=new Uint8Array(readFileSync(join(out,'movie.omsd')));
      const card=cardFromImage(snapshot);
      const vol=openVolume((lba,n)=>card.read(lba,n));
      for (const [path,bytes] of files) assert.ok(bytes.equals(vol.data(vol.find(path))));
      await assert.rejects(startRecorder(load,snapshot,out,15,'hevc',number),/already exists/);
    }
    assert.notDeepEqual(files[0][1],files[1][1]);
  });
