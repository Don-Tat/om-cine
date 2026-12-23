// Editor test 1 in a full om-emu E147 play session (our script).
//   OM_EMU_MODEL=E147 node session_ed1.mjs EMU_DIR IMAGE CARD.omsd OUT.json SAVE.omsd 'tokens...' (or @FILE)
// NV_FILE=PATH keeps the camera's settings between runs (S-NVRAM). Tokens: s1 (half-press click), ok/down/info/... (key click), main+N / sub+N (dials), wait. After each token: STATE,
// the editor fields of P (marker, axis, dirty, status), slot 0..3 hue/light/flags, and the settings 928..975 + 2197.
const [EMU, IMAGE, CARD, OUT, SAVE, SCRIPT] = process.argv.slice(2);
const fs = await import('node:fs');
const TOKENS = SCRIPT.startsWith('@') ? fs.readFileSync(SCRIPT.slice(1), 'utf8') : SCRIPT;
const { createHash } = await import('node:crypto');
const zlib = await import('node:zlib');
const { expandImage } = await import(EMU + '/src/fw/expand.mjs');
const { loadBlock } = await import(EMU + '/bin/run.mjs');
const { Player } = await import(EMU + '/src/lab/player.mjs');
const { PLAYER_PARSER } = await import(EMU + '/scenarios/session_replay.mjs');
const { cardFromImage, cardImage } = await import(EMU + '/src/lab/sdcard.mjs');
const OSD_RECT = (await import(EMU + '/src/lab/osd.mjs')).GPI_DRAW_OSD_RECTANGLE;   // rectf: verb (the #127 hunt)
const OSD_LINE = (await import(EMU + '/src/lab/osd.mjs')).GPI_DRAW_OSD_LINE;        // linef: verb (the #127 hunt)
const set_bit = (img, b, bit, v) => { if (v) img[b] |= 1 << bit; else img[b] &= ~(1 << bit) & 0xFF; };   // play.mjs keeps its own private since om-emu 88e6502
// om-emu 88e6502's Kernel._sync_native spreads the whole new part of the interrupt log into one push, which overflows
// the stack once a long run's log is large. Same result, one entry at a time. Replaced only while om-emu's text is the
// one this copies: any other om-emu stops here, to be checked by hand.
const { Kernel } = await import(EMU + '/src/lab/rtos.mjs');
const SYNC_NATIVE_88E6502 = '_sync_native() { if (this.intc !== null) { const log = this.intc.sync(); '
  + 'this._delivered.push(...log.slice(this._native_seen)); this._native_seen = log.length; } }';
if (Kernel.prototype._sync_native.toString().replace(/\s+/g, ' ') !== SYNC_NATIVE_88E6502) {
  throw new Error("om-emu's Kernel._sync_native changed: check the driver's replacement against it");
}
Kernel.prototype._sync_native = function () {
  if (this.intc === null) return;
  const log = this.intc.sync();
  for (let i = this._native_seen; i < log.length; i++) this._delivered.push(log[i]);
  this._native_seen = log.length;
};
const STATE = 0x62b4dd16, POOL = 0xa2852000, HMAX = 0xae81;
// OM_WORKER_ENTRY=HEX: a task of ours (#85: the debug log's writer, lg_wk) the firmware makes and starts; the lab refuses
// to start a task entry it does not model, so it joins the application's allowed entries (decoded address), as in
// session_ed1_worker.mjs
// (sd-card-loader: several, comma-separated: the loader's task SLOAD and lg_wk)
if (process.env.OM_WORKER_ENTRY) { const ca = await import(EMU + '/src/lab/camapp.mjs'); for (const e of process.env.OM_WORKER_ENTRY.split(',').filter(Boolean)) ca.CA_TASK_ENTRIES.push((parseInt(e, 16) - 0x10021020) >>> 0); }
// CFLUSH_ANY=1 (sd-card-loader): the camera's cache flush (K-CFLUSH) taken from any caller, as from a patched site:
// the card body (firmware/sdcard/v41.s) runs from the heap, which om-emu's caller list cannot name
if (process.env.CFLUSH_ANY) {
  const m = await import(EMU + '/src/lab/menu.mjs');
  for (const C of Object.values(m)) {
    if (typeof C !== 'function' || !C.prototype || !C.prototype._k_cflush) continue;
    const o = C.prototype._k_cflush;
    C.prototype._k_cflush = function (hle, r) { try { return o.call(this, hle, r); } catch (e) { if (!String(e.message).startsWith('K-CFLUSH')) throw e; hle.finish(r); } };
  }
  // CPU 0's cache control word 0x98100008 (v41.s CCR2), which om-emu skips at each CPU's entry: no caches here
  const { Bus } = await import(EMU + '/src/dev/bus.mjs'), w = Bus.prototype.winregWrite;
  Bus.prototype.winregWrite = function (off, value, size, dbg) { if (off !== 8 || value !== 16 || size !== 4) w.call(this, off, value, size, dbg); };
}
let c0 = cardFromImage(new Uint8Array(fs.readFileSync(CARD)));
const card = { open: () => c0, save: (x) => { c0 = x; } };
const rom = expandImage(new Uint8Array(fs.readFileSync(IMAGE)));
// NV_FILE=PATH: the camera's kept settings (om-emu S-NVRAM: the stores' saves run natively and the next run loads them)
const nvram = process.env.NV_FILE ? (await import(EMU + '/host/nvram.mjs')).fileNvram(process.env.NV_FILE) : null;
const env = { rom, resBlock: loadBlock(), createHash, card, ...(nvram ? { nvram } : {}),
  deflate: (b, l) => new Uint8Array(zlib.deflateSync(b, { level: l })), inflate: (b) => new Uint8Array(zlib.inflateSync(b)) };
let DEV = process.env.DEVICE || 'tft';   // framelines-1: DEVICE=evf runs and shoots the viewfinder (1024 x 768); eye / tft switch it
const pl = new Player({ ...PLAYER_PARSER, no_browser: true, idle: 'off', a15: 'on', out: '<out>', no_wait_on_error: true, device: DEV,
  // CAMAPP=N: om-emu's control camapp N (play's --camapp). Absent: om-emu's default, 3 on E147 since 88e6502 (the
  // shooting components with their transactions native: a half-press enters READY, a full press READY_TRIG2)
  ...(process.env.CAMAPP ? { camapp: process.env.CAMAPP } : {}) },
  { ...env, wallClock: () => performance.now() / 1000 });
const WATCH = new Set((process.env.WATCH || '').split(',').filter(Boolean).map((x) => parseInt(x, 16) >>> 0));
let curStep = 'start'; const hits = [];
// WBOOT=1: WATCH attaches when the lab is made, before the camera starts, so its hits include the start-up (step 'start').
const { Debugger } = await import(EMU + '/src/debug/debugger.mjs');
let bootLab = null;
// Memory readers for a lab: armWatch takes its own (with WBOOT it runs in preinit, before the session's lab exists).
const readers = (L) => {
  const rd = (a, n) => L.sim.read(a >>> 0, n);
  return { rd, u16: (a) => { const b = rd(a, 2); return b[0] | b[1] << 8; },
    u32: (a) => { const b = rd(a, 4); return (b[0] | b[1] << 8 | b[2] << 16 | b[3] << 24) >>> 0; } };
};
if (process.env.WBOOT && process.env.WATCH) {
  const { PlaySession } = await import(EMU + '/src/lab/play.mjs');
  const Base = PlaySession.lab_class;
  PlaySession.lab_class = class extends Base { preinit(opts) { super.preinit(opts); bootLab = this; armWatch(this); } };
}
// LEVER0=1|2: the Fn lever's position at the start (#31's tests were written when om-emu started E147 at 2; 88e6502
// starts it at 1). Set in the key images when the lab is made, before the camera's start reads them, so the start sees
// no flip. Absent: om-emu's own start.
const LEVER_BIT = { 1: 1, 2: 0 };   // om-emu's lever bit for each position (the lever: token's values)
if (process.env.LEVER0) {
  const bit0 = LEVER_BIT[process.env.LEVER0];
  if (bit0 === undefined) throw new Error(`LEVER0=${process.env.LEVER0}: 1 or 2`);
  const { PlaySession, BY_ID } = await import(EMU + '/src/lab/play.mjs');
  const made = PlaySession.prototype.lab_created;
  PlaySession.prototype.lab_created = function (l) {
    const [g, b, bit] = BY_ID.get('lever').uiin;
    set_bit(this.images[g], b, bit, bit0);
    return made.call(this, l);
  };
}
// MONITOR_NORMAL=1: the monitor out of the selfie position at the start. om-emu 88e6502's camapp 3 starts E147's
// monitor at position 4, the selfie position (its A-MONPINS-1), where the camera greys out Image Review. Pin 0x2403's
// bit set in the key images before the camera's start reads them.
const MONITOR_PIN = 0x2403;
if (process.env.MONITOR_NORMAL) {
  const { PlaySession, uiin_layout } = await import(EMU + '/src/lab/play.mjs');
  const made = PlaySession.prototype.lab_created;
  PlaySession.prototype.lab_created = function (l) {
    uiin_layout(rom).groups.forEach(({ entries }, g) => entries.forEach(([b, bit, c]) => { if (c === MONITOR_PIN) set_bit(this.images[g], b, bit, 1); }));
    return made.call(this, l);
  };
}
pl.open_session();
const s = pl.session, lab = s.lab, log = []; let saved_sp_for_desc;
const { rd, u16, u32 } = readers(lab);
const s8 = (x) => (x << 24) >> 24;
// settings read: the facade GetValue is code; read through the debugger would need a call. Use the stock getter's
// table? Not known: so record the editor's view only (P) and the GUI state.
const snap = (k) => {
  const st = u16(STATE), e = { step: k, state: st, gui: lab.state_names.get(lab.state()) ?? lab.state() };
  if (st >= 1 && st - 1 < HMAX && ((st - 1) & 3) === 0) {
    const P = POOL + st - 1;
    e.marker = Buffer.from(rd(P + 680, 4)).toString('latin1'); e.gptr = u32(P + 700).toString(16); e.gdesc = [u32(0xa49ecdf8 + 12), u32(0xa49ecdf8 + 16).toString(16)]; e.vdesc = [u32(0xa4cf688c + 12), u32(0xa4cf688c + 16).toString(16)]; e.glbl = u32(P + 704); e.axis = rd(P + 684, 1)[0]; e.glowP = rd(P + 688, 1)[0]; e.dirty = rd(P + 685, 1)[0]; e.status = rd(P + 686, 1)[0]; e.lptr = u32(P + 708).toString(16); e.lidx = [...rd(P + 712, 4)].map(s8).join(','); e.edk = rd(P + 687, 1)[0];
    e.slots = [0, 1, 2, 3].map((k2) => { const b = rd(P + 32 + 64 * k2, 64); return { hue: [...b.slice(0, 12)].map(s8).join(','), light: [...b.slice(12, 24)].map(s8).join(','), flags: b[31], wb: [b[25], s8(b[26]), s8(b[27])].join('/'), bw: [s8(b[47]), s8(b[48])].join('/'), glow: [b[28], b[29]].join('/'), fx: [s8(b[49]), s8(b[50]), s8(b[51]), b[52], b[53], s8(b[54])].join("/") }; });
  }
  log.push(e);
  console.log(JSON.stringify(e));
};
const PHOTO_VIDEO_SWITCH = 0x1909;   // uiin input code of the photo/video switch
const { uiin_layout } = await import(EMU + '/src/lab/play.mjs');
const pset = (code, k) => { const { groups } = uiin_layout(rom); const pos = []; groups.forEach(({ entries }, g) => entries.forEach(([b, bit, c, typ, pol]) => { if (c === code && typ === 1) pos.push([g, b, bit, pol]); }));
  pos.forEach(([g, b, bit, pol], i) => set_bit(s.images[g], b, bit, i === k ? pol : 1 - pol));
  for (const g of new Set(pos.map((x) => x[0]))) { const [codes] = s.push_group(g); for (const c of codes || []) { const [idx] = s.keymap(c); if (idx !== null) s.event(idx); } }
  if (s.camapp) s.camapp.pump(); return pos.length; };
if (process.env.PSET0) console.error('pset0', pset(PHOTO_VIDEO_SWITCH, parseInt(process.env.PSET0, 10)));
if (process.env.MODE0) s.switch_input('mode_dial', parseInt(process.env.MODE0, 10));
s.idle_slice(lab.lab_time() + 1500e6); snap('start');
const WRANGE = process.env.WRANGE; let wdbg = null; const wlog = [];
if (WRANGE) { wdbg = Debugger.attach(lab.sim, { lab }); }
// WSTR=1: each WATCH hit also gets s, the C string at a0 (a file path at fopen).
function armWatch(L) {
  const { rd, u16, u32 } = readers(L);
  const dbg = Debugger.attach(L.sim, { lab: L });
  dbg.traceExec((r) => { const g = dbg.regs(); if (process.env.WIDS && !((g.d0 >>> 0) >= 928 && (g.d0 >>> 0) <= 975) && !(((g.d0 >>> 0) >> 4) >= 928 && ((g.d0 >>> 0) >> 4) <= 975 && (g.d0 >>> 0) < 0x10000)) return; if (process.env.WFROM && !globalThis.__armed) return; if (hits.length < 200000) { const h = { step: curStep, pc: r.pc.toString(16), mdr: (g.mdr >>> 0).toString(16), sp: (g.sp >>> 0), d0: g.d0 | 0, d1: g.d1 | 0, d2: g.d2 | 0, d3: g.d3 | 0, a0: (g.a0 >>> 0).toString(16), a1: (g.a1 >>> 0).toString(16) }; if (r.pc === 0x6051861a) { const out = u32((g.a2 >>> 0) + 12); h.rec = []; for (let i = 0; i < 12; i++) { const b = rd(out + 836 + 24 * i + 18, 6); const sh = (o) => ((b[o] | b[o + 1] << 8) << 16) >> 16; h.rec.push([sh(0), sh(2), sh(4)]); } } if (process.env.WSTR) { try { const b = L.sim.read(g.a0 >>> 0, 64), z = b.indexOf(0); h.s = Buffer.from(b.subarray(0, z < 0 ? 64 : z)).toString('latin1'); } catch (e) { h.s = null; } } if (process.env.WTID) { const cpu = u32(0x8050), t1 = u32((0x97f00004 + 4 * cpu) >>> 0), t2 = u32((t1 + 96) >>> 0), t3 = u32(t2); h.tid = u16((t3 + 16) >>> 0); h.hls = u16(0x62b4dd14); } if (process.env.WSTACK) { h.stk = []; for (let k = 0; k < 160; k++) { const v = u32(((g.sp >>> 0) + 4 * k) >>> 0); if (v >= 0x60021020 && v < 0x62020fe0) h.stk.push(k * 4 + ':' + v.toString(16)); } }
    // WARGS=1 (the #127 hunt, 2026-12-05): the hit also gets the frame's first words - a GPI draw port's args, since a
    // callee shares its caller's frame: for GPI_DRAW_OSD_RECTANGLE / _LINE that is (4) h, (8) the color index,
    // (12) the plane, with d0 = x, d1 = y, a0 = the buffer's record, a1 = w (om-emu's lab.rectangle / lab.line).
    // WARGS=1 reads the words at both possible arg placements (the frame the call made sits below the caller's sp, so
    // the caller's (4,sp) shows as (92,sp) two calls deep, research/border/README.md "Frame rules").
    if (process.env.WARGS) h.args = [4, 8, 12, 16, 20, 24, 28, 32, 36, 40, 44, 48, 84, 88, 92, 96, 100, 104, 108].map((k) => k + ':' + u32(((g.sp >>> 0) + k) >>> 0).toString(16)); hits.push(h); if (process.env.WLIVE) console.log('HIT ' + JSON.stringify(h)); } }, { pcs: [...WATCH] });   // WLIVE=1: each hit printed at once (a run that crashes writes no OUT)
}
if (WATCH.size && !bootLab) armWatch(lab);
// drain() (the #127 hunt, 2026-12-06): outside_brackets() throws on anything the SESSION left behind (an engine error
// ring row or a firmware error-log entry from the play session itself), which is what blocked a drawing() bracket in
// the middle of a live session (2026-12-04's fill: run). Draining is what outside_brackets itself does before it throws.
const drain = () => { lab.engine.clear(); lab.errlog_seen = lab.kernel.errors.length; };
lab.sim.write(0xa32de590, new Uint8Array([0xff, 0x03, 0, 0])); lab.sim.write(0x60369308, new Uint8Array([0x00, 0xf0, 0, 0]));
// shot:FILE.png writes the composed screen's RAW bytes as an RGB PNG; those bytes are Y, Cb, Cr, not R, G, B (om-emu's
// compose), so the picture's colors are only right after research/showcase/ycc2rgb.py (what research/showcase/shoot.sh
// does for every shot: NAME.png -> NAME.rgb.png -> NAME.png), and tools/emulator/shoot.py does the conversion too.
const shot = (file, tick = true) => {
    if (tick) s.scene_frame(); s.a15_apply(DEV); const comp = lab.compose(DEV, true, true); const w = comp.header.width, h = comp.header.height, px = comp.raw; const bpp = px.length / (w * h); console.log('shot', w, h, bpp, comp.status, comp.errors.length);
    const raw = Buffer.alloc((w * 3 + 1) * h);
    for (let y = 0; y < h; y++) { raw[y * (w * 3 + 1)] = 0; for (let x = 0; x < w; x++) { const i = (y * w + x) * bpp, o = y * (w * 3 + 1) + 1 + x * 3; raw[o] = px[i]; raw[o + 1] = px[i + 1]; raw[o + 2] = px[i + 2]; } }
    const crcT = []; for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; crcT[n] = c >>> 0; }
    const crc = (b) => { let c = 0xffffffff; for (const x of b) c = crcT[(c ^ x) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
    const chunk = (ty, d) => { const l = Buffer.alloc(4); l.writeUInt32BE(d.length); const td = Buffer.concat([Buffer.from(ty), d]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([l, td, c]); };
    const ih = Buffer.alloc(13); ih.writeUInt32BE(w, 0); ih.writeUInt32BE(h, 4); ih[8] = 8; ih[9] = 2;
    fs.writeFileSync(file, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ih), chunk('IDAT', zlib.deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]));
};
// TRACE=PC,... (hex): log each time the code reaches a PC, with its step and d0 / a0 (trace.jsonl), from the trace record
// itself (the debugger cannot read registers while the run is paused in the trace).
if (process.env.TRACE) Debugger.attach(lab.sim, { lab }).traceExec((r) => fs.appendFileSync('trace.jsonl', JSON.stringify({ step: curStep, pc: r.pc.toString(16), d0: r.d0, d1: r.d1, a0: r.a0.toString(16), a1: r.a1.toString(16), insns: r.insns }) + '\n'),
  { pcs: process.env.TRACE.split(',').map((x) => parseInt(x, 16) >>> 0) });
// MMIO=1: log the CPU's MMIO writes (name, address, insns) to mmio.jsonl, to time display updates against TRACE.
if (process.env.MMIO) Debugger.attach(lab.sim, { lab }).traceMmio((r) => fs.appendFileSync(process.env.TRACE ? 'trace.jsonl' : 'mmio.jsonl', JSON.stringify({ step: curStep, name: r.name, addr: (r.addr >>> 0).toString(16), value: (r.value >>> 0).toString(16), pc: r.pc?.toString(16), insns: r.insns }) + '\n'), { dir: 'w' });
// SHOTAT=PC,... (hex): during a frames: token, also shoot the screen as it stands when the code reaches each PC
// (at_PC_N.png, no scene tick first), the state the camera's display can show mid-update.
let shotArm = false, shotN = 0; let kept = 0;   // keep: checks passed
const lasts = new Map(); let lastsN = 0;    // last: / expect:last: (PC -> d1 -> the last d0), lastsN its hits
const counts = new Map();   // count: / expect:count: (PC -> { any, d0, n })
let countPcs = [];          // the pcs the one shared count trace watches (traceExec replaces the exec trace, so all
// counted pcs must ride a single attach: separate attaches clobber each other and only the last pc counts).
let varbad_n = 0; let hits_n = 0;                                 // hit: matches
if (process.env.SHOTAT) Debugger.attach(lab.sim, { lab }).traceExec((r) => { if (shotArm) shot('at_' + r.pc.toString(16) + '_' + shotN++ + '.png', false); },
  { pcs: process.env.SHOTAT.split(',').map((x) => parseInt(x, 16) >>> 0) });
// getv(id): the camera's setting id through the getter 0x603f0111, run on a stub below the stack ('X' if it never returns).
let gvd = null;                           // one debugger for every getv call
function getv(id) {
  const SG = 0x603f0111, dd = gvd ??= Debugger.attach(lab.sim, { lab }), saved = dd.m.getRegs().slice();
  const sp = (saved[8] - 0x800) & ~3, stub = sp - 0x100, call_at = stub + 6, rel = (SG - call_at) | 0;
  dd.write(stub, new Uint8Array([0xfc, 0xcc, id & 255, id >> 8 & 255, 0, 0, 0xdd, rel & 255, rel >> 8 & 255, rel >> 16 & 255, rel >>> 24, 0x00, 0x04, 0xcb, 0xcb]));
  const r = saved.slice(); r[9] = stub >>> 0; r[8] = sp >>> 0; r[14] = 0; dd.m.setRegs(r);
  let n = 0; while ((dd.m.getRegs()[9] >>> 0) !== ((call_at + 7) >>> 0) && n < 50000) { dd.m.step(); n++; }
  const v = n >= 50000 ? 'X' : dd.m.getRegs()[0] | 0;
  dd.m.setRegs(saved);
  return v;
}
// After a token the camera idles POST_NS. SETTLE=0 always idles all of it, and a wait token always does. Otherwise
// it idles in SLICE_NS steps and stops once SETTLE_K steps in a row change nothing settleSig() reads.
const POST_NS = 1200e6, SLICE_NS = 100e6, SETTLE = process.env.SETTLE !== '0', SETTLE_K = Number(process.env.SETTLE_K || 2);
// The screen: the GUI's OSD surfaces (om-emu lab.surfaces), each one once. The OSD engine redraws them every 200 ms
// on some screens, so its counters move with nothing changed.
const screenHash = () => { const h = createHash('sha1'), seen = new Set();
  for (const x of lab.surfaces || []) { const k = x.base + ':' + x.stride * x.height; if (!seen.has(k)) { seen.add(k); h.update(rd(x.base, x.stride * x.height)); } }
  return h.digest('hex'); };
let cardSaves = 0; { const save = card.save; card.save = (x) => { cardSaves++; save(x); }; }
const settleSig = () => {
  const st = u16(STATE), P = POOL + st - 1, ed = st >= 1 && st - 1 < HMAX ? createHash('sha1').update(rd(P, 720)).digest('hex') : '';
  let cn = 0; for (const c of counts.values()) cn += c.n;
  return [st, lab.state(), screenHash(), ed, hits.length, hits_n, kept, cn,
    lastsN, globalThis.__wc?.n ?? 0, cardSaves, lab.store_log?.nvram?.saves.length ?? 0].join();
};
const settle = (t) => {
  const end = lab.lab_time() + POST_NS; let prev = settleSig(), same = 0, n = 0;
  while (lab.lab_time() < end && same < SETTLE_K) {
    s.idle_slice(Math.min(end, lab.lab_time() + SLICE_NS)); n++;
    const sig = settleSig(); same = sig === prev ? same + 1 : 0; prev = sig;
    if (process.env.SETTLE_TRACE) console.error('settle', t, n, sig);
  }
};
for (const t of TOKENS.split(/\s+/).filter(Boolean)) {
  if (process.env.WFROM && t === process.env.WFROM) globalThis.__armed = true;
  curStep = t + "#" + log.length;
  const m = /^(main|sub)([+-]\d+)$/.exec(t);
  if (t === 'scene:on') { s.scene_input({ liveview: true }); continue; }   // om-emu's stand-in sensor picture in live view (default: blank)
  // ms:N lets N ms pass; kd:KEY / ku:KEY press and release a key with no time passing (an event at a set moment)
  if (t.startsWith('ms:')) { s.idle_slice(lab.lab_time() + Number(t.slice(3)) * 1e6); continue; }
  if (t.startsWith('kd:') || t.startsWith('ku:')) { s.key(t.slice(3), t[1] === 'd' ? 'down' : 'up'); s.camapp.pump(); continue; }
  if (t.startsWith('pset:')) { console.error('pset', pset(PHOTO_VIDEO_SWITCH, parseInt(t.slice(5), 10))); continue; }
  if (t.startsWith('mode:')) { s.switch_input('mode_dial', parseInt(t.slice(5), 10)); if (s.camapp) s.camapp.pump(); continue; }
  // #127: the eye at the viewfinder / away from it; the pixel checks then read that display
  if (t === 'eye' || t === 'tft') { s.display_input('eye', t === 'eye' ? 1 : 0); s.camapp.pump(); DEV = t === 'eye' ? 'evf' : 'tft'; continue; }
  // #167 tilt:R,P tilts the body (om-emu's tilt input: roll R, pitch P in degrees; the level gauge follows it)
  if (t.startsWith('tilt:')) { const [r, p] = t.slice(5).split(',').map(Number); s.tilt_input(r, p || 0); if (s.camapp) s.camapp.pump(); continue; }
  // #167 vardump:ID prints VAR ID size hex at each set of GUI variable ID (the set 0x610cd5c4: d0 id, d1 size, a0 source)
  if (t.startsWith('vardump:')) {
    const id = parseInt(t.slice(8), 10), dd = Debugger.attach(lab.sim, { lab });
    dd.traceExec((r) => { if ((r.d0 & 0xffff) === id) console.error('VAR', id, r.d1, Buffer.from(lab.sim.read(r.a0 >>> 0, Math.min(r.d1 >>> 0, 512))).toString('hex')); }, { pcs: [0x610cd5c4] });
    continue;
  }
  // #167 varbad:ID:OFF:VAL counts, from here, each time GUI variable ID is sent with byte OFF = VAL (decimal);
  // expect:novarbad ends the run with exit 1 if any was (lv2: the level display's byte 0 = 6 as the roll passes level)
  if (t.startsWith('varbad:')) {
    const [id, off, val] = t.slice(7).split(':').map((x) => parseInt(x, 10)), dd = Debugger.attach(lab.sim, { lab });
    dd.traceExec((r) => { if ((r.d0 & 0xffff) === id && lab.sim.read(((r.a0 >>> 0) + off) >>> 0, 1)[0] === val) varbad_n++; }, { pcs: [0x610cd5c4] });
    continue;
  }
  if (t === 'expect:novarbad') { if (varbad_n) { console.error(`expect:novarbad: ${varbad_n} sends`); process.exit(1); } continue; }
  // #167 pcdump:PC:REG:LEN[:D0] prints PCDUMP PC d0 REG=addr hex (LEN bytes at REG) each time the code reaches PC
  // (runtime, hex), only when d0 & 0xffff = D0 (decimal) if given
  if (t.startsWith('pcdump:')) {
    const [pc, reg, len, want] = t.slice(7).split(':'), dd = Debugger.attach(lab.sim, { lab });
    dd.traceExec((r) => {
      if (want !== undefined && (r.d0 & 0xffff) !== parseInt(want, 10)) return;
      const at = dd.regs()[reg] >>> 0;
      console.error('PCDUMP', pc, (r.d0 >>> 0).toString(16), 'insns', r.insns, `${reg}=${at.toString(16)}`, Buffer.from(lab.sim.read(at, parseInt(len, 10))).toString('hex'));
    }, { pcs: [parseInt(pc, 16) >>> 0] });
    continue;
  }
  if (t.startsWith('lever:')) { s.switch_input('lever', parseInt(t.slice(6), 10)); if (s.camapp) s.camapp.pump(); continue; }   // #31: the Fn lever's bit (om-emu: 1 = position 1, 0 = position 2)
  // cdial:N (#99) turns the creative dial to om-emu's position N (E147: 0 MONO, 1 COLOR, 2 the standard picture modes
  // (setting 897 = 898), 3 ART, 4 CRT; src/fw/models.mjs creative_dial)
  if (t.startsWith('cdial:')) { s.switch_input('creative_dial', parseInt(t.slice(6), 10)); if (s.camapp) s.camapp.pump(); continue; }
  // #184 sw:NAME=V sets one of om-emu's switches to bit V (fw_2403 = 1: the monitor in its normal position, where the
  // rear screen shows the Super Control Panel instead of live view; om-emu starts at the selfie position, A-MONPINS-1)
  if (t.startsWith('sw:')) { const [n, v] = t.slice(3).split('='); s.switch_input(n, parseInt(v, 10)); if (s.camapp) s.camapp.pump(); continue; }
  if (m) { s.dial_input(m[1], parseInt(m[2], 10)); s.camapp.pump(); }
  else if (t.startsWith('dump:')) {
    const parts = []; for (const [lo, hi] of [[0x60000000, 0x63000000], [0xa2000000, 0xa6000000]]) { for (let a = lo; a < hi; a += 0x100000) parts.push(Buffer.from(rd(a, 0x100000))); }
    fs.writeFileSync(t.slice(5), Buffer.concat(parts));
  }
  else if (t.startsWith('frames:')) {
    // frames:KEY:N:MS:PREFIX presses KEY, then shoots N frames MS ms apart (PREFIX0.png..), the key held 150 ms:
    // shows a redraw before it settles (a plain key token idles up to 1350 ms first). Each frame is a fresh compose.
    const [k, n, ms, pre] = t.slice(7).split(':'); let held = true, at = lab.lab_time();
    shotArm = true; s.key(k, 'down'); s.camapp.pump();
    for (let i = 0; i < Number(n); i++) {
      if (held && i * Number(ms) >= 150) { s.key(k, 'up'); s.camapp.pump(); held = false; }
      at += Number(ms) * 1e6;
      s.idle_slice(at); shot(pre + i + '.png', !process.env.RAWFRAMES);
    }
    if (held) { s.key(k, 'up'); s.camapp.pump(); }
    shotArm = false;
  }
  else if (t.startsWith('shot:')) shot(t.slice(5));
  else if (t.startsWith('descswap:')) {
    const [da, file, w, h] = t.slice(9).split('@'); const dd = Debugger.attach(lab.sim, { lab });
    const buf = fs.readFileSync(file), at = ((saved_sp_for_desc ??= (dd.m.getRegs()[8] - 0x20000) & ~0xff) >>> 0);
    dd.write(at, Uint8Array.from(buf)); const D = parseInt(da, 16) >>> 0;
    const W = Number(w), H = Number(h);
    dd.write(D + 2, Uint8Array.from([W & 255, W >> 8, H & 255, H >> 8]));
    dd.write(D + 12, Uint8Array.from([buf.length & 255, buf.length >> 8 & 255, buf.length >> 16 & 255, 0, at & 255, at >> 8 & 255, at >> 16 & 255, at >>> 24]));
    console.log('DESCSWAP', D.toString(16), at.toString(16), buf.length);
  }
  else if (t.startsWith('poke:')) {
    // poke:ADDR=HEX writes the bytes at ADDR. poke:ADDR+OFF*=HEX writes them at the pointer stored at ADDR, plus OFF. All hex.
    const [where, hex] = t.slice(5).split('='), m = /^([0-9a-f]+)(?:\+([0-9a-f]+)\*)?$/i.exec(where);
    const at = m[2] === undefined ? parseInt(m[1], 16) : u32(parseInt(m[1], 16)) + parseInt(m[2], 16);
    Debugger.attach(lab.sim, { lab }).write(at >>> 0, Uint8Array.from(Buffer.from(hex, 'hex')));
  }
  else if (t.startsWith('expect:mem:')) {
    // expect:mem:ADDR=HEX ends the run with exit 1 unless the bytes at ADDR are HEX, as om-emu's session.mjs. All hex.
    // ADDR may follow pointers: BASE+OFF*+OFF*...+OFF reads the word at BASE + OFF for each OFF* (poke:'s form, chained).
    const [where, hex] = t.slice(11).split('='), [base, ...offs] = where.split('+');
    let at = parseInt(base, 16);
    for (const o of offs) at = o.endsWith('*') ? u32((at + parseInt(o, 16)) >>> 0) : (at + parseInt(o, 16)) >>> 0;
    const got = Buffer.from(rd(at >>> 0, hex.length / 2)).toString('hex');
    if (got !== hex.toLowerCase()) { console.error(`expect:mem ${where}: ${got}, not ${hex}`); process.exit(1); }
  }
  else if (t.startsWith('px:')) {
    // px:X,Y,X,Y,... prints the composed rear-screen pixels at those points as the eye sees them: the raw Y / Cb / Cr
    // bytes converted with research/showcase/ycc2rgb.py's inverse BT.601 (the shot: PNGs hold those raw bytes).
    s.scene_frame(); s.a15_apply(DEV); const comp = lab.compose(DEV, true, true);
    const w = comp.header.width, px = comp.raw, bpp = px.length / (w * comp.header.height);
    const cs = [], co = (v) => Math.max(0, Math.min(255, v)), nn = t.slice(3).split(',').map(Number);
    for (let k = 0; k + 1 < nn.length; k += 2) { const X = nn[k], Y = nn[k + 1], o = (Y * w + X) * bpp;
      const yy = px[o], cb = px[o + 1] - 128, cr = px[o + 2] - 128;
      cs.push(`${X},${Y}=rgb(${co(yy + ((91881 * cr + 32768) >> 16))},${co(yy + ((-22554 * cb - 46802 * cr + 32768) >> 16))},` +
        `${co(yy + ((116130 * cb + 32768) >> 16))}) ycc(${px[o]},${px[o + 1]},${px[o + 2]})`);
    }
    console.error('PX', curStep, cs.join(' ')); continue;
  }
  else if (t.startsWith('expect:pxsame:') || t.startsWith('expect:pxdiff:')) {
    // expect:pxsame:X,Y,X2,Y2 / expect:pxdiff:X,Y,X2,Y2 (border preview, 2026-11-17): the rear screen drawn as shot:
    // draws it; ends the run with exit 1 unless the pixels at (X, Y) and (X2, Y2) are the same / differ.
    const same = t.startsWith('expect:pxsame:'), [x, y, x2, y2] = t.slice(14).split(',').map(Number);
    s.scene_frame(); s.a15_apply(DEV); const comp = lab.compose(DEV, true, true);
    const w = comp.header.width, px = comp.raw, bpp = px.length / (w * comp.header.height);
    const at = (X, Y) => Buffer.from(px.slice((Y * w + X) * bpp, (Y * w + X) * bpp + 3)).toString('hex');
    if ((at(x, y) === at(x2, y2)) !== same) { console.error(`${t}: ${at(x, y)} / ${at(x2, y2)}`); process.exit(1); }
  }
  else if (t.startsWith('expect:pxy:')) {
    // expect:pxy:X,Y,LO,HI (#127 band): ends the run with exit 1 unless the rear screen's luma at (X, Y) is in LO..HI.
    const [x, y, lo, hi] = t.slice(11).split(',').map(Number);
    s.scene_frame(); s.a15_apply(DEV); const comp = lab.compose(DEV, true, true);
    const w = comp.header.width, bpp = comp.raw.length / (w * comp.header.height), got = comp.raw[(y * w + x) * bpp];
    if (got < lo || got > hi) { console.error(`${t}: Y ${got}`); process.exit(1); }
  }
  else if (t.startsWith('mem:')) {
    // mem:ADDR:LEN (the #127 hunt, 2026-12-04; probe only, reads nothing but the camera's own tables): prints LEN bytes
    // at ADDR as hex, then the LEN/4 little-endian words. Both hex. Used for the GUI layer tables (GUI_BUFFER_TABLES
    // 0x62b8f704 / 0c / 14 per GUI layer, the front/back byte at 0x6036faac),
    // an OSD record (16 B: base, kind, stride, height)
    // and a plane's palette array (4 B per color).
    const [at, n] = t.slice(4).split(':').map((x) => parseInt(x, 16));
    const bb = Buffer.from(rd(at >>> 0, n));
    console.error('MEM', at.toString(16), n.toString(16), bb.toString('hex'));
    console.error('MEMW', at.toString(16), Array.from({ length: n / 4 }, (_, i) => bb.readUInt32LE(4 * i).toString(16)).join(' '));
  }
  else if (t.startsWith('eng:')) {
    // eng:N (the #127 hunt, 2026-12-05; probe only, reads the emulator's own OSD engine debug window): what the engine
    // actually EXECUTED recently - one row per command (seq, the source address, word count, result, then the command
    // words, where word0 & 0xff is 10 fill / 20 copy / 30 bitmap / 40 lut) - and every error it recorded (the engine
    // silently drops a command it refuses: GUARD, DMA_RANGE, COLOR_HIGH, DEPTH, SIZE_4096). Shows whether a draw of ours
    // reached the command list at all, and if it was refused and why. See src/dev/engine.mjs cmdFill.
    const n = t.length > 4 ? parseInt(t.slice(4), 10) : 12;
    let rows = [], errs = [];
    try { rows = lab.engine.exec_log(); } catch (e) { console.error('ENG rows threw', e.message); }
    try { errs = lab.engine.errors(); } catch (e) { console.error('ENG errs threw', e.message); }
    console.error('ENG', 'cmds', lab.engine.exec_total(), 'errs', lab.engine.error_total());
    for (const r of rows.slice(-n)) console.error('CMD', r[1].toString(16), 'n', r[2], 'res', r[3],
      r.slice(4).map((x) => x.toString(16).padStart(8, '0')).join(' '));
    for (const e of errs.slice(-14)) console.error('ERR', e.name, 'pc', e.pc.toString(16), 'arg', (e.arg >>> 0).toString(16),
      'val', (e.value >>> 0).toString(16), (e.words || []).map((x) => (x >>> 0).toString(16).padStart(8, '0')).join(' '));
  }
  else if (t.startsWith('rectf:')) {
    // rectf:X,Y,W,H,C,PLANE,REC (the #127 hunt, 2026-12-05; probe only, no firmware code): the camera's own
    // GPI_DRAW_OSD_RECTANGLE call direct through the harness's call(), no drawing() bracket - a bracket cannot run
    // while the live-view engine is alive (its own error log trips outside_brackets). REC is the record's address
    // (from the GUI layer's buffer table, read with mem:), C the palette index of plane PLANE. Then px: reads the
    // composed pixels: what a fill of ours on the shooting screen would look like.
    const [x, y, wd, ht, col, plane, rec] = t.slice(6).split(',').map((v, i) => i === 6 ? parseInt(v, 16) >>> 0 : Number(v));
    const stk = Buffer.alloc(12);
    stk.writeUInt32LE(ht >>> 0, 0); stk.writeUInt32LE(col >>> 0, 4); stk.writeUInt32LE(plane >>> 0, 8);
    try { const r = lab.call(OSD_RECT, { d0: x, d1: y, a0: rec, a1: wd }, stk); console.error('RECTF', t, 'd0', (r.d0 >>> 0).toString(16)); }
    catch (e) { console.error('RECTF', t, 'threw', e.message); }
  }
  else if (t.startsWith('linef:')) {
    // linef:X,Y,W,H,C,PLANE,BUF (the #127 hunt, 2026-12-05; probe only, no firmware code): one stroke through the camera's
    // own GPI_DRAW_OSD_LINE inside a drawing() bracket, as om-emu's lab.line does. The bracket matters: a bare
    // lab.call(GPI_DRAW_OSD_LINE) of the same arguments (run44) returns 0 and writes NO canvas byte - outside a bracket
    // the port's request never reaches the command list (its engine log stays empty), so the same call inside the
    // firmware's own drawing sequence and outside it behave completely differently.
    const [x, y, wd, ht, col, plane, buf] = t.slice(6).split(',').map(Number);
    drain();
    let st = null;
    try { st = lab.drawing_enter(); lab.line(x, y, wd, ht, col, plane, buf); lab.drawing_exit(st); }
    catch (e) { if (st) try { lab.drawing_exit(st, e); } catch (e2) {} console.error('LINEF', t, 'bracket threw', e.message.slice(0, 80)); }
    const stk = Buffer.alloc(12);
    stk.writeUInt32LE(ht >>> 0, 0); stk.writeUInt32LE(col >>> 0, 4); stk.writeUInt32LE(plane >>> 0, 8);
    try { const r = lab.call(OSD_LINE, { d0: x, d1: y, a0: buf >>> 0, a1: wd }, stk); console.error('LINEF', t, 'bare d0', (r.d0 >>> 0).toString(16)); }
    catch (e) { console.error('LINEF', t, 'bare threw', e.message); }
  }
  else if (t.startsWith('cmds:')) {
    // cmds:N (the #127 hunt, 2026-12-05; probe only, reads only): the OSD engine's own PERSISTENT execution ring - om-emu
    // dev/engine.mjs recordExec writes 64 B per executed command (seq, the command's source address, word count, result,
    // then the command words) at DBG_EXEC_LOG 0x1000 and EXEC_TOTAL counts them since boot, so this survives the per-frame
    // clear that made run25's / run44's eng: window nearly useless. Every draw the camera really issues appears here: a
    // fill is word0 & 0xff == 10 with its palette index in w1, and the destination, stride and size come out of w0 / w2 /
    // w3 (decoded in the probe script); result != 0 names the check that refused it, repeated by the error ring below.
    const n = t.length > 5 ? Math.min(parseInt(t.slice(5), 10), 96) : 24;
    let rows = [], tot = 0, etot = 0, errs = [];
    try { tot = lab.engine.exec_total(); rows = lab.engine.exec_log(); } catch (e) { console.error('CMDS exec_log threw', e.message); }
    try { etot = lab.engine.error_total(); errs = lab.engine.errors(); } catch (e) { console.error('CMDS errors threw', e.message); }
    console.error('CMDS', 'total', tot, 'errors', etot);
    for (const r of rows.slice(-n)) console.error('CMD', r[0], 'src', (r[1] >>> 0).toString(16), 'n', r[2], 'res', r[3],
      'kind', r[4] & 0xff, r.slice(4, 4 + r[2]).map((x) => (x >>> 0).toString(16).padStart(8, '0')).join(' '));
    for (const e of errs.slice(-10)) console.error('ERR', e.name, 'pc', (e.pc >>> 0).toString(16), 'arg', (e.arg >>> 0).toString(16),
      'val', (e.value >>> 0).toString(16), (e.words || []).map((x) => (x >>> 0).toString(16).padStart(8, '0')).join(' '));
  }
  else if (t.startsWith('draw:')) {
    // draw:N (the #127 hunt, 2026-12-06; probe only, reads only): the emulator's own GPI call log - om-emu lab/menu.mjs
    // `draw_log` / `menu_draws()`: EVERY drawing call the firmware itself makes, in the order it made it, with the
    // record, color index, GUI layer and geometry (`op: rect` a filled rect, `op: text` the string and its box, `op
    // copy` a blit, `op: bitmap` an image). The OSD engine's command ring (`cmds:`) stays nearly empty in a live-view
    // session (2026-12-06 run28: `CMDS total 1` at a shooting screen with the border on), so THIS log, not the ring,
    // is where the camera's real per-frame drawing sequence - and the COLOR page's swatches - can be read.
    const n = t.length > 5 ? Math.min(parseInt(t.slice(5), 10) || 40, 400) : 40;
    const dl = lab.draw_log || [];
    const ops = dl.reduce((a, d) => (a[d.op] = (a[d.op] || 0) + 1, a), {});
    console.error('DRAWS', 'total', dl.length, 'since page open', dl.length - (lab.menu_draw_first || 0), 'ops',
      JSON.stringify(ops));
    // only the drawing ops: `message` / `exec_start` / `exec_end` / `gpiUpdateDisplay` / the palette notes are events,
    // they flood the window and say nothing about geometry.
    const DROPS = new Set(['message', 'exec_start', 'exec_end', 'gpiUpdateDisplay', 'palette pending', 'palette kind']);
    const drawn = dl.filter((d) => !DROPS.has(d.op));
    console.error('DRAWS', 'drawing rows', drawn.length, 'shown', Math.min(n, drawn.length));
    for (const d of drawn.slice(-n)) console.error('DRAW', JSON.stringify(d).slice(0, 240));
  }
  else if (t.startsWith('recs:')) {
    // recs: (the #127 hunt, 2026-12-05; probe only): indexes the emulator's own OSD record table (om-emu lab/osd.mjs
    // REGISTRY 0x62b26528, 8 B per entry: record address + kind), which is what `fill:` / `linef:` take as BUF. Maps
    // them to the addresses the GUI layer table names (0x62b77c34 .. 0x62b77c9c) so the right slot is picked.
    console.error('RECS', lab.records.map((r, i) => `${i}:${(r >>> 0).toString(16)}`).join(' '));
  }
  else if (t.startsWith('stats:')) {
    // #127 (2026-12-05, probe only): the emulator's own work counters (om-emu machine.mjs stats): insns = CPU
    // instructions, engineMs / composeMs = the OSD engine's and the VSC's host time. Used around N `wait`s to get the
    // per-frame cost of our band versus stock (the emulator's timing is its own, not the camera's: it ranks the work, it
    // does not measure a frame budget).
    const st = lab.sim.m.stats;
    console.error('STATS', t, JSON.stringify({ insns: st.insns, guestMs: st.guestMs, engineMs: st.engineMs, composeMs: st.composeMs, steps: st.steps }));
  }
  else if (t.startsWith('fill:')) {
    // fill:X,Y,W,H,C,PLANE,BUF (the #127 hunt, 2026-12-04; probe only, no firmware code): paints one solid rect through
    // the camera's own GPI_DRAW_OSD_RECTANGLE (0x610f74e6) inside a drawing() bracket, exactly as om-emu's display
    // demo_gui does: C is the palette index of plane PLANE (GUI layer L draws on plane (L + 1) % 3), BUF the record's
    // slot in lab.records. Shows what that draw would do on the shooting screen before any of our code is written.
    // 2026-12-06: the bracket's throw was outside_brackets() tripping on the SESSION'S OWN leftover error log (a
    // firmware error entry from the play session, not from our draw): draining it first (what outside_brackets itself
    // does before it throws) is what lets the bracket open mid-session, so the fill result is readable now.
    const [x, y, wd, ht, col, plane, buf] = t.slice(5).split(',').map(Number);
    drain();
    let st = null;
    try { st = lab.drawing_enter(); lab.rectangle(x, y, wd, ht, col, plane, buf); lab.drawing_exit(st); }
    catch (e) { if (st) try { lab.drawing_exit(st, e); } catch (e2) {} console.error('FILL', t, 'threw', e.message.slice(0, 400)); }
  }
  else if (t.startsWith('outl:')) {
    // outl:X,Y,W,H,LINE,C,PLANE,BUF (the #127 hunt, 2026-12-06; probe only, no firmware code): the OSD engine's own
    // rectangle request, built by om-emu's lab.outline: pack('<IBxHHHHHBB', record, plane, x, y, w, h, line, color, 0)
    // -> EXEC_RECT (0x51012b5d mapped). Unlike the two GPI ports this call carries its record itself, so no frame slot
    // is involved: LINE is the request's line byte (the field the grid's 68 B line lookup 0x611c78c7 fills), so a
    // thicker value is exactly the band idea, and cmds: afterwards shows the row the engine executed and where it landed.
    const [x, y, wd, ht, ln, col, plane, buf] = t.slice(5).split(',').map(Number);
    drain();
    let st = null;
    try { st = lab.drawing_enter(); lab.outline(x, y, wd, ht, ln, col, plane, buf); lab.drawing_exit(st); }
    catch (e) { if (st) try { lab.drawing_exit(st, e); } catch (e2) {} console.error('OUTL', t, 'threw', e.message.slice(0, 400)); }
  }
  else if (t.startsWith('surf:')) {
    // surf: (the #127 hunt, 2026-12-06; probe only, reads only): the lab's OSD record table as slot:base/kind/size, so
    // bank: and outl: can name the buffer the camera's own grid line paints into (kind 2's two records).
    console.error('SURF', lab.surfaces.map((x, i) => `${i}:${(x.base >>> 0).toString(16)}/k${x.kind}/${x.stride}x${x.height}`).join(' '));
  }
  else if (t.startsWith('pal:')) {
    // pal:N,COUNT (the #127 hunt, 2026-12-06; probe only, reads only): the GUI palette color arrays as the camera
    // leaves them in RAM after GPI_SET_PALETTE (osd.mjs PALETTE_ARRAYS: plane 0 = 0x62b275e1, 1 = 0x62b26de1,
    // 2 = 0x62b265e1; the display lab pairs them with palettes 62/63/61 for GUI layers 0/1/2). One u32 per index,
    // 0xAARRGGBB: the top byte is the blend alpha (the firmware's own getter does `and 0xff000000; lsr 24; mul 80`
    // into a blend table), so an alpha below ff is exactly the semi-transparent entry the translucent band wants -
    // this also settles which index is white and which is black on a running camera instead of from the ROM table
    // (whose palette entries are all zero: the camera builds them at run time).
    const [pi, cnt] = t.slice(4).split(',').map((x) => parseInt(x, 10));
    const ARR = [0x62b275e1, 0x62b26de1, 0x62b265e1][pi];
    const w = [];
    for (let i = 0; i < cnt; i++) w.push(u32(ARR + 4 * i));
    const trans = w.map((c, i) => [i, c]).filter(([, c]) => (c >>> 24) !== 0).map(([i, c]) => `${i}:${(c >>> 24).toString(16)}${(c & 0xffffff).toString(16).padStart(6, '0')}`);
    console.error('PAL', pi, 'opaque/other', w.map((c, i) => `${i}:${c.toString(16).padStart(8, '0')}`).join(' '));
    console.error('PALA', pi, 'nonzero alpha', trans.join(' '));
  }
  // No guipal: verb (the #127 hunt, 2026-12-06): the display lab builds its GUI palettes with osdfmt's gui_palette
  // (image, pid) from the ROM table 0x603708EC, whose entries are zero for pids 62 / 63, so that route cannot show a
  // running session's colors; read the plane arrays (0x62b78cbd / 0x62b784bd / 0x62b77cbd, 4 B per color) with mem:.
  else if (t.startsWith('bank:')) {
    // bank:BUF,X,Y,LEN (the #127 hunt, 2026-12-06; probe only, reads only): LEN raw canvas bytes at surfaces[BUF].base +
    // Y * stride + X, so a draw of ours and stock's grid line can be compared in the same bank, byte for byte.
    const [buf, x, y, len] = t.slice(5).split(',').map(Number);
    const sfc = lab.surfaces[buf >>> 0];
    console.error('BANK', t, Buffer.from(lab.sim.read((sfc.base + y * sfc.stride + x) >>> 0, len)).toString('hex'));
  }
  else if (t.startsWith('expect:gui:')) {
    // expect:gui:NAME ends the run with exit 1 unless the GUI state's name ends with NAME.
    const got = String(lab.state_names.get(lab.state()) ?? lab.state());
    if (!got.endsWith(t.slice(11))) { console.error(`expect:gui: ${got}, not ${t.slice(11)}`); process.exit(1); }
  }
  else if (t.startsWith('keep:')) {
    // keep:ENTRY:EXIT:REG ends the run with exit 1 if REG at EXIT differs from REG at the last ENTRY (hex PCs): a
    // callee-saved register the function must give back. expect:kept checks that EXIT was reached at least once.
    const [entry, exit, reg] = t.slice(5).split(':'), E = parseInt(entry, 16) >>> 0, X = parseInt(exit, 16) >>> 0;
    const dk = Debugger.attach(lab.sim, { lab }); let held = null;
    dk.traceExec((r) => {
      const v = dk.regs()[reg] >>> 0;
      if (r.pc === E) held = v;
      else if (held !== null) { if (v !== held) { console.error(`keep ${reg}: ${v.toString(16)} at ${exit}, not ${held.toString(16)}`); process.exit(1); } kept++; held = null; }
    }, { pcs: [E, X] });
  }
  else if (t.startsWith('atmem:')) {
    // atmem:PC:REG+OFF*+OFF...=HEX (fwver, 2026-11-18) ends the run with exit 1 if, when the code reaches PC (hex), the
    // bytes at REG (a register's value), then expect:mem's chain (OFF* reads the word at + OFF, OFF adds; hex), are
    // not HEX. Several atmem: tokens add up (om-emu has one exec trace: not with hit: / count: / keep: in a run).
    // expect:atmem ends it with exit 1 unless the code reached a checked PC since.
    const i = t.indexOf(':', 6), pc = t.slice(6, i), [where, hex] = t.slice(i + 1).split('='), [reg, ...offs] = where.split('+');
    const A = (globalThis.__am ??= { checks: [], n: 0, d: Debugger.attach(lab.sim, { lab }) });
    A.checks.push({ pc: parseInt(pc, 16) >>> 0, reg, offs, hex: hex.toLowerCase(), where });
    A.d.traceExec((r) => {
      for (const c of A.checks) {
        if (c.pc !== (r.pc >>> 0)) continue;
        let at = A.d.regs()[c.reg] >>> 0;
        for (const o of c.offs) at = o.endsWith('*') ? u32((at + parseInt(o, 16)) >>> 0) : (at + parseInt(o, 16)) >>> 0;
        const got = Buffer.from(rd(at, c.hex.length / 2)).toString('hex');
        if (got !== c.hex) { console.error(`atmem ${c.pc.toString(16)} ${c.where}: ${got}, not ${c.hex}`); process.exit(1); }
      }
      A.n++;
    }, { pcs: [...new Set(A.checks.map((c) => c.pc))] });
  }
  else if (t === 'expect:atmem') { const A = globalThis.__am; if (!A || !A.n) { console.error('expect:atmem: no atmem: PC reached'); process.exit(1); } A.n = 0; }
  else if (t.startsWith('expect:ink:') || t.startsWith('expect:noink:')) {
    // expect:ink:X,Y,X2,Y2 / expect:noink:X,Y,X2,Y2 (fwver): the rear screen drawn as shot: draws it; ends the run with
    // exit 1 unless some pixel of the box from (X, Y) to (X2, Y2) differs from its top-left one / none does.
    const ink = t.startsWith('expect:ink:'), [x, y, x2, y2] = t.slice(ink ? 11 : 13).split(',').map(Number);
    s.scene_frame(); s.a15_apply(DEV); const comp = lab.compose(DEV, true, true);
    const w = comp.header.width, px = comp.raw, bpp = px.length / (w * comp.header.height);
    const at = (X, Y) => Buffer.from(px.slice((Y * w + X) * bpp, (Y * w + X) * bpp + 3)).toString('hex');
    let found = false;
    for (let Y = y; Y <= y2 && !found; Y++) for (let X = x; X <= x2 && !found; X++) found = at(X, Y) !== at(x, y);
    if (found !== ink) { console.error(`${t}: ${found ? 'ink' : 'no ink'}`); process.exit(1); }
  }
  else if (t.startsWith('wcount:')) {
    // wcount:MGR:IDS:K counts the settings manager's (MGR, hex) calls for COLOR K's 18 settings, their ids from the
    // table at IDS (hex, pf_ids: u16 base, u8 step per COLOR, u8 record offset), and notes their values now (getv).
    // expect:wcount ends the run with exit 1 unless the calls equal the settings whose value changed since.
    const [mgr, tab, k] = t.slice(7).split(':'), K = Number(k);
    const ids = [...Array(18).keys()].map((i) => { const a = (parseInt(tab, 16) + 4 * i) >>> 0; return u16(a) + rd(a + 2, 1)[0] * K; });
    const set = new Set(ids), dw = Debugger.attach(lab.sim, { lab });
    globalThis.__wc = { ids, before: ids.map(getv), n: 0, dw };
    dw.traceExec(() => { if (set.has(dw.regs().d0 >>> 0)) globalThis.__wc.n++; }, { pcs: [parseInt(mgr, 16) >>> 0] });
  }
  else if (t === 'expect:wcount') {
    const wc = globalThis.__wc; wc.dw.traceExec(null);
    const after = wc.ids.map(getv), changed = after.filter((v, i) => v !== wc.before[i]).length;
    console.log(`wcount: ${wc.n} writes, ${changed} changed`);
    if (wc.n !== changed) { console.error(`expect:wcount: ${wc.n} writes, ${changed} values changed`); process.exit(1); }
  }
  else if (t.startsWith('mids:')) {
    // mids:PC (hex) notes d0 each time the code reaches PC. expect:mids:ID,... (decimal) ends the run with exit 1
    // unless the d0s noted since are those ids, in that order.
    const dm = Debugger.attach(lab.sim, { lab });
    globalThis.__mids = { ids: [], dm };
    dm.traceExec(() => { globalThis.__mids.ids.push(dm.regs().d0 >>> 0); }, { pcs: [parseInt(t.slice(5), 16) >>> 0] });
  }
  else if (t.startsWith('expect:mids:')) {
    const mi = globalThis.__mids, got = mi.ids.join(',');
    mi.dm.traceExec(null);
    console.log(`mids: ${got}`);
    if (got !== t.slice(12)) { console.error(`expect:mids: ${got}, not ${t.slice(12)}`); process.exit(1); }
  }
  else if (t.startsWith('fhash:')) {
    // fhash:NAME notes the screen's hash (as shot: composes a fresh frame). expect:fsame:A:B / expect:fdiff:A:B end the
    // run with exit 1 unless the frames noted as A and B are the same / differ.
    s.scene_frame(); s.a15_apply(DEV);
    const h = (globalThis.__fh ??= {})[t.slice(6)] = createHash('sha256').update(lab.compose(DEV, true, true).raw).digest('hex');
    console.log('FHASH', t.slice(6), h);
  }
  else if (t.startsWith('expect:fsame:') || t.startsWith('expect:fdiff:')) {
    const [a, b] = t.slice(13).split(':'), fh = globalThis.__fh || {}, same = fh[a] === fh[b];
    if (!fh[a] || !fh[b] || same !== t.startsWith('expect:fsame:')) { console.error(`${t}: ${fh[a]} ${fh[b]}`); process.exit(1); }
  }
  else if (t === 'expect:kept') { if (!kept) { console.error('expect:kept: no keep: check ran'); process.exit(1); } }
  else if (t.startsWith('expect:p:')) {
    // expect:p:OFF=HEX: as expect:mem at P + OFF (OFF decimal, as pokep:), e.g. expect:p:82=03 = COLOR 1's slot +50
    const [o, hex] = t.slice(9).split('='), at = (POOL + u16(STATE) - 1 + parseInt(o, 10)) >>> 0;
    const got = Buffer.from(rd(at, hex.length / 2)).toString('hex');
    if (got !== hex.toLowerCase()) { console.error(`expect:p ${o}: ${got}, not ${hex}`); process.exit(1); }
  }
  else if (t.startsWith('hit:')) {
    // hit:PC:REG=V,... counts each time the code reaches PC (hex) with each REG = V (decimal). expect:hit fails if
    // none did.
    const [pc, cond] = t.slice(4).split(':'), P = parseInt(pc, 16) >>> 0;
    const want = cond.split(',').map((kv) => { const [reg, v] = kv.split('='); return [reg, parseInt(v, 10) >>> 0]; });
    const dh = Debugger.attach(lab.sim, { lab });
    dh.traceExec(() => { const g = dh.regs(); if (want.every(([reg, v]) => (g[reg] >>> 0) === v)) hits_n++; }, { pcs: [P] });
  }
  else if (t === 'expect:hit') { if (!hits_n) { console.error('expect:hit: no hit: match'); process.exit(1); } }
  else if (t === 'expect:nohit') { if (hits_n) { console.error(`expect:nohit: ${hits_n} hit: matches`); process.exit(1); } }
  else if (t.startsWith('last:') || t.startsWith('expect:last:')) {
    // last:PC (separate WB shifts) notes, from here, d0 each time the code reaches PC (hex), by its d1;
    // expect:last:PC:D1=V ends the run with exit 1 unless the last d0 noted with d1 = D1 (decimal) is V (signed
    // decimal; "none" when there was none). At fw_gv: d1 = a stills fine-tune id - 1580, d0 = the film's shift the
    // camera's screen was given for it.
    const ex = t.startsWith('expect:'), [pc, rest] = t.slice(ex ? 12 : 5).split(':'), PC = parseInt(pc, 16) >>> 0;
    let c = lasts.get(PC);
    if (!c) { c = new Map(); lasts.set(PC, c); Debugger.attach(lab.sim, { lab }).traceExec((r) => { c.set(r.d1 | 0, r.d0 | 0); lastsN++; }, { pcs: [PC] }); }
    if (ex) { const [d1, want] = rest.split('='), got = c.has(parseInt(d1, 10)) ? String(c.get(parseInt(d1, 10))) : 'none';
      if (got !== want) { console.error(`expect:last ${pc} ${d1}: ${got}, not ${want}`); process.exit(1); } }
    else c.clear();
  }
  else if (t.startsWith('expect:isdef:')) {
    // expect:isdef:FN:ID=V ends the run with exit 1 unless FN (hex, an "is at default" entered as the stock one,
    // `call FN,[d2,d3,a2],24`, d0 id -> d0 1 default) answers V (0 or 1) for ID (hex): a row's '*' is V = 0.
    const [fn, kv] = t.slice(13).split(':'), [id, want] = kv.split('='), FN = parseInt(fn, 16) >>> 0, idn = parseInt(id, 16);
    const dd = Debugger.attach(lab.sim, { lab }), saved = dd.m.getRegs().slice();
    const sp = (saved[8] - 0x800) & ~3, stub = sp - 0x100, call_at = stub + 6, rel = (FN - call_at) | 0;
    dd.write(stub, new Uint8Array([0xfc, 0xcc, idn & 255, idn >> 8 & 255, 0, 0, 0xdd, rel & 255, rel >> 8 & 255, rel >> 16 & 255, rel >>> 24, 0xe0, 0x18, 0xcb, 0xcb]));
    const r = saved.slice(); r[9] = stub >>> 0; r[8] = sp >>> 0; r[14] = 0; dd.m.setRegs(r);
    let n = 0; while ((dd.m.getRegs()[9] >>> 0) !== ((call_at + 7) >>> 0) && n < 5000000) { dd.m.step(); n++; }
    const got = n >= 5000000 ? 'X' : String(dd.m.getRegs()[0] | 0); dd.m.setRegs(saved);
    if (got !== want) { console.error(`expect:isdef ${id}: ${got}, not ${want}`); process.exit(1); }
  }
  else if (t.startsWith('count:')) {
    // count:PC:D0 (v0.30.4, #72) counts, from here, how often the code reaches PC (hex) with d0 = D0 (hex; * any d0);
    // expect:count:PC=N ends the run with exit 1 unless that count is N (decimal); PC=N..M accepts N to M (crop
    // built-in 7: a count that one more screen update can reach on a build whose code moved). count: again starts it over.
    const [pc, d0] = t.slice(6).split(':'), PC = parseInt(pc, 16) >>> 0;
    let c = counts.get(PC);
    if (!c) { c = { n: 0 }; counts.set(PC, c); }
    c.any = d0 === '*'; c.d0 = c.any ? 0 : parseInt(d0, 16) >>> 0; c.n = 0;
    const pcs = [...counts.keys()];                     // every counted pc rides one attach (see the note above)
    if (pcs.join(',') !== countPcs.join(',')) {
      countPcs = pcs;
      Debugger.attach(lab.sim, { lab }).traceExec((r) => {
        const x = counts.get(r.pc >>> 0); if (!x) return;
        x.last = r;                                            // the registers of the most recent arrival (tally: prints)
        if (x.any || (r.d0 >>> 0) === x.d0) x.n++;
      }, { pcs });
    }
  }
  else if (t.startsWith('tally:')) {
    // tally:PC[,PC...] (the #127 hunt, 2026-12-06; probe only, reads nothing but the counters): prints how often the
    // code reached each PC since its last count: reset. Which of the grid helper's call sites (its LINE call 0x610f6640,
    // its RECT call 0x610f66da, its front/back read 0x610f66bd) run per frame is what decides where the band's code
    // can live, and counting costs no firmware change at all.
    for (const pc of t.slice(6).split(',')) {
      const P = parseInt(pc, 16) >>> 0, c = counts.get(P);
      console.error('TALLY', P.toString(16), c ? String(c.n) : 'not counted',
        c && c.last ? Object.entries(c.last).filter(([k2]) => k2 !== 'insns').map(([k2, v]) => `${k2}=${(v >>> 0).toString(16)}`).join(' ') : '');
    }
  }
  else if (t.startsWith('expect:count:')) {
    const [pc, want] = t.slice(13).split('='), c = counts.get(parseInt(pc, 16) >>> 0), got = c ? String(c.n) : 'not counted';
    const [lo, hi = lo] = want.split('..');
    if (!c || !(c.n >= Number(lo) && c.n <= Number(hi))) { console.error(`expect:count ${pc}: ${got}, not ${want}`); process.exit(1); }
  }
  else if (t === 'strpoke') {
    const dd = Debugger.attach(lab.sim, { lab });
    for (const [a, txt] of JSON.parse(process.env.STRPOKE)) dd.write(parseInt(a, 16) >>> 0, Uint8Array.from(Buffer.from(txt, 'utf16le')));
  }
  else if (t === 'strtest') {
    const ids = process.env.STRIDS.split(',').map(Number), st = u16(STATE), P = (POOL + st - 1) >>> 0;
    const tab = u32((0x603794a0 + 4 * rd(0x6036f980, 1)[0]) >>> 0); const dd = Debugger.attach(lab.sim, { lab });
    let at = P + 720; const info = [];
    for (const id of ids) {
      const old = u32(tab + 4 * id), b = rd(old, 2), wide = b[1] === 0;
      const txt = 'T' + id; const enc = wide ? Buffer.from(txt + '\0', 'utf16le') : Buffer.from(txt + '\0', 'latin1');
      dd.write(at >>> 0, Uint8Array.from(enc)); dd.write((tab + 4 * id) >>> 0, Uint8Array.from([at & 255, at >> 8 & 255, at >> 16 & 255, at >>> 24]));
      info.push([id, old.toString(16), wide]); at += enc.length + 2;
    }
    console.log('STRTEST', JSON.stringify(info));
  }
  else if (t === 'malloctest') {
    const dd = Debugger.attach(lab.sim, { lab }); const saved = dd.m.getRegs().slice(); const res = [];
    const sp = ((saved[8] - 0x800) & ~3) >>> 0, stub = (sp - 0x7000) >>> 0;
    for (const n of process.env.MSIZES.split(',').map(Number)) {
      const rel = (0x60024068 - (stub + 6)) | 0;
      dd.write(stub, Uint8Array.from([0xfc, 0xcc, n & 255, n >> 8 & 255, n >> 16 & 255, 0, 0xdd, rel & 255, rel >> 8 & 255, rel >> 16 & 255, rel >>> 24 & 255, 0x00, 0x04, 0xcb, 0xcb]));
      const r = saved.slice(); r[9] = stub; r[8] = sp; r[14] = 0; dd.m.setRegs(r);
      let k = 0; while ((dd.m.getRegs()[9] >>> 0) !== stub + 13 && k < 500000) { dd.m.step(); k++; }
      res.push([n, (dd.m.getRegs()[4] >>> 0).toString(16), k]);
    }
    dd.m.setRegs(saved); console.log('MALLOC', JSON.stringify(res));
  }
  else if (t === 'ncall') {   // a call's count: PCs, each one's hits before the stop in its result's count
    // a call's cost {own: [[lo, hi], ...], flush, lock, unlock}: its result's cost has the instructions run in own, the
    // uncached and bus window loads / stores, the FLUSH calls and the longest LOCK (research/perf/emu_perf.py)
    const spec = JSON.parse(fs.readFileSync(process.env.NCALL, 'utf8')), out = [];
    const dd = Debugger.attach(lab.sim, { lab }); const saved = dd.m.getRegs().slice();
    const st = u16(STATE), P = (POOL + st - 1) >>> 0;
    const SP = ((saved[8] - 0x800) & ~3) >>> 0, B = ((SP - 0x6000) & ~0xff) >>> 0;
    // better grain g2c: W(addr) in an expression reads the word there (e.g. the code block: W(P+692) + an offset)
    const ev = (x) => (typeof x === 'number' ? x : Function('P', 'SP', 'B', 'W', 'return (' + x + ')')(P, SP, B, u32)) >>> 0;
    const RN = ['d0', 'd1', 'd2', 'd3', 'a0', 'a1', 'a2', 'a3', 'sp', 'pc', 'psw', 'mdr'];
    for (const cs of spec) {
      for (const [a, hex] of cs.mem || []) { if (hex.startsWith('=')) { const v = ev(hex.slice(1)); dd.write(ev(a), Uint8Array.from([v & 255, v >> 8 & 255, v >> 16 & 255, v >>> 24])); } else dd.write(ev(a), Uint8Array.from(Buffer.from(hex, 'hex'))); }
      const r = saved.slice(); r[14] = 0;
      for (const [k, v] of Object.entries(cs.regs || {})) r[RN.indexOf(k)] = ev(v);
      if (!cs.regs || cs.regs.sp === undefined) r[8] = SP;
      r[9] = ev(cs.pc); dd.m.setRegs(r);
      const stops = (cs.stop || []).map(ev), counts = (cs.count || []).map(ev), hit = counts.map(() => 0); let n = 0;
      const cost = cs.cost ? { own: 0, stackRef: 0, read: 0, write: 0, readBytes: 0, writeBytes: 0, winRead: 0, winWrite: 0, winBytes: 0, flush: 0, lock: 0, lockMax: 0, stack: 0 } : null;
      let own = [], lockAt = -1;
      const prof = cs.cost?.profile ? new Map() : null;   // cost.profile: instructions per pc
      if (cost) {
        own = cs.cost.own.map((range) => range.map(ev));
        const lo = r[8] - 0x1000, hi = r[8] + 0x100;   // the call's own stack: cached on the camera, uncached here
        dd.m.setWatchpoints([{ id: 0, lo: 0xa0000000, hi: 0xc0000000, kind: 3, stop: false }], { onLog: (w) => {
          if (w.addr >= lo && w.addr < hi) cost.stackRef++;
          else if (w.addr >= 0xb8000000) { cost[w.dir === 'r' ? 'winRead' : 'winWrite']++; cost.winBytes += w.size; }
          else if (w.dir === 'r') { cost.read++; cost.readBytes += w.size; } else { cost.write++; cost.writeBytes += w.size; }
        } });
      }
      if (cs.fast) {   // a whole run to the stop with interrupts off, not step by step: no count or cost (research/perf/sweep.py)
        dd.m.setRegs(r.map((v, i) => (i === 10 ? v & ~0x800 : v))); dd.m.setBreakpoints(stops);
        if (dd.m.cont({ budget: cs.max || 200000 }) === 'paused') { dd.m.halt(); n = cs.max || 200000; }
        dd.m.setBreakpoints([...lab.sim.breakpoints]);
      } else for (let pc; !stops.includes(pc = dd.m.getRegs()[9] >>> 0) && n < (cs.max || 200000); n++) {
        const i = counts.indexOf(pc); if (i >= 0) hit[i]++;
        if (cost) {
          const depth = r[8] - (dd.m.getRegs()[8] >>> 0); if (depth > cost.stack) { cost.stack = depth; cost.stackPc = pc.toString(16); }
          if (prof) prof.set(pc, (prof.get(pc) || 0) + 1);
          for (const [lo, hi] of own) if (pc >= lo && pc < hi) { cost.own++; break; }
          if (pc === cs.cost.flush) cost.flush++;
          else if (pc === cs.cost.lock) { cost.lock++; lockAt = n; }
          else if (pc === cs.cost.unlock && lockAt >= 0) { cost.lockMax = Math.max(cost.lockMax, n - lockAt); lockAt = -1; }
        }
        dd.m.step();
      }
      if (cost) dd.m.setWatchpoints([]);
      const g = dd.m.getRegs(), o = { name: cs.name, steps: n, regs: {}, mem: [], count: hit };
      if (cost) o.cost = cost;
      if (prof) o.profile = [...prof];
      RN.forEach((k, i) => { o.regs[k] = (g[i] >>> 0).toString(16); });
      for (const [a, len] of cs.read || []) { try { o.mem.push(Buffer.from(rd(ev(a), len)).toString('hex')); } catch (e) { o.mem.push('ERR ' + e.message.slice(0, 40)); } }
      for (const [a, hex] of cs.restore || []) dd.write(ev(a), Uint8Array.from(Buffer.from(hex, 'hex')));
      out.push(o);
    }
    dd.m.setRegs(saved); const rec = JSON.stringify({ step: log.length, P: P.toString(16), SP: SP.toString(16), B: B.toString(16), out }); if (process.env.NAPPEND) fs.appendFileSync(process.env.NOUT, rec + '\n'); else fs.writeFileSync(process.env.NOUT, rec);
  }
  else if (t === 'tonecall') {
    const TONE = parseInt(process.env.TONE, 16) >>> 0, NEXT = 0x60518fa4, res = [];
    const dd = Debugger.attach(lab.sim, { lab }); const saved = dd.m.getRegs().slice();
    const st = u16(STATE), P = POOL + st - 1;
    const w32 = (a, v) => dd.write(a >>> 0, new Uint8Array([v & 255, v >> 8 & 255, v >> 16 & 255, v >>> 24 & 255]));
    const sp = ((saved[8] - 0x800) & ~3) >>> 0, base = ((sp - 0x6000) & ~0xff) >>> 0, C = base, R = base + 0x100, O = base + 0x900, L = base + 0x2000;
    const ident = []; for (let k = 0; k < 256; k++) ident.push(Math.round(k * 1023 / 255));
    const cases = JSON.parse(process.env.TONECASES);
    for (const cs of cases) {
      const [B, W, c60, pre] = cs;
      dd.write(C, new Uint8Array(0x100)); dd.write(R, new Uint8Array(0x700)); dd.write(O, new Uint8Array(0x1200));
      w32(C + 4, R); w32(C + 12, O); w32(C + 60, c60); w32(R + 8, 0x000b0000); w32(O, 0x10000 | 0x5);
      const lb = new Uint8Array(512); ident.forEach((v, i) => { lb[2 * i] = v & 255; lb[2 * i + 1] = v >> 8; }); dd.write(L, lb);
      if (pre) { dd.write(O + 3832, lb); w32(O + 3828, O + 3832); } else w32(O + 3828, L);
      for (let k = 0; k < 4; k++) dd.write(P + 32 + 64 * k + 47, new Uint8Array([B & 255, W & 255]));
      const r = saved.slice(); r[3] = C >>> 0; r[0] = 0x11111111; r[1] = 0x22222222; r[2] = 0x33333333; r[5] = 0x55555555; r[6] = 0x66666666; r[7] = 0x77777777; r[11] = 0x12345678; r[9] = TONE; r[8] = sp >>> 0; r[14] = 0; dd.m.setRegs(r);
      let n = 0; while ((dd.m.getRegs()[9] >>> 0) !== NEXT && n < 200000) { dd.m.step(); n++; }
      const g = dd.m.getRegs(); const lut = []; const ob = rd(O + 3832, 512); for (let i = 0; i < 256; i++) lut.push(ob[2 * i] | ob[2 * i + 1] << 8);
      res.push({ B, W, c60, pre, steps: n, regs: [g[0], g[1], g[2], g[3], g[4], g[5], g[6], g[7], g[8], g[11]].map((x) => (x >>> 0).toString(16)), ptr: (u32(O + 3828) - O) | 0, o0: u32(O).toString(16), lut });
    }
    for (let k = 0; k < 4; k++) dd.write(P + 32 + 64 * k + 47, new Uint8Array([0, 0]));
    dd.m.setRegs(saved); fs.writeFileSync(process.env.TONEOUT, JSON.stringify({ sp: sp.toString(16), C: C.toString(16), res }));
  }
  else if (t === 'wbcall') {
    const WB = parseInt(process.env.WBGET, 16) >>> 0, out = {};
    const dd = Debugger.attach(lab.sim, { lab }); const saved = dd.m.getRegs().slice();
    for (const key of [34041, 38521]) {
      const sp = (saved[8] - 0x800) & ~3, stub = sp - 0x100;            // REGS order: d0..a3, sp (8), pc (9), ... fault (14)
      const k = new Uint8Array([0xfc, 0xcc, key & 255, key >> 8 & 255, 0, 0]);
      const call_at = stub + 6 + 2 + 1, rel = (WB - call_at) | 0;
      const code = new Uint8Array([...k, 0x90, 0x00, 0x04, 0xdd, rel & 255, rel >> 8 & 255, rel >> 16 & 255, rel >>> 24, 0xc0, 0x0c, 0xcb, 0xcb]);
      dd.write(stub, code);
      const r = saved.slice(); r[9] = stub >>> 0; r[8] = sp >>> 0; r[14] = 0; dd.m.setRegs(r);
      let n = 0; while ((dd.m.getRegs()[9] >>> 0) !== ((call_at + 7) >>> 0) && n < 20000) { dd.m.step(); n++; }
      out[key] = { d0: dd.m.getRegs()[0] | 0, steps: n };
    }
    dd.m.setRegs(saved); console.log('WBCALL', JSON.stringify(out));
  }
  else if (t === 'vals') {                // the camera's own settings of COLOR1..4 through the getter 0x603f0111
    const out = [];
    const ids = (k) => [...Array(12).keys()].map((i) => 928 + 12 * k + i).concat([908 + k, 904 + k, 912 + k, 978 + 3 * k, 977 + 3 * k, 976 + 3 * k, 2197 + k, 2201 + k]);
    for (let k = 0; k < 4; k++) {
      const row = ids(k).map(getv);
      out.push('S ' + row.slice(0, 12).join(',') + ' | C' + row[12] + ' Sh' + row[13] + ' Sd' + row[14] + ' | ' + row.slice(15).join('/'));
    }
    console.log('VALS ' + JSON.stringify(out));
  }
  else if (t.startsWith('expect:val:')) {  // expect:val:ID=V ends the run with exit 1 unless setting ID reads V (decimal)
    const [id, v] = t.slice(11).split('=').map(Number), got = getv(id);
    if (got !== v) { console.error(`expect:val ${id}: ${got}, not ${v}`); process.exit(1); }
  }
  else if (t.startsWith('expect:cap:')) {
    // expect:cap:FN:KEY=V (#88) ends the run with exit 1 unless FN (hex, e.g. {wb_get}), called as the capture's WB
    // reads call the getter 0x60063380 (`mov KEY,d0; mov 0,a0; clr d1; call FN,[d2,d3],12`), answers V (decimal):
    // the A-B / G-M a photo gets (keys 34041 / 38521 for a preset WB, 7401 / 7417 for Auto)
    const [fn, kv] = t.slice(11).split(':'), [key, want] = kv.split('=').map(Number), FN = parseInt(fn, 16) >>> 0;
    const dd = Debugger.attach(lab.sim, { lab }), saved = dd.m.getRegs().slice();
    const sp = (saved[8] - 0x800) & ~3, stub = sp - 0x100, call_at = stub + 6 + 2 + 1, rel = (FN - call_at) | 0;
    dd.write(stub, new Uint8Array([0xfc, 0xcc, key & 255, key >> 8 & 255, 0, 0, 0x90, 0x00, 0x04, 0xdd, rel & 255,
      rel >> 8 & 255, rel >> 16 & 255, rel >>> 24, 0xc0, 0x0c, 0xcb, 0xcb]));
    const r = saved.slice(); r[9] = stub >>> 0; r[8] = sp >>> 0; r[14] = 0; dd.m.setRegs(r);
    let n = 0; while ((dd.m.getRegs()[9] >>> 0) !== ((call_at + 7) >>> 0) && n < 20000) { dd.m.step(); n++; }
    const got = n >= 20000 ? 'X' : dd.m.getRegs()[0] | 0; dd.m.setRegs(saved);
    if (got !== want) { console.error(`expect:cap ${key}: ${got}, not ${want}`); process.exit(1); }
  }
  else if (t.startsWith('getv:')) {        // getv:ID,... prints GETV {ID: value} for each setting (decimal ids; #88)
    const ids = t.slice(5).split(',').map(Number);
    console.log('GETV ' + curStep + ' ' + JSON.stringify(Object.fromEntries(ids.map((id) => [id, getv(id)]))));
  }
  else if (t.startsWith('mbytes:')) {      // mbytes:ADDR:LEN prints MBYTES ADDR hex, LEN bytes at ADDR (hex; decimal LEN; #99)
    const [ad, n] = t.slice(7).split(':'), at = parseInt(ad, 16) >>> 0;
    console.log('MBYTES ' + curStep + ' ' + ad + ' ' + Buffer.from(rd(at, Number(n))).toString('hex'));
  }
  else if (t.startsWith('pbytes:')) {      // pbytes:OFF:LEN prints PBYTES OFF hex, the bytes at P + OFF (decimal; #88)
    const [o, n] = t.slice(7).split(':').map(Number), at = (POOL + u16(STATE) - 1 + o) >>> 0;
    console.log('PBYTES ' + curStep + ' ' + o + ' ' + Buffer.from(rd(at, n)).toString('hex'));
  }
  else if (t === 'pmod') {                // '*' per COLOR: stock "profile changed?" 0x6129ba07 (our ed_pmod), d0 = picture mode
    const SG = 0x6129ba07, dd = Debugger.attach(lab.sim, { lab }), saved = dd.m.getRegs().slice(), out = [];
    for (const pm of [54, 55, 56, 64]) {
      const sp = (saved[8] - 0x800) & ~3, stub = sp - 0x100, call_at = stub + 6, rel = (SG - call_at) | 0;
      dd.write(stub, new Uint8Array([0xfc, 0xcc, pm, 0, 0, 0, 0xdd, rel & 255, rel >> 8 & 255, rel >> 16 & 255, rel >>> 24, 0xe0, 0x10, 0xcb, 0xcb]));
      const r = saved.slice(); r[9] = stub >>> 0; r[8] = sp >>> 0; r[14] = 0; dd.m.setRegs(r);
      let n = 0; while ((dd.m.getRegs()[9] >>> 0) !== ((call_at + 7) >>> 0) && n < 5000000) { dd.m.step(); n++; }
      out.push(n >= 5000000 ? 'X' : (dd.m.getRegs()[0] | 0) + ':' + n);
    }
    dd.m.setRegs(saved); console.log('PMOD ' + JSON.stringify(out));
  }
  else if (t.startsWith('dflt:')) {        // dflt:ADDR -> pf_dflt(id) for COLOR2 ids (d1)
    const SG = parseInt(t.slice(5), 16), dd = Debugger.attach(lab.sim, { lab }), saved = dd.m.getRegs().slice(), out = [];
    for (const id of (process.env.DIDS || '940,941,942,946,913,979,980,981,905,909').split(',').map(Number)) {
      const sp = (saved[8] - 0x800) & ~3, stub = sp - 0x100, call_at = stub + 6, rel = (SG - call_at) | 0;
      dd.write(stub, new Uint8Array([0xfc, 0xcc, id & 255, id >> 8, 0, 0, 0xdd, rel & 255, rel >> 8 & 255, rel >> 16 & 255, rel >>> 24, 0x90, 0x10, 0xcb, 0xcb]));
      const r = saved.slice(); r[9] = stub >>> 0; r[8] = sp >>> 0; r[14] = 0; dd.m.setRegs(r);
      let n = 0; while ((dd.m.getRegs()[9] >>> 0) !== ((call_at + 7) >>> 0) && n < 5000000) { dd.m.step(); n++; }
      out.push(id + '=' + (n >= 5000000 ? 'X' : dd.m.getRegs()[1] | 0));
    }
    dd.m.setRegs(saved); console.log('DFLT ' + JSON.stringify(out));
  }
  else if (t.startsWith('pokeb:')) {      // pokeb:ADDR=V writes one byte at an absolute address (hex), e.g. a flag of a simulation build
    const [a, v] = t.slice(6).split('='); lab.sim.write(parseInt(a, 16) >>> 0, Uint8Array.from([Number(v) & 255]));
  }
  else if (t.startsWith('pokep:')) {      // pokep:OFF=HEX,... writes bytes at P + OFF (decimal, or hex with 0x), e.g. pokep:685=01 sets the editor's dirty byte
    const P = POOL + u16(STATE) - 1; for (const kv of t.slice(6).split(',')) { const [o, hex] = kv.split('='); lab.sim.write((P + Number(o)) >>> 0, Uint8Array.from(Buffer.from(hex, 'hex'))); }
  }
  else if (t === 'poweroff') {           // the power lever off and the firmware's own power-off (om-emu H-POWER, S-SHUTDOWN); ends the run
    // om-emu 88e6502 cannot power off at the viewfinder (the stock firmware's power-off writes the RAM log to NAND om-emu
    // does not model): the eye leaves first, as it can before a real power-off
    if (DEV === 'evf') { s.display_input('eye', 0); s.camapp.pump(); DEV = 'tft'; s.idle_slice(lab.lab_time() + 500e6); }
    s.switch_input('power', 1 - s.bit_of('power')); const off = s.power_down(); log.push({ step: t, power_off: off ? true : null }); break;
  }
  else if (t.startsWith('tap:')) {        // tap:X:Y touches the rear screen at X,Y (pixels) for 150 ms
    const [x, y] = t.slice(4).split(':').map(Number); s.touch('down', x, y); s.idle_slice(lab.lab_time() + 150e6); s.touch('up', x, y);
  }
  else if (t.startsWith('hold:')) { const k = t.slice(5); s.key(k, 'down'); s.camapp.pump(); s.idle_slice(lab.lab_time() + 2000e6); s.key(k, 'up'); s.camapp.pump(); }
  // lenslock: the lens lock pin (om-emu's raw switch fw_121c, as its test_lens): the first one takes the lens off the
  // mount (a lens without contacts, as far as the camera knows), the next one puts it back
  else if (t === 'lenslock') { globalThis.__llps = (globalThis.__llps || 0) + 1; pl.apply({ type: 'key', id: 'fw_121c', action: 'down', t_wall: pl.wall(), seq: 9000 + globalThis.__llps }); s.idle_slice(lab.lab_time() + 800e6); }
  // KEY:down / KEY:up: a key held over the next tokens (s1:down ... s1:up = a held half-press)
  else if (/^\w+:(down|up)$/.test(t)) { const [k, d] = t.split(':'); s.key(k, d); s.camapp.pump(); }
  else if (t !== 'wait') {           // a key name; an unrecognised token is a probe typo, not a key (2026-12-06: a
  // token list joined character by character pressed p, x, :, digits... for a whole run, so say what the token was
  // instead of letting PlaySession.key's KeyError bury it)
    try { s.key(t, 'down'); } catch (e) { console.error('TOKEN', JSON.stringify(t), '- not a verb or a key;', e.message.slice(0, 300)); process.exit(1); }
    s.camapp.pump(); s.idle_slice(lab.lab_time() + 150e6); s.key(t, 'up'); s.camapp.pump(); }
  curStep = t; if (t === 'wait' || !SETTLE) s.idle_slice(lab.lab_time() + POST_NS); else settle(t); snap(t);
  if (wdbg) { if (t === 'down') wdbg.watch(WRANGE.split(',').map((r, i) => { const [lo, n] = r.split(':'); return { id: i, lo: parseInt(lo, 16), len: parseInt(n, 16), kind: process.env.WKIND || 'r', action: 'log' }; })); for (const r of wdbg.watchLog()) wlog.push({ step: t, id: r.id, pc: r.pc.toString(16), addr: (r.addr >>> 0).toString(16) }); }
}
const st = s.storage;
const nv = lab.store_log?.nvram;
fs.writeFileSync(OUT, JSON.stringify({ wlog, hits, log, card: st ? { mounted: st.mounted, files: st.files.length } : null, nvram: nv ? { loaded: [...nv.loaded], saves: nv.saves.length } : null }, null, 1));
if (SAVE && st) fs.writeFileSync(SAVE, cardImage(st.card));
// DUMPMEM=ADDR:LEN,... (hex) DUMPOUT=FILE: those bytes of memory at the end of the run, one after another
// (sd-card-loader: what the card body put into memory, against the build's own image)
if (process.env.DUMPMEM && process.env.DUMPOUT) {
  const parts = process.env.DUMPMEM.split(',').filter(Boolean).map((x) => { const [a, n] = x.split(':'); return rd(parseInt(a, 16) >>> 0, parseInt(n, 16)); });
  fs.writeFileSync(process.env.DUMPOUT, Buffer.concat(parts.map((b) => Buffer.from(b))));
}
