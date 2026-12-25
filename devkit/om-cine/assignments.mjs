// E147 Movie settings, with Caduceus' dr3 family and per-position COLOR choices.
import {mkdirSync,existsSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import {menuBoot} from './menu.mjs';

const [emu,dir,operation,color,art]=process.argv.slice(2);
if (!dir || !['save','recall'].includes(operation)) throw Error('assignments.mjs EMU_DIR STATE_DIR save|recall [COLOR_FILM ART_FILM]');
const save=operation==='save';
const films=[Number(color),Number(art)];
if (save && films.some(n=>!Number.isInteger(n)||n<1||n>20)) throw Error('Specify two film numbers 1–20');
process.env.OM_EMU_MODEL='E147';
const root=pathToFileURL(resolve(emu)+'/');
const load=p=>import(new URL(p,root));
const {Player}=await load('src/lab/player.mjs');
const {PLAYER_PARSER}=await load('scenarios/session_replay.mjs');
const env=await load('checks/lib/env.mjs');
const {fileNvram}=await load('host/nvram.mjs');
const boot=await menuBoot(load);
const state=join(dir,'nvram.json');
if (save) mkdirSync(dir);
else if (!existsSync(state)) throw Error('Missing saved NVRAM');
const pl=new Player({...PLAYER_PARSER,no_browser:true,idle:'off',a15:'on',out:'<out>',no_wait_on_error:true},
  {...boot.env,resBlock:env.loadBlock(),nand:env.loadNand(),nvram:fileNvram(state),createHash,wallClock:()=>performance.now()/1000});
try {
  pl.open_session();
  const s=pl.session, lab=s.lab, events=[];
  const idle=ms=>{
    const end=lab.lab_time()+ms*1e6;
    while(lab.lab_time()<end) s.idle_slice(Math.min(end,lab.lab_time()+50e6));
  };
  const turn=(id,value)=>{pl.run_input({type:'switch',id,value});s.camapp.pump();idle(1500);};
  idle(1000);
  turn('still_movie',1);
  s.key('s1','down');s.camapp.pump();idle(150);
  s.key('s1','up');s.camapp.pump();idle(800);
  lab.observe(0x50f2c0e3,(_,r)=>{if(r.d0===901)events.push(r.d1)},'obs-film-recall');
  const ids=[55,1275,54,1277,1966];
  const values=()=>ids.map(id=>s.get(id));
  if (save) {
    const desired=[3903,4010+films[0],3903,4010+films[1],3900];
    ids.forEach((id,i)=>{s.set(id,desired[i]);idle(300);});
    if (values().some((v,i)=>v!==desired[i])) throw Error('Assignment rejected');
  }
  const saved=values();
  console.log('Settings',saved);
  if (!save) {
    if (saved[4]!==3900) throw Error('MONO must use its own native mode');
    const families=[];
    lab.observe(0x60f5d4c4-0x60021020+0x50000000,(_,r)=>families.push(r.d0),'obs-resolved-family');
    turn('creative_dial',0);
    console.log('Native MONO',families);
    if (families.at(-1)!==3 || events.length) throw Error('Native MONO was remapped');
    for (const [index,position] of [[0,1],[1,3]]) {
      const film=saved[2*index+1]-4010;
      if (saved[2*index]!==3903 || film<1 || film>20) throw Error('Invalid saved mapping');
      events.length=0;
      turn('creative_dial',position);
      console.log('Recall',position,film,boot.names[film-1],events);
      if (events.at(-1)!==99+film) throw Error('Film recall failed');
    }
  }
  s.switch_input('power',1-s.bit_of('power'));
  if (!s.power_down()) throw Error('Incomplete power-off');
} finally { if (pl.session) pl.close_session(); }
