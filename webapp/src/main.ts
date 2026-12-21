import './style.css';
import './theme.css';
import libraryJson from './data/library.json';
import { type Problem } from './format';
import {
  KELVIN, NOTE_MAX, PACK_SCHEMA,
  parsePack, toneLimit, type FilmWb, type Look, type Pack, type Tone,
} from './pack';
import { History } from './history';
import { fromLibrary, libraryOrigin, resetLook } from './reset';
import { ASPECTS, cropRect, filmWbKelvin, lastHalation, renderLook, setHueSteps } from './preview';
import { makeZip } from './zip';
import { ISO_VALUES, applyFilmIsoBin, filmIsoBin, isoName, readFilmIsoBin } from './filmiso';
import { FILMS_BIN, FILMS_PARTS, filmsBin, filmsParts } from './filmsfile';
import { applyCurvesBin, curvesBin, readCurvesBin } from './curvesbin';
import { rrpreset } from './rapidraw';
import { c1Style, lightroomZip, lrProfilePreset } from './presetexport';
import { lrProfile } from './lrprofile';
import { previewToneLut } from './tone';
import { satAllValue, shiftSat } from './wheel';
import { collect, countBackup, decodeBackup, encodeBackup, restore, type Counts } from './backup';
import { STORE_SAVED, fromSaved, putSaved, readSaved, savedIndex, savedSourceOf, writeSaved } from './saved';
import { JobQueue, MAX_OWN, TILE_PX, fitSize, takeFiles } from './photos';
import { decodeTiff, isTiff, TiffError } from './tiff';
import { KEEP_PX, PhotoShelf, idbPhotoKV } from './photostore';
import { isRawName, MIN_PREVIEW, RawError, rawHead, type Gains, type RawHead, type RawPhoto } from './rawfile';
import { rawOpen, unpackAhead, unpackBeside } from './rawcache';
import { evLabel, exposed } from './exposure';
import { rawToRgba } from './rawlook';
import { isRecipe, lookFromRecipe } from './recipe';
import {
  BANK_SCHEMA, PHOTO_RE, COLORS, OM3, OM3_NAME_MAX, PER, lookFromPhotoCode, om3NameProblem, blankProfile, defaultBank, emptyBank, fromOldLookLab, parseBank, profilesBin, readProfiles,
  SHARP, sharpLabel, slowGrain, monoGrain, grainStrength, setGrainStrength, toOm3, validateBank, validateProfile, type Bank, type Fw, FW_NAME, bankMinFw, exportLook, minFw, v28Parts, recipeText,
} from './om3';
import { namesBin } from './om3names';
import { SPLIT_COLOURS, SPLIT_STEPS, fromSteps, toSteps, type Split } from './split';
import { CHANNELS, CURVE_MAX, CURVE_STEP, MIX_MAX, SWAP_NAMES, curveDelta, flatCurves, flatMix, hasCurves, hasMix, type Channel } from './curves';
import { CAMERA_FILMS, filmByName, filmLook, filmOf } from './om3films';
import { LIB_GROUPS, byName, librarySections } from './library';
import { parseLook } from './pack';
import { compareRows } from './compare';
import { base as rollBase, drawGroups, film as rollFilm } from './rollart';
import { ROLL_ISOS, ROLL_NAME_MAX, ROLL_SWATCHES, cleanRollName, defaultRoll, hexRgb, rollOf, rollTooBig, rollartBin, shelfOf, type Roll } from './rollshelf';
import { captureOneExtras, captureOneTransform, cubeApply, fitLook, lightroomExtras, lightroomProfileName, lightroomTable, lightroomTransform, looksLikeLog, parseCaptureOne, parseCube, parseLightroom, type RGB, type Transform } from './convert';
import { lookFromPhoto } from './xmp';
// ---------------------------------------------------------------- state
/** The firmware chosen under Export › Firmware on the camera (v0.41 – v0.41.1 by default, from 2026-12-16, until v0.42
 *  is a full release; 2026-12-15 v0.42 for a day; v0.41 from 2026-12-12, v0.28 before that). #172: it sets the hue steps first (v0.42: 860 raw a Hue step for every colour), as
 *  the films' Hue numbers (filmLook) and the preview follow them. */
const FW_VALUES = ['20', '21', '22', '23', '24', '25', '26', '28', '41', '42', '43', '44'];
const fwSetting = (): Fw => { try { const s = localStorage.getItem('caduceus.om3.fw'); if (s !== null && FW_VALUES.includes(s)) return Number(s) as Fw; } catch { /* storage blocked */ } return 43; };
const fwHueSteps = (fw: Fw) => setHueSteps(fw >= 44 ? 'even' : 'flat');
fwHueSteps(fwSetting());
const LIBRARY = parsePack(libraryJson);
// The colour-frames test photo first, then public-domain (CC0) photos picked for skin, strong colour, greens, blues,
// night light and sunset.
/** Bump when a sample photo file changes, so browsers fetch the new one instead of their cached copy. */
const SAMPLE_REV = '2';
const OM3_SAMPLES = [
  { id: 'frames', label: 'Colour frames' }, { id: 'portrait', label: 'Portrait' }, { id: 'headwrap', label: 'Portrait, headwrap' },
  { id: 'taxi', label: 'Yellow taxi' }, { id: 'meadow', label: 'Mountain meadow' }, { id: 'forest', label: 'Forest sunrise' }, { id: 'ocean', label: 'Ocean' },
  { id: 'bluehour', label: 'Blue hour' }, { id: 'paris', label: 'Night street' }, { id: 'neon', label: 'Diner at dusk' }, { id: 'paijanne', label: 'Sunset' },
];
/** The camera's HSL wheel pages, in its INFO order (v0.26): Color (saturation), Hue, Luminance, Shadows, Highlights. */
type Tab = 'sat' | 'hue' | 'light' | 'sh' | 'tb' | 'hl';

let libNotice = '';
const S = {
  tab: 'hue' as Tab,    // the Color wheel's page: hue / sat / light (v0.41: INFO steps H, S, L)
  stab: 'sh' as Tab,    // the Split toning row's page: sh / tb / hl (v0.41: Shadows, Balance, Highlights)
  satAll: false,        // Saturation for all colours at once ("Sat. All")
  sector: 0,            // the wheel's selected colour (the camera's front dial)
  rgb: 'r' as Channel,  // the RGB curves' colour (the camera's INFO on the RGB row)
  toneRgb: false,       // the Tone Curve shows R / G / B (S.rgb), not the five-point curve
  image: 'frames',
  cut: 50,
  aspect: (() => { try { const a = localStorage.getItem('caduceus.om3.aspect'); if (a && ASPECTS.some((x) => x.id === a)) return a; } catch { /* storage blocked */ } return '4:3'; })(),
};

// ---------------------------------------------------------------- camera: OM-3 only (owner 2026-11-09: the E-P7 side of the
// shared Caduceus Control Panel is gone from this tool)
const STORE_OM3 = 'caduceus.om3.bank.v1';
const CAM = 'om3' as const;
const samples = () => OM3_SAMPLES;
/** The OM-3 look bank: 4 COLORs x 5 numbers, positional like the camera's Film page. */
// Films after FILM 20 (owner 2026-12-12: "add more film sims in my list other than the 20, but only the first 20 can go
// on camera"): each list holds as many more as you like, numbered 21, 22, ... and never in the card files. Selected
// when O.k is MORE (O.v = the place among them). They replace the single "extra spot" of 2026-12-02
// (caduceus.om3.spare.v1, moved into the list you're on once).
const STORE_SPARE = 'caduceus.om3.spare.v1', MORE = -1, CAM_N = COLORS * PER;
const O = { name: 'OM-3 looks', bank: startBank(), k: 0, v: 0, more: [] as Look[] };
const slotGet = (k: number, v: number): Look | null => (k < 0 ? O.more[v] ?? null : O.bank[k][v]);
/** k < 0: a film after FILM 20; null takes it out of the list (the ones after it move up), a film past the end goes last. */
const slotSet = (k: number, v: number, l: Look | null) => {
  if (k >= 0) O.bank[k][v] = l;
  else if (!l) { if (v < O.more.length) O.more.splice(v, 1); }
  else if (v < O.more.length) O.more[v] = l; else O.more.push(l);
};
/** A place in the whole list: 0..19 = FILM 1-20, 20 and up = the films after them. */
const posOf = (k: number, v: number) => (k < 0 ? CAM_N + v : k * PER + v);
const slotAt = (n: number): [number, number] => (n < CAM_N ? [Math.floor(n / PER), n % PER] : [MORE, n - CAM_N]);
const fixSel = () => { if (O.k < 0 && O.v >= O.more.length) { if (O.more.length) O.v = O.more.length - 1; else { O.k = 0; O.v = 0; } } };
// Saved lists ("playlists"): named copies of all four COLORs' looks, kept in this browser. The list you're on is the
// one you edit: every change is saved into it. The looks you had before lists existed are the list "Default".
const STORE_LISTS = 'caduceus.om3.lists.v1', LIST_NAME_MAX = 40;
interface Lists { current: string; lists: Record<string, Bank>; more: Record<string, Look[]> }
const LISTS: Lists = (() => {
  try {
    const raw = localStorage.getItem(STORE_LISTS);
    if (raw) {
      const j = JSON.parse(raw) as { current?: unknown; lists?: Record<string, unknown> };
      const lists: Record<string, Bank> = {}, more: Record<string, Look[]> = {};
      for (const [n, b] of Object.entries(j.lists ?? {})) {
        try { lists[n] = parseBank({ schema: BANK_SCHEMA, name: n, bank: b }, parseLook).bank; } catch { /* skip a damaged list */ }
      }
      for (const [n, m] of Object.entries((j as { more?: Record<string, unknown> }).more ?? {})) if (lists[n]) more[n] = parseMore(m);
      const names = Object.keys(lists);
      if (names.length) {
        const current = typeof j.current === 'string' && lists[j.current] ? j.current : names[0];
        return { current, lists, more };
      }
    }
  } catch { /* storage blocked or damaged: start from the looks you have */ }
  return { current: 'Default', lists: { Default: O.bank }, more: {} };
})();
// v0.22 (once): film sims added before they had a Sharp value get their film's, unless you set one yourself.
(() => {
  const KEY = 'caduceus.om3.filmsharp';
  try { if (localStorage.getItem(KEY)) return; } catch { return; }
  let n = 0;
  for (const bank of Object.values(LISTS.lists)) for (const row of bank) for (const l of row) {
    const f = l && filmOf(l);
    if (l && f && f.sharp && !(l.advice.sharpness ?? 0)) { l.advice = { ...l.advice, sharpness: f.sharp }; n++; }
  }
  try {
    localStorage.setItem(KEY, '1');
    if (n) localStorage.setItem(STORE_LISTS, JSON.stringify({ current: LISTS.current, lists: LISTS.lists, more: LISTS.more }));
  } catch { /* private mode */ }
  if (n) libNotice = (libNotice ? libNotice + ' ' : '') + `Film sims now set Sharp (firmware v0.22): ${n} of your film looks got their film's value.`;
})();
O.bank = LISTS.lists[LISTS.current]; O.name = LISTS.current; O.more = LISTS.more[LISTS.current] ?? [];
// The old extra spot (one look for every list) becomes the first film after FILM 20 of the list you're on.
try {
  const sp = localStorage.getItem(STORE_SPARE);
  if (sp) { O.more.push(parseLook(JSON.parse(sp), 'extra look')); localStorage.removeItem(STORE_SPARE); LISTS.more[LISTS.current] = O.more; storeLists(); }
} catch { /* storage blocked or a damaged look */ }

/** A film for Lightroom: its profile and the preset that selects it. */
async function lightroomFiles(l: Look, name: string, group?: string) {
  return [{ name: `${name}-profile`, xmp: await lrProfile(l, group) }, { name: `${name}-preset`, xmp: lrProfilePreset(l, group) }];
}

/** The films after FILM 20 in a list or file (anything that isn't a look is left out). */
function parseMore(v: unknown): Look[] {
  const out: Look[] = [];
  if (Array.isArray(v)) v.forEach((x, i) => { if (x) try { out.push(parseLook(x, `film ${CAM_N + i + 1}`)); } catch { /* skip */ } });
  return out;
}
function storeLists() {
  LISTS.lists[LISTS.current] = O.bank;
  if (O.more.length) LISTS.more[LISTS.current] = O.more; else delete LISTS.more[LISTS.current];
  try { localStorage.setItem(STORE_LISTS, JSON.stringify({ current: LISTS.current, lists: LISTS.lists, more: LISTS.more })); } catch { /* private mode */ }
}
const listNames = () => Object.keys(LISTS.lists).sort((a, b) => (a === 'Default' ? -1 : b === 'Default' ? 1 : a.localeCompare(b)));
function startBank(): Bank {
  try {
    const s = localStorage.getItem(STORE_OM3);
    if (s) return parseBank(JSON.parse(s), parseLook).bank;
    const old = fromOldLookLab(localStorage.getItem('om3-looklab'));
    if (old) { libNotice = 'Your looks from the earlier OM-3 Look Lab are here.'; return old; }
  } catch { /* fall through */ }
  return defaultBank(LIBRARY, fromLibrary);
}
const bankSnapshot = () => JSON.stringify({ schema: BANK_SCHEMA, name: O.name, bank: O.bank });

let saveTimer = 0, noSave = false;   // noSave: a backup is being brought in (the page reloads after it)
function flush() {
  clearTimeout(saveTimer);
  if (noSave) return;
  try {
    localStorage.setItem(STORE_OM3, bankSnapshot()); storeLists();
  } catch { /* private mode */ }
}
function persist() { clearTimeout(saveTimer); saveTimer = window.setTimeout(flush, 250); }
window.addEventListener('pagehide', flush);

// ---------------------------------------------------------------- undo / redo
// Every edit calls save(). Continuous edits (slider drags, typing) run inside draft(): they are saved but only become
// an undo step at the end of the gesture (the input's change event: pointer-up, blur or Enter) via checkpoint().
const snapshot = () => JSON.stringify({ b: bankSnapshot(), m: O.more });
let hist = new History(snapshot(), 200);
let drafting = false;
function save() { persist(); if (!drafting) checkpoint(); }
function draft(f: () => void) { drafting = true; try { f(); } finally { drafting = false; } }
function checkpoint() { hist.commit(snapshot()); undoUi(); }
function undoUi() {
  const u = document.getElementById('undo') as HTMLButtonElement | null, r = document.getElementById('redo') as HTMLButtonElement | null;
  if (u) u.disabled = !hist.canUndo;
  if (r) r.disabled = !hist.canRedo;
}
function step(dir: 'undo' | 'redo') {
  checkpoint();
  const s = dir === 'undo' ? hist.undo() : hist.redo();
  if (s === null) return;
  const j = JSON.parse(s) as { b: string; m: unknown };
  O.bank = parseBank(JSON.parse(j.b), parseLook).bank;
  O.more = parseMore(j.m);
  fixSel();
  persist(); renderAll(); undoUi();
}
const isTextField = (t: EventTarget | null) => t instanceof HTMLTextAreaElement || (t instanceof HTMLElement && t.isContentEditable) ||
  (t instanceof HTMLInputElement && !['range', 'checkbox', 'radio', 'button', 'submit', 'reset', 'color', 'file'].includes(t.type));
document.addEventListener('keydown', (e) => {
  if (!(e.ctrlKey || e.metaKey) || e.altKey || isTextField(e.target) || document.querySelector('dialog[open]')) return;
  const k = e.key.toLowerCase();
  if (k === 'z') step(e.shiftKey ? 'redo' : 'undo');
  else if (k === 'y' && !e.shiftKey) step('redo');
  else return;
  e.preventDefault();
});
const cur = (): Look | undefined => slotGet(O.k, O.v) ?? undefined;

// ---------------------------------------------------------------- DOM helpers
type Attrs = Record<string, unknown>;
function h<K extends keyof HTMLElementTagNameMap>(tag: K, attrs: Attrs = {}, ...kids: (Node | string | null | false | undefined)[]): HTMLElementTagNameMap[K] {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2).toLowerCase(), v as EventListener);
    else if (k === 'class') el.className = String(v);
    else if (k === 'value') (el as HTMLInputElement).value = String(v);
    else if (k === 'checked') (el as HTMLInputElement).checked = Boolean(v);
    else el.setAttribute(k, v === true ? '' : String(v));
  }
  for (const c of kids) if (c !== null && c !== false && c !== undefined) el.append(c);
  return el;
}
const $ = <T extends HTMLElement>(sel: string) => document.querySelector(sel) as T;

function download(name: string, data: Uint8Array | string | Blob, type = 'application/octet-stream') {
  const url = URL.createObjectURL(new Blob([data as BlobPart], { type }));
  const a = h('a', { href: url, download: name });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

let toastTimer = 0;
function toast(msg: string, kind: 'ok' | 'err' = 'ok') {
  const t = $('#toast');
  t.textContent = msg;
  t.className = `toast show ${kind}`;
  clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => (t.className = 'toast'), 3200);
}

function modal(title: string, body: Node, actions: (HTMLElement | null)[] = []): HTMLDialogElement {
  const dlg = h('dialog', { class: 'modal' },
    h('form', { method: 'dialog', class: 'modal-head' }, h('h2', {}, title), h('button', { class: 'icon', 'aria-label': 'Close' }, '×')),
    h('div', { class: 'modal-body' }, body),
    actions.length ? h('div', { class: 'modal-actions' }, ...actions) : null);
  dlg.addEventListener('close', () => dlg.remove());
  document.body.append(dlg);
  dlg.showModal();
  return dlg;
}

async function copy(text: string, what = 'Copied') {
  try { await navigator.clipboard.writeText(text); toast(what); } catch { toast('Copy failed: select the text and copy it by hand', 'err'); }
}

const shareBase = () => location.origin + location.pathname;

// ---------------------------------------------------------------- layout
function shell() {
  const app = $('#app');
  app.replaceChildren(
    h('header', { class: 'top' },
      h('div', { class: 'brand' }, h('span', { class: 'mark', 'aria-hidden': 'true' }, '☤'), h('span', { class: 'word' }, 'LookLab'),
        h('span', { class: 'sub' }, 'Caduceus for OM-3')),
      h('nav', { class: 'actions' },
        h('span', { class: 'undo-btns' },
          h('button', { id: 'undo', class: 'icon', title: 'Undo (Ctrl+Z)', 'aria-label': 'Undo', disabled: true, onclick: () => step('undo') }, '↶'),
          h('button', { id: 'redo', class: 'icon', title: 'Redo (Ctrl+Shift+Z)', 'aria-label': 'Redo', disabled: true, onclick: () => step('redo') }, '↷')),
        menu('New', [
          ['Reset looks to standard', () => newBank('library')],
          ['Empty looks', () => newBank('empty')],
        ]),
        h('button', { onclick: openBox, title: 'Bring in looks: your card\'s films, a looks file, a camera photo, a LUT or preset, or a shared link' }, 'Open…'),
        h('button', { onclick: () => setSideTab(sideTab === 'lib' ? 'mine' : 'lib'), title: 'The film sims Library in the sidebar: see any film on your photo, add it to your list' }, 'Film sims'),
        menu('Backup', [
          ['Save backup', () => void saveBackup()],
          ['Import backup…', importBackup],
        ]),
        h('button', { onclick: om3InstallDialog }, 'Install firmware'),
        h('button', { class: 'primary', onclick: () => om3ExportDialog(), title: 'Save to the card, download the card files and presets, or share a link to your looks' }, 'Export & share'))),
    h('main', { class: 'layout' },
      h('aside', { class: 'pane list-pane', id: 'list' }),
      h('section', { class: 'pane preview-pane', id: 'preview' }),
      h('section', { class: 'pane editor-pane', id: 'editor' })),
    h('footer', { class: 'foot' },
      h('span', {}, 'Caduceus for OM-3 is an unofficial, community firmware mod (COLOR looks only, not Monochrome). Files are made in your browser; nothing is uploaded.'),
      h('span', { class: 'links' },
        h('a', { href: '../' }, 'Tour'), h('a', { href: '../pages/install/' }, 'Install'), h('a', { href: '../pages/faq/' }, 'FAQ'),
        h('a', { href: './samples/CREDITS.md', target: '_blank', rel: 'noopener' }, 'Image credits'))),
    h('div', { id: 'toast', class: 'toast', role: 'status', 'aria-live': 'polite' }),
    h('input', { type: 'file', id: 'file', multiple: true, accept: '.json,application/json,.bin,.BIN,.jpg,.JPG,.jpeg,image/jpeg,.cube,.CUBE,.xmp,.XMP,.lrtemplate,.costyle', hidden: true, onchange: om3OnFile }),
    h('input', { type: 'file', id: 'photo', accept: 'image/*,.orf,.ORF,.dng,.DNG', multiple: true, hidden: true, onchange: onPhoto }),
    h('input', { type: 'file', id: 'grade', accept: '.cube,.CUBE,.xmp,.XMP,.lrtemplate,.costyle', hidden: true, onchange: om3OnGradeFile }));
  buildPreview();
  // owner 2026-11-13: the film list is as tall as the preview and scrolls on its own
  const listPane = $<HTMLElement>('#list'), pvPane = $<HTMLElement>('#preview');
  new ResizeObserver(() => listPane.style.setProperty('--pv-h', `${pvPane.offsetHeight}px`)).observe(pvPane);
  // the wide layout: the photo is sized again when the pane or what is under the photo changes size
  const ro = new ResizeObserver(() => { if (WIDE.matches) refit(); });
  ro.observe(pvPane);
  for (const c of pvPane.children) if (!c.classList.contains('pv-wrap')) ro.observe(c);
}

function menu(label: string, items: [string, () => void][]): HTMLElement {
  const d = h('details', { class: 'menu' }, h('summary', {}, label),
    h('div', { class: 'menu-items' }, ...items.map(([t, f]) => h('button', { onclick: () => { d.open = false; f(); } }, t))));
  document.addEventListener('click', (e) => { if (!d.contains(e.target as Node)) d.open = false; });
  return d;
}

function renderAll() {
  renderList();
  renderEditor();
  showBadges();
  schedulePreview();
}

// ---------------------------------------------------------------- look list
function renderList() {
  renderBank();
}

function enterCommits(e: KeyboardEvent) { if (e.key === 'Enter') checkpoint(); }
function focusSel() { ($('#list li.sel') as HTMLElement | null)?.focus(); }

// ---------------------------------------------------------------- editor
function renderEditor() {
  const el = $('#editor');
  const l = cur();
  if (!l) { el.replaceChildren(emptySlotPanel()); el.prepend(rawCtl); return; }
  renderOm3Editor(l);
  if (O.k < 0) el.prepend(h('div', { class: 'spare-note' },
    h('p', {}, h('b', {}, 'Not on the camera. '), `This is film ${CAM_N + O.v + 1} in your list: you can try it on your photos, change and share it, but only FILM 1–20 go to the camera.`),
    h('button', { class: 'primary', onclick: putOnCamera }, 'Put on camera…')));
  el.prepend(rawCtl);
  foldSections(el);
  // the Notes box grows with its text (owner 2026-12-02: "adjust the notes box to fit the text")
  for (const t of el.querySelectorAll<HTMLTextAreaElement>(':scope > .field textarea')) {
    t.classList.add('fit');
    t.addEventListener('input', () => fitText(t));
    requestAnimationFrame(() => fitText(t));
  }
}
function fitText(t: HTMLTextAreaElement) {
  t.style.height = 'auto';
  const b = getComputedStyle(t);
  t.style.height = `${t.scrollHeight + parseFloat(b.borderTopWidth) + parseFloat(b.borderBottomWidth)}px`;
}

// ---- the film's sections fold open and closed (owner 2026-12-02: they "can collapse"), remembered, with Fold all /
// Open all / One at a time
const SEC_FOLD_KEY = 'caduceus.om3.secfold', SEC_SOLO_KEY = 'caduceus.om3.secsolo';
let secFolded = new Set<string>((() => { try { return JSON.parse(localStorage.getItem(SEC_FOLD_KEY) ?? '[]') as string[]; } catch { return []; } })());
let secSolo = (() => { try { return localStorage.getItem(SEC_SOLO_KEY) === '1'; } catch { return false; } })();
const keepSecFold = () => { try { localStorage.setItem(SEC_FOLD_KEY, JSON.stringify([...secFolded])); localStorage.setItem(SEC_SOLO_KEY, secSolo ? '1' : ''); } catch { /* not kept */ } };
/** A section's name: its heading, or for the groups of camera rows, what they hold. */
function sectionName(g: Element): string {
  const lbl = g.querySelector(':scope > .cam-head .lbl');
  if (lbl) return [...lbl.childNodes].filter((n) => n.nodeType === Node.TEXT_NODE).map((n) => n.textContent).join('').trim();
  const rows = [...g.querySelectorAll('.cname')].map((c) => c.textContent ?? '');
  if (rows.some((r) => r.startsWith('Channel Swap'))) return 'Channel Swap';
  if (rows.some((r) => r.startsWith('Contrast'))) return 'Contrast';
  if (rows.some((r) => r.startsWith('Sharpness'))) return 'Detail & Lens';
  if (rows.some((r) => r.startsWith('Shading'))) return 'Shading, Glow & Halation';
  if (rows.some((r) => r.startsWith('Film Grain'))) return 'Grain & Border';
  return 'More settings';
}
function foldSections(ed: HTMLElement) {
  const groups = [...ed.querySelectorAll<HTMLElement>(':scope > .group.cam')];
  if (!groups.length) return;
  const names = groups.map(sectionName);
  const show = () => groups.forEach((g, i) => { const shut = secFolded.has(names[i]); g.classList.toggle('folded', shut); g.querySelector('.fold-btn')?.setAttribute('aria-expanded', String(!shut)); });
  const toggle = (name: string) => {
    const opening = secFolded.has(name);
    if (opening && secSolo) secFolded = new Set(names.filter((n) => n !== name));
    else if (opening) secFolded.delete(name); else secFolded.add(name);
    keepSecFold(); show();
    if (opening) groups[names.indexOf(name)]?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  };
  if (secSolo) { const open = names.filter((n) => !secFolded.has(n)); if (open.length > 1) { for (const n of open.slice(1)) secFolded.add(n); keepSecFold(); } }
  const solo = h('input', { type: 'checkbox', checked: secSolo, onchange: () => {
    secSolo = solo.checked;
    if (secSolo) { const open = names.find((n) => !secFolded.has(n)); secFolded = new Set(names.filter((n) => n !== open)); }
    keepSecFold(); show();
  } });
  groups[0].before(h('div', { class: 'foldbar' },
    h('button', { type: 'button', class: 'link', onclick: () => { secFolded = new Set(names); keepSecFold(); show(); } }, 'Fold all'),
    h('button', { type: 'button', class: 'link', onclick: () => { secSolo = false; solo.checked = false; secFolded.clear(); keepSecFold(); show(); } }, 'Open all'),
    h('label', { class: 'solo', title: 'Opening a section folds the others, so the sidebar stays short' }, solo, ' One at a time')));
  groups.forEach((g, i) => {
    const name = names[i];
    let head = g.querySelector<HTMLElement>(':scope > .cam-head');
    if (!head) { head = h('div', { class: 'cam-head' }, h('span', { class: 'lbl' }, name)); g.prepend(head); }
    head.prepend(h('button', { type: 'button', class: 'fold-btn', title: 'Fold or open this section', 'aria-label': `${name}: fold or open`, onclick: (e: Event) => { e.stopPropagation(); toggle(name); } }));
    head.classList.add('foldable');
    // a click on the heading itself (not on its ?, Reset or other buttons) folds it too
    head.addEventListener('click', (e) => { if (!(e.target as Element).closest('button, a, input, select, label')) toggle(name); });
  });
  show();
}

/** The camera's slider bar: − and + at the ends (one step each, like a dial click) around the slider. */
function steps(inp: HTMLInputElement): HTMLElement {
  const bump = (d: number) => {
    const v = Math.max(Number(inp.min), Math.min(Number(inp.max), Number(inp.value) + d));
    if (v === Number(inp.value)) return;
    inp.value = String(v);
    inp.dispatchEvent(new Event('input', { bubbles: true })); inp.dispatchEvent(new Event('change', { bubbles: true }));
  };
  return h('div', { class: 'cam-bar' },
    h('button', { class: 'cam-step', 'aria-label': 'Less', tabindex: -1, onclick: () => bump(-1) }, '−'), inp,
    h('button', { class: 'cam-step', 'aria-label': 'More', tabindex: -1, onclick: () => bump(1) }, '+'));
}
/** A Picture Mode row: the camera's name, a slider and the value. */
function crow(label: string, lim: number, get: () => number, set: (x: number) => void, help: HelpBody): HTMLElement {
  const { inp, out } = slider(-lim, lim, get(), (x) => { set(x); save(); schedulePreview(); refreshProblems(); }, undefined, label);
  return withHelp(h('div', { class: 'crow' }, h('span', { class: 'cname' }, label), steps(inp), out), label, help);
}
/** A Picture Mode row with a few choices. */
function cseg(label: string, opts: [string, string][], value: string, on: (v: string) => void, help: HelpBody, ...after: (Node | null)[]): HTMLElement {
  return withHelp(h('div', { class: 'crow seg-row' }, h('span', { class: 'cname' }, label),
    h('div', { class: 'seg', role: 'radiogroup', 'aria-label': label }, ...opts.map(([v, t]) =>
      h('button', { role: 'radio', 'aria-checked': String(v === value), class: v === value ? 'on' : '', onclick: () => on(v) }, t)))), label, help, ...after);
}
/** Help (owner, 2026-11-18, as DxO PhotoLab): a "?" beside each setting's name opens a box under the setting with what
 *  it does and how to use it, in place of the always-on help text. Boxes left open stay open while the editor redraws. */
type HelpBody = (string | Node | null | false | undefined)[];
const helpOpen = new Set<string>();
function helpParts(key: string, body: HelpBody): { q: HTMLElement; box: HTMLElement } {
  const id = `help-${key.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`, open = helpOpen.has(key);
  const box = h('div', { class: 'help-box', id, hidden: !open }, ...body.map((b) => (typeof b === 'string' ? h('p', {}, b) : b)));
  const q = h('button', { type: 'button', class: open ? 'help-q on' : 'help-q', 'aria-expanded': String(open), 'aria-controls': id, 'aria-label': `About ${key}`, title: 'What this does and how to use it' }, '?');
  q.addEventListener('click', (e) => {
    e.preventDefault(); e.stopPropagation();
    const show = box.hidden;
    box.hidden = !show; q.classList.toggle('on', show); q.setAttribute('aria-expanded', String(show));
    if (show) helpOpen.add(key); else helpOpen.delete(key);
  });
  return { q, box };
}
/** A settings row with a "?" after its name and its help box under it (plus any notes that belong to the row). */
function withHelp(row: HTMLElement, key: string, body: HelpBody, ...after: (Node | null)[]): HTMLElement {
  const { q, box } = helpParts(key, body);
  (row.querySelector('.cname') ?? row).append(q);
  return h('div', { class: 'crow-wrap' }, row, box, ...after);
}
const fwLine = (fw: string, text: string) => h('p', {}, h('b', {}, `${fw}: `), text);

function slider(min: number, max: number, value: number, on: (v: number) => void, fmt = (v: number) => (v > 0 ? `+${v}` : String(v)), aria = '') {
  const out = h('output', {}, fmt(value));
  const inp = h('input', {
    type: 'range', min, max, step: 1, value, 'aria-label': aria,
    oninput: (e: Event) => { const v = Number((e.target as HTMLInputElement).value); out.textContent = fmt(v); draft(() => on(v)); },
    onchange: checkpoint,
    ondblclick: () => { inp.value = '0'; out.textContent = fmt(0); on(0); },
  });
  return { inp, out };
}

/** Small live tone-curve graph: x = the stock rendering, y = with this look's tone (the camera LUT model). */
function toneCurve(tone: Tone): { svg: SVGSVGElement; draw: () => void; X: (v: number) => number; Y: (v: number) => number } {
  const NS = 'http://www.w3.org/2000/svg', S0 = 200, P = 8, W = S0 - 2 * P;
  const el = <K extends keyof SVGElementTagNameMap>(t: K, a: Record<string, string | number>) => {
    const e = document.createElementNS(NS, t);
    for (const [k, v] of Object.entries(a)) e.setAttribute(k, String(v));
    return e;
  };
  const svg = el('svg', { viewBox: `0 0 ${S0} ${S0}`, width: S0, height: S0, class: 'tone-curve cam-screen', role: 'img', 'aria-label': 'Tone curve: stock input to look output' });
  const X = (v: number) => P + v * W, Y = (v: number) => P + (1 - v) * W;
  svg.append(el('rect', { x: P, y: P, width: W, height: W, class: 'tc-frame' }));
  svg.append(el('line', { x1: X(0.5), y1: Y(0), x2: X(0.5), y2: Y(1), class: 'tc-grid' }));   // the camera's 2 x 2 grid
  svg.append(el('line', { x1: X(0), y1: Y(0.5), x2: X(1), y2: Y(0.5), class: 'tc-grid' }));
  svg.append(el('line', { x1: X(0), y1: Y(0), x2: X(1), y2: Y(1), class: 'tc-ident' }));
  const path = el('path', { class: 'tc-curve', d: '' });
  const dB = el('circle', { r: 3.5, class: 'tc-end' }), dW = el('circle', { r: 3.5, class: 'tc-end' });
  svg.append(path, dB, dW);
  const draw = () => {
    const t = previewToneLut(tone, 128);
    let d = '';
    t.forEach((v, i) => { d += `${i ? 'L' : 'M'}${X(i / 128).toFixed(1)},${Y(v).toFixed(1)}`; });
    path.setAttribute('d', d);
    dB.setAttribute('cx', String(X(0))); dB.setAttribute('cy', String(Y(t[0])));
    dW.setAttribute('cx', String(X(1))); dW.setAttribute('cy', String(Y(t[128])));
    dB.classList.toggle('on', tone.blacks !== 0); dW.classList.toggle('on', tone.whites !== 0);
  };
  draw();
  return { svg, draw, X, Y };
}


// ---------------------------------------------------------------- the camera's Picture Mode screen, as panels
const SVG_NS = 'http://www.w3.org/2000/svg';
/** The camera's row pictures (colour menu spec, test 7), small, for the headings. */
const PIE = ['#f2c400', '#f39a00', '#ee6a1c', '#de2f2f', '#d23fa6', '#8650d6', '#3b5fe0', '#2f8fe6', '#22bfd3', '#1fb486', '#3aac45', '#a3c52a'];
let pmIds = 0;
function pmIcon(kind: 'mix' | 'rgb' | 'wheel' | 'tb' | 'glow' | 'halo'): SVGSVGElement {
  const s = svgEl('svg', { viewBox: '0 0 24 24', width: 18, height: 18, class: 'pm-ic', 'aria-hidden': 'true' });
  const add = <K extends keyof SVGElementTagNameMap>(t: K, a: Record<string, string | number>, to: Element = s) => { const e = svgEl(t, a); to.append(e); return e; };
  const grad = (t: 'linearGradient' | 'radialGradient', stops: [number, string, number][]) => {
    const id = `pmg${++pmIds}`, defs = add('defs', {}), g = add(t, { id }, defs);
    for (const [o, c, a] of stops) add('stop', { offset: o, 'stop-color': c, 'stop-opacity': a }, g);
    return `url(#${id})`;
  };
  if (kind === 'mix') {
    add('circle', { cx: 12, cy: 12, r: 8.5, fill: 'none', stroke: 'currentColor', 'stroke-opacity': 0.45, 'stroke-width': 1.2 });
    for (const [x, y, c, r] of [[12, 3.5, '#f0603a', 2.8], [19.4, 16.3, '#30a46c', 2.2], [4.6, 16.3, '#3e8ef7', 2.2]] as [number, number, string, number][]) {
      add('line', { x1: 12, y1: 12, x2: x, y2: y, stroke: c, 'stroke-width': 1 }); add('circle', { cx: x, cy: y, r, fill: c });
    }
  } else if (kind === 'rgb') {
    add('rect', { x: 3, y: 3, width: 18, height: 18, fill: 'none', stroke: 'currentColor', 'stroke-width': 1.3 });
    add('path', { d: 'M3 21Q7 7 21 3', fill: 'none', stroke: '#f0603a', 'stroke-width': 1.6 });
    add('path', { d: 'M3 21L21 3', fill: 'none', stroke: '#30a46c', 'stroke-width': 1.6 });
    add('path', { d: 'M3 21Q17 17 21 3', fill: 'none', stroke: '#3e8ef7', 'stroke-width': 1.6 });
  } else if (kind === 'wheel') {         // the colour pie: the wheel's 12 colours, Yellow at 12 o'clock, clockwise
    const pt = (a: number) => `${(12 + 10 * Math.cos((a * Math.PI) / 180)).toFixed(2)} ${(12 + 10 * Math.sin((a * Math.PI) / 180)).toFixed(2)}`;
    PIE.forEach((c, k) => { const a0 = -105 + 30 * k; add('path', { d: `M12 12L${pt(a0)}A10 10 0 0 1 ${pt(a0 + 30)}Z`, fill: c }); });
    add('circle', { cx: 12, cy: 12, r: 10, fill: 'none', stroke: '#fff', 'stroke-width': 0.8 });
  } else if (kind === 'tb') {            // Split Tone Balance: a dark-to-light bar with a small triangle under its middle
    add('rect', { x: 2, y: 5, width: 20, height: 8, fill: grad('linearGradient', [[0, '#111', 1], [1, '#eee', 1]]), stroke: 'currentColor', 'stroke-width': 1 });
    add('path', { d: 'M12 15L9.5 20H14.5Z', fill: 'currentColor' });
  } else if (kind === 'glow') {          // Glow / Clarity: a dot with a soft glow round it
    add('circle', { cx: 12, cy: 12, r: 10.5, fill: grad('radialGradient', [[0, 'currentColor', 0.6], [1, 'currentColor', 0]]) });
    add('circle', { cx: 12, cy: 12, r: 3.6, fill: 'currentColor' });
  } else {                               // Halation Effect: a dot in a red-orange ring
    add('circle', { cx: 12, cy: 12, r: 7.6, fill: 'none', stroke: '#f0603a', 'stroke-width': 2.6, 'stroke-opacity': 0.85 });
    add('circle', { cx: 12, cy: 12, r: 3.6, fill: 'currentColor' });
  }
  return s;
}

function svgEl<K extends keyof SVGElementTagNameMap>(t: K, a: Record<string, string | number> = {}): SVGElementTagNameMap[K] {
  const e = document.createElementNS(SVG_NS, t);
  for (const [k, v] of Object.entries(a)) e.setAttribute(k, String(v));
  return e;
}
const signed = (v: number) => (v > 0 ? `+${v}` : String(v));
const TAB_NAME: Record<Tab, string> = { hue: 'Hue', sat: 'Saturation', light: 'Luminance', sh: 'Shadows', tb: 'Balance', hl: 'Highlights' };
/** The bar's letters, as the camera's (v0.41): H / S / L under the colour wheel, S / B / H under Split toning. */
const TAB_LETTER: Record<Tab, string> = { hue: 'H', sat: 'S', light: 'L', sh: 'S', tb: 'B', hl: 'H' };
const COLOUR_TABS: Tab[] = ['hue', 'sat', 'light'], SPLIT_TABS: Tab[] = ['sh', 'tb', 'hl'];

/** The wheel with its bar, as the camera's Picture Mode from v0.41 (camera-tested as p4, 2026-11-23).
 *  kind 'colour' (the Color wheel row): Hue / Saturation / Luminance pages, a value for each of the 12 colours (±5), and
 *  under the wheel the H / S / L bar for the selected colour. On Saturation, ‹ past the first colour (or › past the
 *  last) gives all colours at once ("Sat. All"): the value then moves all 12 together.
 *  kind 'split' (the Split toning row): Shadows / Balance / Highlights. Shadows and Highlights: one colour and a strength,
 *  0..10 (half the v0.26 step; the look keeps v0.26 steps in halves); Balance is Tone Balance (−5..+5), with no wheel.
 *  Click a colour (or ← →, the front dial), then set the value with the bar (or ↑ ↓, the rear dial). */
function hslPanel(l: Look, changed: () => void, kind: 'colour' | 'split'): HTMLElement {
  const split = kind === 'split';
  if (!split && !COLOUR_TABS.includes(S.tab)) S.tab = 'hue';
  if (split && !SPLIT_TABS.includes(S.stab)) S.stab = 'sh';
  const tab: Tab = split ? S.stab : S.tab;
  const bal = tab === 'tb';                                     // Balance: no wheel (the camera hides it)
  const all = !split && tab === 'sat' && S.satAll;              // Saturation for all colours at once
  const sp = (): Split => l.split ?? { sh_color: 8, sh: 0, hl_color: 1, hl: 0 };
  const cKey = tab === 'sh' ? 'sh_color' : 'hl_color';
  const strength = (t: 'sh' | 'hl') => toSteps(sp()[t]);      // the camera's 0..10
  const setSplit = (s: Split) => { if (s.sh || s.hl) l.split = s; else delete l.split; };
  const sel = () => (split ? (bal ? -1 : sp()[cKey as 'sh_color']) : all ? -1 : S.sector);
  const valueOf = (i: number) => (bal ? 0 : split ? (i === sp()[cKey as 'sh_color'] ? strength(tab as 'sh') : 0) : l[tab as 'sat'][i]);
  const allVal = () => satAllValue(l.sat);
  const shiftAll = (d: number) => { l.sat = shiftSat(l.sat, d); };
  /** Sets the current page's value at colour i (split: also moves the tint to colour i). */
  const setValue = (i: number, v: number) => {
    if (bal) return;
    if (split) setSplit({ ...sp(), [cKey]: i, [tab]: fromSteps(Math.max(0, Math.min(SPLIT_STEPS, v))) } as Split);
    else if (all) shiftAll(Math.max(-5, Math.min(5, v)) - allVal());
    else l[tab as 'sat'][i] = Math.max(-5, Math.min(5, v));
    changed();
  };
  const tabHas = (t: Tab) => (t === 'sh' || t === 'hl' ? !!l.split?.[t] : t === 'tb' ? !!l.tone_balance : l[t as 'sat'].some((x) => x !== 0));

  // The wheel as the camera draws it: the 12 colours as a ring (Yellow at 12 o'clock, clockwise), and inside it an
  // outline through one corner per colour that moves out (+) or in (−) with that colour's value; the dashed circle is 0.
  // Shadows / Highlights: the strength 0..10 on the same −5..+5 scale (0 at the inner edge, 5 on the dashed circle, 10
  // at the outer edge), the other colours at the inner edge; readout ±0, +1..+9, 10. Only one colour can be set
  // (choosing another moves the strength to it).
  const SZ = 290, C = SZ / 2, R0 = 104, R1 = 122, RZ = 64, RB = 34;
  const camTxt = (n: number) => (n <= 0 ? '±0' : n >= SPLIT_STEPS ? String(SPLIT_STEPS) : `+${n}`);   // the camera's split readout
  const onScale = (v: number) => (split ? v - SPLIT_STEPS / 2 : v);                                 // the wheel's own −5..+5
  const svg = svgEl('svg', { viewBox: `0 0 ${SZ} ${SZ}`, class: `hsl-wheel cam-screen${bal ? ' off' : ''}`, role: 'group', tabindex: 0,
    'aria-label': `${TAB_NAME[tab]} wheel: arrow keys left and right pick a colour, up and down change it` });
  const pt = (a: number, r: number) => [C + r * Math.sin(a), C - r * Math.cos(a)];
  svg.append(svgEl('rect', { x: 0, y: 0, width: SZ, height: SZ, rx: 14, class: 'cs-bg' }));
  const wedges: SVGPathElement[] = [], dots: SVGCircleElement[] = [], nums: SVGTextElement[] = [];
  SPLIT_COLOURS.forEach(([nm, col], i) => {
    const a0 = (i - 0.5) * Math.PI / 6, a1 = (i + 0.5) * Math.PI / 6;
    const [x0, y0] = pt(a0, R1), [x1, y1] = pt(a1, R1), [x2, y2] = pt(a1, R0), [x3, y3] = pt(a0, R0);
    const w = svgEl('path', { d: `M${x0},${y0} A${R1},${R1} 0 0 1 ${x1},${y1} L${x2},${y2} A${R0},${R0} 0 0 0 ${x3},${y3} Z`, fill: col, class: 'hw-wedge' });
    const t = svgEl('title'); t.textContent = nm; w.append(t);
    w.addEventListener('dblclick', () => { if (bal) return; pick(i); setValue(i, 0); draw(); checkpoint(); });
    const dot = svgEl('circle', { r: 4.5, fill: col, class: 'hw-dot' });
    const [nx, ny] = pt(i * Math.PI / 6, R1 + 11);
    const num = svgEl('text', { x: nx, y: ny, class: 'hw-num', 'text-anchor': 'middle', 'dominant-baseline': 'central' });
    svg.append(w); wedges.push(w); dots.push(dot); nums.push(num);
  });
  const spokes = svgEl('g', { class: 'hw-spokes' });
  for (let i = 0; i < 12; i++) { const [x, y] = pt(i * Math.PI / 6, R0 - 2); spokes.append(svgEl('line', { x1: C, y1: C, x2: x, y2: y })); }
  const poly = svgEl('path', { class: 'hw-poly' });
  svg.append(spokes, svgEl('circle', { cx: C, cy: C, r: RZ, class: 'hw-zero' }), poly, ...dots, ...nums);
  // the selected colour and its value in the screen's corner, where the camera shows its dial readouts
  const hubName = svgEl('text', { x: 14, y: 22, class: 'hw-hub-name' });
  const hubVal = svgEl('text', { x: 14, y: 44, class: 'hw-hub-val' });
  svg.append(hubName, hubVal);

  /** Picks colour i on the wheel (split: the tint moves there with its strength, 4 if it had none). */
  function pick(i: number) {
    if (bal) return;
    if (split) { if (i !== sp()[cKey as 'sh_color'] || !strength(tab as 'sh')) setValue(i, strength(tab as 'sh') || 4); }
    else { if (all) { S.satAll = false; S.sector = i; renderEditor(); return; } S.sector = i; }
  }
  const selName = h('span', { class: 'hw-sel' });
  // ‹ ›, the front dial: on Saturation one step past the first or the last colour is all colours ("Sat. All")
  const move = (d: number) => {
    if (bal) return;
    if (!split && tab === 'sat') {
      if (all) { S.satAll = false; S.sector = d > 0 ? 0 : 11; renderEditor(); return; }
      if ((S.sector === 0 && d < 0) || (S.sector === 11 && d > 0)) { S.satAll = true; renderEditor(); return; }
    }
    const i = (sel() + d + 12) % 12;
    if (split) setValue(i, strength(tab as 'sh')); else S.sector = i;
    draw();
  };

  // The bar under the wheel: the camera's H / S / L (or S / B / H) bar, one row per page, the page you are on marked.
  // A row's letter opens its page; its slider sets that page's value for the selected colour.
  const syncs: (() => void)[] = [];
  const barRow = (t: Tab) => {
    let lo = -5, hi = 5, fmt: ((v: number) => string) | undefined, get: () => number, set: (v: number) => void, off = false;
    if (split) {
      if (t === 'tb') { get = () => l.tone_balance ?? 0; set = (v) => { if (v) l.tone_balance = v; else delete l.tone_balance; changed(); }; }
      else {
        lo = 0; hi = SPLIT_STEPS; fmt = (v) => camTxt(v);
        get = () => strength(t as 'sh');
        set = (v) => { setSplit({ ...sp(), [t]: fromSteps(v) } as Split); changed(); };
      }
    } else if (all) {
      off = t !== 'sat';
      get = () => (t === 'sat' ? allVal() : 0);
      set = (v) => { if (t === 'sat') { shiftAll(v - allVal()); changed(); } };
    } else {
      get = () => l[t as 'sat'][S.sector];
      set = (v) => { l[t as 'sat'][S.sector] = v; changed(); };
    }
    const { inp, out } = slider(lo, hi, get(), (v) => { set(v); draw(false); }, fmt, `${TAB_NAME[t]}${all && t === 'sat' ? ', all colours' : ''}`);
    inp.disabled = off;
    syncs.push(() => { const v = get(); inp.value = String(v); out.textContent = off ? '' : (fmt ?? signed)(v); });
    // the tint's colour (grey at strength 0, as the camera's bar)
    const sw = split && t !== 'tb' ? h('span', { class: 'hb-sw', style: `--sw:${strength(t as 'sh') ? SPLIT_COLOURS[sp()[t === 'sh' ? 'sh_color' : 'hl_color']][1] : '#8a8a86'}` }) : null;
    return h('div', { class: `hb-row${t === tab ? ' on' : ''}${off ? ' off' : ''}` },
      h('button', { class: 'hb-key', title: `${TAB_NAME[t]} page (INFO on the camera)`, 'aria-pressed': String(t === tab), onclick: () => { if (split) S.stab = t; else S.tab = t; renderEditor(); } },
        h('b', {}, TAB_LETTER[t]), ' ', TAB_NAME[t], sw),
      steps(inp), out);
  };

  function draw(syncBar = true) {
    let d = '';
    for (let i = 0; i < 12; i++) {
      const v = valueOf(i), am = i * Math.PI / 6, [x, y] = pt(am, RZ + (onScale(v) / 5) * RB);
      d += `${i ? 'L' : 'M'}${x.toFixed(1)},${y.toFixed(1)}`;
      dots[i].setAttribute('cx', x.toFixed(1)); dots[i].setAttribute('cy', y.toFixed(1));
      dots[i].classList.toggle('sel', i === sel() || all);
      nums[i].textContent = v && !bal ? (split ? camTxt(v) : signed(v)) : '';
      wedges[i].classList.toggle('sel', i === sel() || all);
    }
    poly.setAttribute('d', bal ? '' : d + 'Z');
    if (bal) { hubName.textContent = 'Balance'; hubVal.textContent = signed(l.tone_balance ?? 0); selName.textContent = 'Tone Balance'; selName.style.setProperty('--sw', 'transparent'); }
    else if (all) { hubName.textContent = 'Sat. All'; hubVal.textContent = signed(allVal()); selName.textContent = 'All colours'; selName.style.setProperty('--sw', 'conic-gradient(' + PIE.join(',') + ')'); }
    else {
      const v = valueOf(sel()), nm = SPLIT_COLOURS[sel()][0];
      hubName.textContent = split && !v ? TAB_NAME[tab] : nm;
      hubVal.textContent = split ? camTxt(v) : signed(v);
      selName.textContent = nm; selName.style.setProperty('--sw', SPLIT_COLOURS[sel()][1]);
    }
    if (syncBar) syncs.forEach((f) => f());
  }
  svg.addEventListener('keydown', (e) => {
    const k = (e as KeyboardEvent).key;
    if (k === 'ArrowLeft') move(-1); else if (k === 'ArrowRight') move(1);
    else if (bal && (k === 'ArrowUp' || k === 'ArrowDown')) { const v = Math.max(-5, Math.min(5, (l.tone_balance ?? 0) + (k === 'ArrowUp' ? 1 : -1))); if (v) l.tone_balance = v; else delete l.tone_balance; changed(); draw(); checkpoint(); }
    else if (k === 'ArrowUp' || k === 'ArrowDown') { setValue(sel(), (all ? allVal() : valueOf(sel())) + (k === 'ArrowUp' ? 1 : -1)); draw(); checkpoint(); }
    else if (!bal && (k === '0' || k === 'Delete' || k === 'Backspace')) { setValue(sel(), 0); draw(); checkpoint(); }
    else return;
    e.preventDefault();
  });
  // Mouse / touch: press on a colour to pick it, drag out or in to set its value (the bar follows: out = +, in = −).
  // On Shadows / Highlights the colour follows the pointer too. A press without a drag only picks the colour.
  const polar = (e: PointerEvent) => {
    const r = svg.getBoundingClientRect(), x = ((e.clientX - r.left) / r.width) * SZ - C, y = ((e.clientY - r.top) / r.height) * SZ - C;
    const a = (Math.atan2(x, -y) + 2 * Math.PI) % (2 * Math.PI);
    return { i: Math.round(a / (Math.PI / 6)) % 12, rad: Math.hypot(x, y) };
  };
  let drag: { id: number; x: number; y: number; moved: boolean } | null = null;
  svg.addEventListener('pointerdown', (e) => {
    if (bal) return;
    const { i, rad } = polar(e);
    if (rad > R1 + 16 || e.button !== 0) return;
    if (all) { pick(i); return; }
    drag = { id: e.pointerId, x: e.clientX, y: e.clientY, moved: false };
    svg.setPointerCapture(e.pointerId);
    pick(i);
    draw(); svg.focus({ preventScroll: true, focusVisible: false } as FocusOptions); e.preventDefault();
  });
  svg.addEventListener('pointermove', (e) => {
    if (!drag || e.pointerId !== drag.id) return;
    if (!drag.moved && Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 4) return;
    drag.moved = true;
    const { i, rad } = polar(e);
    const w = ((rad - RZ) / RB) * 5, v = Math.round(split ? w + SPLIT_STEPS / 2 : w);
    if (split) { setValue(i, v); draw(); }
    else if (v !== valueOf(sel())) { setValue(sel(), v); draw(); }
  });
  const endDrag = (e: PointerEvent) => { if (drag && e.pointerId === drag.id) { drag = null; checkpoint(); } };
  svg.addEventListener('pointerup', endDrag); svg.addEventListener('pointercancel', endDrag);
  // owner 2026-11-13: the mouse wheel / trackpad never changes a value (it only scrolls the page)
  const bar = h('div', { class: 'hsl-bar' }, ...(split ? SPLIT_TABS : COLOUR_TABS).map(barRow));
  draw();

  const tabs = h('div', { class: 'tabs cam-tabs', role: 'tablist' }, ...(split ? SPLIT_TABS : COLOUR_TABS).map((t) => h('button', {
    role: 'tab', 'aria-selected': String(t === tab), class: t === tab ? 'on' : '',
    onclick: () => { if (split) S.stab = t; else S.tab = t; renderEditor(); },
  }, TAB_NAME[t], tabHas(t) ? h('span', { class: 'dot' }) : null)));
  const resetPage = () => {
    if (bal) delete l.tone_balance;
    else if (split) { if (l.split) setSplit({ ...l.split, [tab]: 0 } as Split); }
    else l[tab as 'sat'].fill(0);
    renderEditor(); changed();
  };
  const ctl = bal ? null : h('div', { class: 'hw-ctl' },
    h('button', { class: 'icon', title: 'Previous colour (front dial)', 'aria-label': 'Previous colour', onclick: () => move(-1) }, '‹'),
    selName,
    h('button', { class: 'icon', title: 'Next colour (front dial)', 'aria-label': 'Next colour', onclick: () => move(1) }, '›'));

  if (!split) {
    const hp = helpParts('Color wheel (HSL)', [
      'Changes the 12 colours of the wheel one at a time, as the camera\'s colour wheel: Hue (turns a colour toward its clockwise neighbour, +: Yellow → Orange), Saturation (how strong it is), Luminance (darker or brighter), ±5 each.',
      'The bar under the wheel shows the selected colour\'s H, S and L together, as the camera from v0.41; a letter opens its page. On Saturation, ‹ past the first colour (or › past the last) gives all colours at once, "Sat. All": the value then moves all 12 together.',
      'How to use: pick a page, then drag a colour\'s corner out (+) or in (−), or pick a colour with ‹ › and use the bar or ↑ ↓ on the wheel. Double-click a colour on the ring to zero it; Reset page zeroes the whole page.',
      'On the camera (v0.41): Picture Mode › Color wheel; the front dial picks the colour, the rear dial sets it, INFO steps H, S, L. Up to v0.40.3 the same values are on the Color, Hue and Luminance pages.']);
    return h('div', { class: 'group cam' },
      h('div', { class: 'cam-head' }, h('span', { class: 'lbl' }, pmIcon('wheel'), 'Color wheel (HSL)', hp.q),
        h('button', { class: 'link', onclick: resetPage }, 'Reset page')),
      tabs, hp.box, svg, ctl, bar);
  }
  const s = sp(), tbNote = bal && !l.split ? h('p', { class: 'help' }, 'This film has no split tone yet: Balance does nothing until Shadows or Highlights has a colour.') : null;
  const hp = helpParts('Split toning', [
    'Tints the shadows and the highlights of the photo toward one colour each. Shadows and Highlights: pick the colour on the wheel, then set the strength 0–10 (10 = v0.26\'s +5); one colour each. Balance (Tone Balance, −5 to +5) moves where the two tints meet: − lets the shadow colour reach further up, + lets the highlight colour reach further down.',
    'How to use: pick Shadows or Highlights, click a colour (or ‹ ›), then set the strength with the bar; Balance has no wheel, only its value. The bar shows S, B and H together.',
    fwLine('Firmware', 'split toning needs v0.26; the odd steps (1, 3 … 9) and Balance need v0.28.'),
    'On the camera (v0.41): Picture Mode › Split toning, its own row under the Color wheel; INFO steps Shadows, Balance, Highlights. Up to v0.40.3: the Color wheel\'s Shadows and Highlights pages and the Tone Balance row.']);
  return h('div', { class: 'group cam' },
    h('div', { class: 'cam-head' }, h('span', { class: 'lbl' }, pmIcon('tb'), 'Split toning', hp.q),
      h('button', { class: 'link', onclick: resetPage }, 'Reset page')),
    tabs, hp.box,
    !om3Fw25() ? h('p', { class: 'warn' }, h('b', {}, 'Needs firmware v0.26: '), 'Export is set to an older firmware, so split toning is not previewed or saved. Choose "v0.26 or later" under Export › Firmware on the camera.') : null,
    om3Fw25() && !om3Fw28() && (toSteps(s.sh) % 2 || toSteps(s.hl) % 2) ? h('p', { class: 'warn' }, h('b', {}, 'Half steps need firmware v0.28: '), 'the export is set to an older firmware, so odd strengths are saved and previewed one step higher. Choose "v0.28 or later" under Export › Firmware on the camera.') : null,
    bal && !om3Fw28() ? h('p', { class: 'warn' }, h('b', {}, 'Needs firmware v0.28: '), 'the export is set to an older firmware, so Balance is not previewed or saved. Choose "v0.28 or later" under Export › Firmware on the camera.') : null,
    svg, ctl, bar, tbNote);
}

/** The Tone Curve's first page (the camera's Highlight & Shadow): the five-point tone curve, as the camera from v0.41 (camera-tested as p4, 2026-11-23): Blacks,
 *  Shadows, Midtones, Highlights and Whites, one curve through all five. Drag a point on the curve up or down, or use
 *  the sliders. (Up to v0.40.3 Blacks / Whites had their own grid row on the camera; the values are the same.) */
const TONE_KEYS: [keyof Tone, number, string, string][] = [
  ['blacks', 0, 'Blk', 'Blacks'], ['shadows', 0.25, 'Sh', 'Shadows'], ['midtones', 0.5, 'Mid', 'Midtones'], ['highlights', 0.75, 'Hi', 'Highlights'], ['whites', 1, 'Wht', 'Whites']];
function tonePanel(l: Look, changed: () => void): HTMLElement {
  const { svg, draw: drawCurve, X, Y } = toneCurve(l.tone);
  const syncs: (() => void)[] = [];
  const lim = (k: keyof Tone) => (k === 'blacks' || k === 'whites' ? OM3.bw : toneLimit(k));
  const row = (k: keyof Tone, label: string) => {
    const { inp, out } = slider(-lim(k), lim(k), l.tone[k], (v) => { l.tone[k] = v; draw(); changed(); }, undefined, label);
    syncs.push(() => { inp.value = String(l.tone[k]); out.textContent = signed(l.tone[k]); });
    return h('div', { class: 'crow' }, h('span', { class: 'cname' }, label), steps(inp), out);
  };
  const STEP = 9;   // px of drag per step
  const knobs = TONE_KEYS.map(([k, , , name]) => {
    const end = k === 'blacks' || k === 'whites';
    const g = svgEl('g', { class: `tc-knob${end ? ' end' : ''}`, tabindex: 0, role: 'slider', 'aria-label': `${name}: drag up or down` });
    // the camera marks the ends with a big dot, the three between with a small one; ours: a cross on Sh / Mid / Hi
    g.append(svgEl('circle', { r: 10, class: 'hit' }), ...(end ? [] : [svgEl('path', { d: 'M-6,0H6M0,-6V6', class: 'cross' })]), svgEl('circle', { r: end ? 4.5 : 3.5, class: 'pip' }));
    let d: { id: number; y: number; v0: number } | null = null;
    g.addEventListener('pointerdown', (e) => { if (e.button) return; d = { id: e.pointerId, y: e.clientY, v0: l.tone[k] }; g.setPointerCapture(e.pointerId); e.preventDefault(); e.stopPropagation(); });
    g.addEventListener('pointermove', (e) => {
      if (!d || e.pointerId !== d.id) return;
      const scale = svg.viewBox.baseVal.height / svg.getBoundingClientRect().height;
      const v = Math.max(-lim(k), Math.min(lim(k), d.v0 + Math.round(((d.y - e.clientY) * scale) / STEP)));
      if (v !== l.tone[k]) { l.tone[k] = v; draw(); changed(); }
    });
    const up = (e: PointerEvent) => { if (d && e.pointerId === d.id) { d = null; checkpoint(); } };
    g.addEventListener('pointerup', up); g.addEventListener('pointercancel', up);
    g.addEventListener('keydown', (e) => {
      const key = (e as KeyboardEvent).key;
      if (key !== 'ArrowUp' && key !== 'ArrowDown') return;
      l.tone[k] = Math.max(-lim(k), Math.min(lim(k), l.tone[k] + (key === 'ArrowUp' ? 1 : -1))); draw(); changed(); checkpoint(); e.preventDefault();
    });
    g.addEventListener('dblclick', () => { l.tone[k] = 0; draw(); changed(); checkpoint(); });
    svg.append(g);
    return g;
  });
  function draw() {
    drawCurve();
    const t = previewToneLut(l.tone, 128);
    TONE_KEYS.forEach(([k, x], j) => {
      const i = Math.round(x * 128);
      knobs[j].setAttribute('transform', `translate(${X(x).toFixed(1)},${Y(t[i]).toFixed(1)})`);
      knobs[j].classList.toggle('on', l.tone[k] !== 0);
      knobs[j].setAttribute('aria-valuenow', String(l.tone[k]));
    });
    syncs.forEach((f) => f());
    // the camera's top line (v0.41): all five values
    top.replaceChildren(...TONE_KEYS.map(([k, , t]) => h('span', { class: l.tone[k] ? 'on' : '' }, t, ' ', l.tone[k] ? signed(l.tone[k]) : '±0')));
    warn.replaceChildren(...(Math.abs(l.tone.blacks) > 5 || Math.abs(l.tone.whites) > 5 ? [needs28('Blacks / Whites past ±5')].filter(Boolean) as Node[] : []));
  }
  const top = h('div', { class: 'tc-top' }), warn = h('div', {});
  const rows = TONE_KEYS.map(([k, , , name]) => row(k, name));
  draw();
  return h('div', {}, h('div', { class: 'cam-screen-wrap' }, top, svg), ...rows, warn);
}
const toneChanged = (l: Look) => TONE_KEYS.some(([k]) => l.tone[k]);

/** The Tone Curve's R / G / B pages (feature/rgb-curves, camera-tested 2026-11-15; one row with Highlight & Shadow
 *  since menu-order): a curve each for red, green and blue with 5 points at 0 / 25 / 50 / 75 / 100 %, −7..+7 each.
 *  On the camera INFO steps the pages, the front dial the point, the rear dial up / down. Drawn as Lightroom's: the
 *  area above the diagonal toward the colour, below toward its complement, the chosen curve alone, in white. */
const RGB_TINT: Record<Channel, [string, string]> = { r: ['#ff3030', '#30ffff'], g: ['#30ff30', '#ff30ff'], b: ['#3c78ff', '#ffff30'] };
const RGB_NAME: Record<Channel, string> = { r: 'Red', g: 'Green', b: 'Blue' };
const RGB_PT: [string, string][] = [['Black', '0 %'], ['Shadows', '25 %'], ['Mid', '50 %'], ['Highlights', '75 %'], ['White', '100 %']];
function rgbPanel(l: Look, changed: () => void): HTMLElement {
  const S0 = 200, P = 8, W = S0 - 2 * P;
  const X = (v: number) => P + v * W, Y = (v: number) => P + (1 - v) * W;
  const ch = () => S.rgb;
  const get = (c: Channel, i: number) => l.rgb?.[c][i] ?? 0;
  const set = (c: Channel, i: number, v: number) => {
    v = Math.max(-CURVE_MAX, Math.min(CURVE_MAX, v));
    if (v === get(c, i)) return false;
    (l.rgb ??= flatCurves())[c][i] = v;
    if (!hasCurves(l)) delete l.rgb;
    return true;
  };
  const svg = svgEl('svg', { viewBox: `0 0 ${S0} ${S0}`, width: S0, height: S0, class: 'tone-curve rgb-curve cam-screen', role: 'img', 'aria-label': 'RGB curves: stock input to look output, per colour' });
  svg.append(svgEl('rect', { x: P, y: P, width: W, height: W, class: 'tc-frame' }));
  // the tint: one solid colour each side of the diagonal, as the camera's graph (its tints 0x50 / 255 of the way)
  const halves = [`M${X(0)},${Y(0)}L${X(0)},${Y(1)}L${X(1)},${Y(1)}Z`, `M${X(0)},${Y(0)}L${X(1)},${Y(0)}L${X(1)},${Y(1)}Z`]
    .map((d) => svgEl('path', { d, 'fill-opacity': 0.31 }));
  svg.append(...halves);
  for (const q of [0.25, 0.5, 0.75]) {          // the camera page's quarter lines (the points sit on them)
    svg.append(svgEl('line', { x1: X(q), y1: Y(0), x2: X(q), y2: Y(1), class: 'tc-grid' }));
    svg.append(svgEl('line', { x1: X(0), y1: Y(q), x2: X(1), y2: Y(q), class: 'tc-grid' }));
  }
  svg.append(svgEl('line', { x1: X(0), y1: Y(0), x2: X(1), y2: Y(1), class: 'tc-ident' }));
  const path = svgEl('path', { class: 'rc-curve', d: '' });
  svg.append(path);
  const STEP = 9;   // px of drag per step
  const knobs = RGB_PT.map(([name, at], i) => {
    const g = svgEl('g', { class: 'tc-knob', tabindex: 0, role: 'slider', 'aria-valuemin': -CURVE_MAX, 'aria-valuemax': CURVE_MAX });
    g.append(svgEl('circle', { r: 10, class: 'hit' }), svgEl('circle', { r: 4, class: 'pip' }));
    let d: { id: number; y: number; v0: number } | null = null;
    g.addEventListener('pointerdown', (e) => { if (e.button) return; d = { id: e.pointerId, y: e.clientY, v0: get(ch(), i) }; g.setPointerCapture(e.pointerId); e.preventDefault(); e.stopPropagation(); });
    g.addEventListener('pointermove', (e) => {
      if (!d || e.pointerId !== d.id) return;
      const scale = svg.viewBox.baseVal.height / svg.getBoundingClientRect().height;
      if (set(ch(), i, d.v0 + Math.round(((d.y - e.clientY) * scale) / STEP))) { draw(); changed(); }
    });
    const end = (e: PointerEvent) => { if (d && e.pointerId === d.id) { d = null; checkpoint(); } };
    g.addEventListener('pointerup', end); g.addEventListener('pointercancel', end);
    g.addEventListener('keydown', (e) => {
      const key = (e as KeyboardEvent).key;
      if (key !== 'ArrowUp' && key !== 'ArrowDown') return;
      if (set(ch(), i, get(ch(), i) + (key === 'ArrowUp' ? 1 : -1))) { draw(); changed(); checkpoint(); }
      e.preventDefault();
    });
    g.addEventListener('dblclick', () => { if (set(ch(), i, 0)) { draw(); changed(); checkpoint(); } });
    g.setAttribute('aria-label', `${name} (${at}): drag up or down`);
    svg.append(g);
    return g;
  });
  const top = h('div', { class: 'tc-top' });
  const rowsBox = h('div', {});
  // what the photo gets: t -> t + D(t), clamped, kept rising (as the camera's st_run)
  const out = (c: Channel) => {
    const D = curveDelta(l.rgb?.[c] ?? [0, 0, 0, 0, 0]), o: number[] = []; let mx = 0;
    for (let i = 0; i <= 128; i++) { const t = (i / 128) * 4095; mx = Math.max(mx, Math.min(4095, Math.max(0, t + D(t)))); o.push(mx / 4095); }
    return o;
  };
  const syncs: (() => void)[] = [];
  function draw() {
    path.setAttribute('d', out(ch()).map((v, i) => `${i ? 'L' : 'M'}${X(i / 128).toFixed(1)},${Y(v).toFixed(1)}`).join(''));
    halves.forEach((p, side) => p.setAttribute('fill', RGB_TINT[ch()][side]));
    RGB_PT.forEach((_, i) => {
      const v = get(ch(), i), t = i * 1024 - (i === 4 ? 1 : 0);
      knobs[i].setAttribute('transform', `translate(${X(i / 4).toFixed(1)},${Y(Math.max(0, Math.min(4095, t + v * CURVE_STEP)) / 4095).toFixed(1)})`);
      knobs[i].setAttribute('class', `tc-knob${v ? ' on' : ''}`);
      knobs[i].setAttribute('aria-valuenow', String(v));
    });
    top.replaceChildren(h('span', { class: `on rgb-letter rc-${ch()}`, title: RGB_NAME[ch()] }, ch().toUpperCase()), ...RGB_PT.map((_, i) => h('span', { class: get(ch(), i) ? 'on' : '' }, get(ch(), i) ? signed(get(ch(), i)) : '±0')));
    syncs.forEach((f) => f());
  }
  function buildRows() {
    syncs.length = 0;
    rowsBox.replaceChildren(...RGB_PT.map(([name, at], i) => {
      const { inp, out: o } = slider(-CURVE_MAX, CURVE_MAX, get(ch(), i), (v) => { if (set(ch(), i, v)) { draw(); changed(); } }, undefined, `${RGB_NAME[ch()]} ${name}`);
      syncs.push(() => { inp.value = String(get(ch(), i)); o.textContent = signed(get(ch(), i)); });
      return h('div', { class: 'crow', title: `Point ${i + 1} on the camera (front dial): the ${RGB_NAME[ch()].toLowerCase()} channel at ${at} of the brightness range` }, h('span', { class: 'cname' }, `${i + 1} · ${name}`), steps(inp), o);
    }));
  }
  buildRows(); draw();
  return h('div', {}, h('div', { class: 'cam-screen-wrap' }, top, svg), rowsBox);
}

/** Tone Curve (menu-order, 2026-12-12): the camera's Highlight & Shadow row, whose INFO steps Tone (the five points),
 *  Red, Green and Blue. Here: Tone (the five points) or R / G / B, a '*' on each one that is changed. */
function toneCurvePanel(l: Look, changed: () => void): HTMLElement {
  const pages: [string, string, boolean][] = [['tone', 'Tone', toneChanged(l)], ...CHANNELS.map((c): [string, string, boolean] => [c, c.toUpperCase(), !!l.rgb?.[c].some((x) => x)])];
  const at = S.toneRgb ? S.rgb : 'tone';
  const chips = h('div', { class: 'seg rgb-ch', role: 'radiogroup', 'aria-label': 'Tone Curve page' }, ...pages.map(([k, name, ch]) => h('button', {
    role: 'radio', 'aria-checked': String(k === at), class: `rc-chip rc-${k}${k === at ? ' on' : ''}`, title: `${k === 'tone' ? 'Five-point tone curve' : `${RGB_NAME[k as Channel]} curve`}${ch ? ' (changed)' : ''}`,
    onclick: () => { S.toneRgb = k !== 'tone'; if (S.toneRgb) S.rgb = k as Channel; renderEditor(); },
  }, name, ch ? '*' : '')));
  const hp = helpParts('Tone Curve', [
    'Tone: the camera\'s tone curve for this film, five points: Blacks and Whites (the curve\'s two ends) and Shadows, Midtones and Highlights between them. + brightens that part of the picture, − darkens it; Shadows − and Highlights + together give more contrast, the other way round a softer, flatter look. Blacks + lifts the darkest tones (faded blacks), Whites − tones the lightest down.',
    'R, G, B: a curve each for red, green and blue, 5 points from black (0 %) to white (100 %), −7 to +7 each. Raise a colour\'s points to add that colour where those points are; lower them to take it away (above the diagonal the picture moves toward the colour, below it toward its opposite). For example, blue up at the shadows and down at the highlights gives cool shadows and warm lights.',
    'How to use: pick Tone, R, G or B, then drag a point up or down on the curve, or use its slider or ↑ ↓; double-click a point to zero it. Reset clears the whole Tone Curve.',
    fwLine('Firmware v0.28', 'Blacks and Whites −7 to +7 (±5 on older firmware).'),
    fwLine('Firmware v0.30', 'R, G, B saved with your looks as OM3MOD/CURVES.BIN (Export › Save to the SD card).'),
    'On the camera: Picture Mode › Tone Curve (the Highlight & Shadow row): INFO steps Tone, Red, Green and Blue; on each the front dial picks the point (1–5), the rear dial its level. Up to v0.41 the colours had their own RGB row, and INFO stepped the five points through Sh / Hi, Mid and Blk / Wht pages.']);
  return h('div', { class: 'group cam' },
    h('div', { class: 'cam-head' }, h('span', { class: 'lbl' }, 'Tone Curve', hp.q),
      toneChanged(l) || hasCurves(l) ? h('button', { class: 'link', onclick: () => { for (const [k] of TONE_KEYS) l.tone[k] = 0; delete l.rgb; renderEditor(); changed(); } }, 'Reset') : null),
    hp.box, chips,
    S.toneRgb ? rgbPanel(l, changed) : tonePanel(l, changed));
}

/** Colour mix (the camera's Mix row; feature/rgb-curves, camera-tested test 6, 2026-11-15): for red, green and blue a
 *  strength (Sat) and a hue, −7..+7 each. On the camera INFO picks the colour (shared with the RGB row), the front dial
 *  the hue, the rear dial the strength; its page is a ring with the three colours as dots (angle = hue, distance =
 *  strength). Here the same ring, R / G / B and two sliders. Preview only: not in LOOKS.BIN yet. */
const MIX_TOWARD: Record<Channel, string> = { r: 'yellow', g: 'cyan', b: 'purple' };
function mixPanel(l: Look, changed: () => void): HTMLElement {
  const ch = () => S.rgb, j = (c: Channel) => CHANNELS.indexOf(c);
  const get = (c: Channel, k: 0 | 1) => l.mix?.[2 * j(c) + k] ?? 0;          // k 0 = hue, 1 = strength
  const set = (c: Channel, k: 0 | 1, v: number) => {
    v = Math.max(-MIX_MAX, Math.min(MIX_MAX, v));
    if (v === get(c, k)) return false;
    (l.mix ??= flatMix())[2 * j(c) + k] = v;
    if (!hasMix(l)) delete l.mix;
    return true;
  };
  // the camera's page (firmware mx_pre / mx_line, rgbpics.py MX_ANG, mix_wheel): no box, each third tinted toward its colour, three grey lines from the centre to the
  // outer ring splitting it in thirds between the colours (-30, 90, 210 deg), rings r 63, 98, 133 (Sat -7, 0, +7),
  // red at the top, green lower right, blue lower left (screen y down: -90, 30, 150 deg); each colour's dot at its start
  // + 5 deg per Hue step (+ = clockwise, toward the next colour) and radius 98 + 5 per Sat step; start marks,
  // white spokes from the centre; the chosen dot r 13 in its bright colour on a white r 16, the others r 8, dim.
  // Lines in the curve graph's style: rings, splits and marks thin as its grid, spokes the curve's ink.
  const S0 = 300, C = 150, R = 98, RS = 5, START = [-90, 30, 150];
  const BRIGHT: Record<Channel, string> = { r: '#ff6a2a', g: '#22e83a', b: '#4d7dff' }, DIM: Record<Channel, string> = { r: '#b3470f', g: '#1f8f2a', b: '#2e4f9f' };
  const svg = svgEl('svg', { viewBox: `0 0 ${S0} ${S0}`, width: 200, height: 200, class: 'mix-ring cam-screen', role: 'img', 'aria-label': 'Colour mix, as on the camera: each colour as a dot, turned by its hue, out or in by its saturation' });
  const at = (deg: number, r: number) => [C + r * Math.cos((deg * Math.PI) / 180), C + r * Math.sin((deg * Math.PI) / 180)];
  const RINGS = [R - 7 * RS, R, R + 7 * RS];   // Sat -7, 0, +7 (firmware MX_RINGS); the splits end at the outer one
  // each colour's third (its start +- 60 deg) out to the outer ring in its tint (firmware rgbpics.wheel_argb)
  const THIRD: Record<Channel, string> = { r: '#6b2a2a', g: '#2a6b2a', b: '#2e416b' }, R3 = RINGS[2] + 1.5;
  START.forEach((a, i) => {
    const [x1, y1] = at(a - 60, R3), [x2, y2] = at(a + 60, R3);
    svg.append(svgEl('path', { d: `M${C},${C}L${x1.toFixed(1)},${y1.toFixed(1)}A${R3},${R3} 0 0 1 ${x2.toFixed(1)},${y2.toFixed(1)}Z`, fill: THIRD[CHANNELS[i]], 'fill-opacity': 0.33 }));
  });
  START.forEach((a) => {
    const [x2, y2] = at(a + 60, RINGS[2]);
    svg.append(svgEl('line', { x1: C, y1: C, x2, y2, class: 'tc-grid' }));
  });
  RINGS.forEach((r) => svg.append(svgEl('circle', { cx: C, cy: C, r, fill: 'none', class: 'tc-grid' })));
  START.forEach((a) => { const [x1, y1] = at(a, R - 9), [x2, y2] = at(a, R + 9); svg.append(svgEl('line', { x1, y1, x2, y2, class: 'tc-grid' })); });
  const spokes = CHANNELS.map(() => svgEl('line', { x1: C, y1: C, class: 'mx-spoke' }));
  spokes.forEach((sp) => svg.append(sp));
  svg.append(svgEl('circle', { cx: C, cy: C, r: 1.5, class: 'mx-centre' }));
  const dots = CHANNELS.map((c) => {
    const g = svgEl('g', { class: 'mx-dot' });
    const ring = svgEl('circle', { r: 16, fill: '#fff' }), pip = svgEl('circle', { r: 8, fill: DIM[c] });
    g.append(svgEl('circle', { r: 20, fill: 'transparent' }), ring, pip);
    g.addEventListener('click', () => { S.rgb = c; buildRows(); draw(); });
    return { g, ring, pip };
  });
  const top = h('div', { class: 'tc-top mx-top' });   // the letter centred over the ring, as the camera's header (test 11)
  const chips = h('div', { class: 'seg rgb-ch', role: 'radiogroup', 'aria-label': 'Mix colour' });
  const rowsBox = h('div', {});
  const syncs: (() => void)[] = [];
  function draw() {
    CHANNELS.forEach((c, i) => {
      const [x, y] = at(START[i] + 5 * get(c, 0), R + RS * get(c, 1)), sel = c === ch();
      spokes[i].setAttribute('x2', x.toFixed(1)); spokes[i].setAttribute('y2', y.toFixed(1));
      dots[i].g.setAttribute('transform', `translate(${x.toFixed(1)},${y.toFixed(1)})`);
      dots[i].ring.setAttribute('visibility', sel ? 'visible' : 'hidden');
      dots[i].pip.setAttribute('r', sel ? '13' : '8'); dots[i].pip.setAttribute('fill', sel ? BRIGHT[c] : DIM[c]);
    });
    svg.append(...dots.filter((_, i) => CHANNELS[i] !== ch()).map((d) => d.g), dots[j(ch())].g);
    const val = (v: number) => (v ? signed(v) : '±0');
    top.replaceChildren(h('span', { class: get(ch(), 1) ? 'on' : '' }, 'Sat ', val(get(ch(), 1))),
      h('span', { class: 'on rgb-letter', style: `color:${BRIGHT[ch()]}`, title: RGB_NAME[ch()] }, ch().toUpperCase()),   // the camera's header: R / G / B (try/v0.30 7a92cd3)
      h('span', { class: get(ch(), 0) ? 'on' : '' }, 'Hue ', val(get(ch(), 0))));
    const changedC = (c: Channel) => !!(get(c, 0) || get(c, 1));
    chips.replaceChildren(...CHANNELS.map((c) => h('button', {
      role: 'radio', 'aria-checked': String(c === ch()), class: `rc-chip rc-${c}${c === ch() ? ' on' : ''}`, title: `${RGB_NAME[c]}${changedC(c) ? ' (changed)' : ''}`,
      onclick: () => { S.rgb = c; buildRows(); draw(); },
    }, c.toUpperCase(), changedC(c) ? '*' : '')));
    syncs.forEach((f) => f());
  }
  function buildRows() {
    syncs.length = 0;
    const row = (k: 0 | 1, name: string, tip: string) => {
      const { inp, out: o } = slider(-MIX_MAX, MIX_MAX, get(ch(), k), (v) => { if (set(ch(), k, v)) { draw(); changed(); } }, undefined, `${RGB_NAME[ch()]} ${name}`);
      syncs.push(() => { inp.value = String(get(ch(), k)); o.textContent = signed(get(ch(), k)); });
      return h('div', { class: 'crow', title: tip }, h('span', { class: 'cname' }, name), steps(inp), o);
    };
    rowsBox.replaceChildren(
      row(1, 'Sat', `Rear dial on the camera (Saturation): + makes ${RGB_NAME[ch()].toLowerCase()} stronger, − weaker`),
      row(0, 'Hue', `Front dial on the camera: + turns ${RGB_NAME[ch()].toLowerCase()} toward ${MIX_TOWARD[ch()]}, − the other way`));
  }
  buildRows(); draw();
  const hp = helpParts('Color Mix', [
    'Mixes the camera\'s red, green and blue into each other, before the curves and the colour wheel, so whole families of colours move together. Sat makes a colour stronger or weaker (its dot moves out or in); Hue turns it: red toward yellow, green toward cyan, blue toward purple (clockwise on the ring). Greys stay grey.',
    'How to use: pick R, G or B, then drag its dot on the ring, or use the Sat and Hue sliders (−7 to +7). Reset clears the mix.',
    fwLine('Firmware v0.30', 'saved with your looks as OM3MOD/CURVES.BIN (Export › Save to the SD card); the camera takes it at the next half-press, for each film that is still as you saved it.'),
    'On the camera: Picture Mode › Mix: INFO picks R / G / B, the front dial Hue, the rear dial Sat.']);
  return h('div', { class: 'group cam' },
    h('div', { class: 'cam-head' }, h('span', { class: 'lbl' }, pmIcon('mix'), 'Color Mix', hp.q),
      hasMix(l) ? h('button', { class: 'link', onclick: () => { delete l.mix; renderEditor(); changed(); } }, 'Reset') : null),
    hp.box,
    chips,
    h('div', { class: 'cam-screen-wrap' }, top, svg), rowsBox);
}

/** Channel Swap (the camera's Picture Mode row, firmware v0.41): swaps two of the camera's colour channels, or
 *  turns the three round, before the colour mix; for infrared-film looks. Saved in CURVES.BIN v2 (byte 19). */
function swapRow(l: Look, changed: () => void): HTMLElement {
  const cur = l.swap ?? 0;
  const sel = h('select', { 'aria-label': 'Channel Swap for this film', onchange: (e: Event) => {
    const s = Number((e.target as HTMLSelectElement).value);
    if (s) l.swap = s; else delete l.swap;
    renderEditor(); changed(); checkpoint();
  } }, ...SWAP_NAMES.map((t, i) => h('option', { value: String(i), selected: i === cur }, t)));
  return h('div', { class: 'group cam rows' },
    withHelp(h('div', { class: 'crow' }, h('span', { class: 'cname' }, 'Channel Swap'), sel), 'Channel Swap', [
      'Swaps the camera\'s colour channels before the colour mix, for false-colour looks such as infrared film: R-G swaps red and green (green leaves turn red), G-B green and blue, R-B red and blue; GBR and BRG turn all three round. Off: as the camera sees it.',
      'B&W makes the film black and white, with the camera\'s Monochrome filters: B&W keeps the colours\' natural brightness, Yellow darkens blue a little, Orange more, Red a lot (dramatic skies, lighter skin), Green lightens leaves and darkens reds. Color Mix then acts as your own colour filter, split toning tints the greys (sepia, cool) and Halation glows grey. The colour wheel has no colour left to change.',
      'How to use: pick a swap, then shape the colours with Color Mix, the curves and the colour wheel as usual.',
      fwLine('Firmware v0.41', 'saved with your looks in OM3MOD/CURVES.BIN; on the camera it is the Channel Swap row at the end of Picture Mode. Older firmware ignores the whole CURVES.BIN while a film has a swap.')]),
    cur && !om3Fw41() ? h('p', { class: 'help' }, 'Choose firmware v0.41 or later under Export to save the swap to the card.') : null);
}

/** WB: the camera's fine-tune grid, A–B across and G–M up and down (−7..+7). Click a square, or use the arrow keys. */
function wbPanel(l: Look, changed: () => void): HTMLElement {
  // As the camera's WB fine-tune screen: a square with a coloured edge per direction (G up, M down, B left, A right),
  // the four letters in small boxes outside it, and a cross-hair marker; −7..+7 each way.
  const N = OM3.wb, CELL = 12, PAD = 34, BOX = CELL * (2 * N + 1), SZ = PAD * 2 + BOX;
  const svg = svgEl('svg', { viewBox: `0 0 ${SZ} ${SZ}`, class: 'wb-grid cam-screen', role: 'slider', tabindex: 0, 'aria-label': 'White balance shift: left and right for A–B, up and down for G–M' });
  const X = (ab: number) => PAD + (ab + N + 0.5) * CELL, Y = (gm: number) => PAD + (N - gm + 0.5) * CELL;
  svg.append(svgEl('rect', { x: 0, y: 0, width: SZ, height: SZ, rx: 14, class: 'cs-bg' }),
    svgEl('rect', { x: PAD, y: PAD, width: BOX, height: BOX, class: 'wb-box' }));
  for (let i = -N; i <= N; i++) if (i) {   // faint steps along the two centre lines
    svg.append(svgEl('line', { x1: X(i), y1: Y(0) - 2, x2: X(i), y2: Y(0) + 2, class: 'wb-tick' }), svgEl('line', { x1: X(0) - 2, y1: Y(i), x2: X(0) + 2, y2: Y(i), class: 'wb-tick' }));
  }
  const edge = (x1: number, y1: number, x2: number, y2: number, c: string) => svgEl('line', { x1, y1, x2, y2, class: `wb-edge ${c}` });
  svg.append(edge(PAD, PAD, PAD + BOX, PAD, 'g'), edge(PAD, PAD + BOX, PAD + BOX, PAD + BOX, 'm'), edge(PAD, PAD, PAD, PAD + BOX, 'b'), edge(PAD + BOX, PAD, PAD + BOX, PAD + BOX, 'a'));
  const tag = (t: string, x: number, y: number, w: number, hh: number) => {
    const g = svgEl('g');
    g.append(svgEl('rect', { x: x - w / 2, y: y - hh / 2, width: w, height: hh, rx: 2, class: 'wb-tag' }));
    const e = svgEl('text', { x, y, class: 'wb-lab', 'text-anchor': 'middle', 'dominant-baseline': 'central' }); e.textContent = t; g.append(e);
    return g;
  };
  svg.append(tag('G', SZ / 2, PAD / 2 - 1, 46, 18), tag('M', SZ / 2, SZ - PAD / 2 + 1, 46, 18), tag('B', PAD / 2 - 1, SZ / 2, 18, 46), tag('A', SZ - PAD / 2 + 1, SZ / 2, 18, 46));
  const dot = svgEl('g', { class: 'wb-dot' });
  dot.append(svgEl('path', { d: 'M-8,0H-3M3,0H8M0,-8V-3M0,3V8', class: 'wb-cross' }), svgEl('circle', { r: 3 }));
  svg.append(dot);
  const read = h('output', { class: 'wb-read' });
  const get = () => [l.wb?.a_b ?? 0, l.wb?.g_m ?? 0];
  function set(ab: number, gm: number) {
    ab = Math.max(-N, Math.min(N, ab)); gm = Math.max(-N, Math.min(N, gm));
    l.wb = ab || gm ? { a_b: ab, g_m: gm } : null; draw(); changed();
  }
  function draw() {
    const [ab, gm] = get();
    dot.setAttribute('transform', `translate(${X(ab)},${Y(gm)})`);
    read.textContent = `${ab ? `${ab < 0 ? 'B' : 'A'}${Math.abs(ab)}` : '0'}.${gm ? `${gm < 0 ? 'M' : 'G'}${Math.abs(gm)}` : '0'}`;   // as the camera writes it: A2.G1, B1.0, 0.M3
    svg.setAttribute('aria-valuetext', read.textContent);
  }
  // press anywhere on the grid and drag: the dot follows (like the camera's WB screen, by mouse)
  const cellAt = (e: PointerEvent) => {
    const r = svg.getBoundingClientRect(), x = ((e.clientX - r.left) / r.width) * SZ, y = ((e.clientY - r.top) / r.height) * SZ;
    return [Math.round((x - PAD) / CELL - 0.5) - N, N - Math.round((y - PAD) / CELL - 0.5)];
  };
  let dragId: number | null = null;
  svg.addEventListener('pointerdown', (e) => { if (e.button) return; dragId = e.pointerId; svg.setPointerCapture(e.pointerId); const [ab, gm] = cellAt(e); set(ab, gm); svg.focus({ preventScroll: true, focusVisible: false } as FocusOptions); e.preventDefault(); });
  svg.addEventListener('pointermove', (e) => { if (dragId !== e.pointerId) return; const [ab, gm] = cellAt(e), [a0, g0] = get(); if (ab !== a0 || gm !== g0) set(ab, gm); });
  const wbEnd = (e: PointerEvent) => { if (dragId === e.pointerId) { dragId = null; checkpoint(); } };
  svg.addEventListener('pointerup', wbEnd); svg.addEventListener('pointercancel', wbEnd);
  svg.addEventListener('keydown', (e) => {
    const [ab, gm] = get(), k = (e as KeyboardEvent).key;
    const d = ({ ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] } as Record<string, number[]>)[k];
    if (d) { set(ab + d[0], gm + d[1]); checkpoint(); e.preventDefault(); }
    else if (k === '0' || k === 'Delete' || k === 'Backspace') { set(0, 0); checkpoint(); e.preventDefault(); }
  });
  draw();
  const hp = helpParts('WB Compensation', [
    'Shifts the colour of the whole photo: A (amber, warmer) or B (blue, cooler) across, G (green) or M (magenta) up and down. From v0.40.1 picking the film sets it as the camera\'s own WB compensation (for the film\'s WB mode), so the super control panel shows it; before, it was added on top of the camera\'s own.',
    'How to use: click or drag on the grid, or use the arrow keys; 0 or Delete centres it. The read-out shows the shift as the camera writes it (for example A2.G1).',
    fwLine('Firmware v0.26.1', 'past ±5 (up to ±7).'),
    'On the camera: Picture Mode › WB grid.']);
  return h('div', { class: 'group cam' },
    h('div', { class: 'cam-head' }, h('span', { class: 'lbl' }, 'WB Compensation', hp.q), read,
      h('button', { class: 'link', onclick: () => { set(0, 0); checkpoint(); } }, 'Reset')),
    hp.box,
    wbModeRow(l, changed),
    svg);
}

/** v0.28 film WB: the WB mode (and Custom WB Kelvin) the camera switches to when this film is picked; the camera then
 *  remembers changes made on it per film. Auto = none of its own. Previewed as if the photo was taken in daylight. */
const WB_MODE_NAMES: [FilmWb['mode'] | 'auto', string][] = [['auto', 'Auto'], ['sunny', 'Sunny (5300 K)'], ['shade', 'Shade (7500 K)'],
  ['cloudy', 'Cloudy (6000 K)'], ['incandescent', 'Incandescent (3000 K)'], ['fluorescent', 'Fluorescent (4000 K)'], ['underwater', 'Underwater'],
  ['flash', 'Flash (5500 K)'], ['custom', 'Custom WB (Kelvin)']];
/** The camera's One-touch WB 1-4 (a measurement stored in the camera): not offered here (owner, 2026-11-12), shown only
 *  for a film that already has one (from a photo's code), so it is not lost. */
const WB_ONE_TOUCH: [FilmWb['mode'], string][] = [['one_touch_1', 'One-touch 1'], ['one_touch_2', 'One-touch 2'], ['one_touch_3', 'One-touch 3'], ['one_touch_4', 'One-touch 4']];
function wbModeRow(l: Look, changed: () => void): HTMLElement {
  const mode = l.film_wb?.mode ?? 'auto';
  const sel = h('select', { 'aria-label': 'WB mode for this film', onchange: (e: Event) => {
    const m = (e.target as HTMLSelectElement).value as FilmWb['mode'] | 'auto';
    if (m === 'auto') delete l.film_wb; else l.film_wb = m === 'custom' ? { mode: m, kelvin: l.film_wb?.kelvin ?? KELVIN.dflt } : { mode: m };
    renderEditor(); changed(); checkpoint();
  } }, ...[...WB_MODE_NAMES, ...WB_ONE_TOUCH.filter(([v]) => v === mode)].map(([v, t]) => h('option', { value: v, selected: v === mode }, t)));
  const kOut = h('output', {}, `${l.film_wb?.kelvin ?? KELVIN.dflt} K`);
  const kIn = l.film_wb?.mode === 'custom' ? h('input', {
    type: 'range', min: KELVIN.lo, max: KELVIN.hi, step: KELVIN.step, value: l.film_wb.kelvin ?? KELVIN.dflt, 'aria-label': 'Custom WB Kelvin',
    oninput: (e: Event) => { const k = Number((e.target as HTMLInputElement).value); kOut.textContent = `${k} K`; draft(() => { l.film_wb = { mode: 'custom', kelvin: k }; changed(); }); },
    onchange: checkpoint,
  }) : null;
  const odd = mode === 'underwater' || mode.startsWith('one_touch');
  return h('div', { class: 'wb-mode' },
    withHelp(h('div', { class: 'crow' }, h('span', { class: 'cname' }, 'WB mode'), sel), 'WB mode', [
      'The white balance the camera switches to when you pick this film, for example Sunny for a daylight film or 3200 K for a tungsten film. Auto: the film has none of its own and the camera keeps the WB you set.',
      'How to use: pick a mode; Custom WB adds a Kelvin slider. Changes you make on the camera afterwards are remembered for the film.',
      'In the preview: shown as if the photo was taken in daylight (5300 K); Underwater and the one-touch modes are not shown.',
      fwLine('Firmware v0.28', 'needed for a WB mode.')]),
    kIn ? h('div', { class: 'crow' }, h('span', { class: 'cname' }, 'Kelvin'), kIn, kOut) : null,
    mode !== 'auto' ? needs28('the WB mode') : null,
    mode !== 'auto' && odd ? h('p', { class: 'help' }, 'Not shown in the preview (it follows the water or your own measurement).') : null);
}

/** The firmware chosen under Export › Firmware on the camera (v0.41 or later by default, from 2026-12-12; v0.28 or later before). Settings a firmware can't
 *  take are left out of the preview as they are left out of its LOOKS.BIN: split toning before v0.26; Halation, Tone
 *  Balance, the film's WB mode and Blacks / Whites past ±5 before v0.28 (split toning then in whole v0.26 steps). */
const om3Fw25 = () => fwSetting() >= 25;
const om3Fw28 = () => fwSetting() >= 28;
const om3Fw41 = () => fwSetting() >= 41;   // card grain: CURVES.BIN v2 carries Film Grain 1..5, Grain Size and Halation Radius
const om3Fw42 = () => fwSetting() >= 42;   // Film ISO: FILMISO.BIN with the card files
function splitPv(l: Look): Look {
  const fw = fwSetting();
  if (fw >= 28) return l;
  const c = (v: number) => Math.max(-5, Math.min(5, v));
  const r: Look = { ...l, tone: { ...l.tone, blacks: c(l.tone.blacks), whites: c(l.tone.whites) } };
  delete r.halation; delete r.tone_balance; delete r.film_wb; delete r.rgb; delete r.mix; delete r.border; delete r.swap;
  if (r.split) r.split = fw >= 25 ? { ...r.split, sh: Math.round(r.split.sh), hl: Math.round(r.split.hl) } : undefined;
  if (!r.split) delete r.split;
  return r;
}
/** A note under a v0.28 setting while the export is for an older firmware. */
const needs28 = (what: string) => (om3Fw28() ? null : h('p', { class: 'warn' }, h('b', {}, 'Needs firmware v0.28: '),
  `the export is set to an older firmware, so ${what} is not previewed or saved. Choose "v0.28 or later" under Export › Firmware on the camera.`));

function refreshProblems() {
  const el = document.getElementById('problems');
  const probs = validateBank(O.bank), at = O.k * PER + O.v;
  if (el) { const mine = O.k < 0 ? (O.more[O.v] ? validateProfile(O.more[O.v]) : []) : probs.filter((p) => p.look === at); el.replaceChildren(...(mine.length ? [h('ul', { class: 'problems' }, ...mine.map((p) => h('li', {}, p.message)))] : [])); }
  const bad = new Set(probs.map((p) => p.look));
  document.querySelectorAll('#list li.look').forEach((li) => li.classList.toggle('bad', bad.has(Number((li as HTMLElement).dataset.at))));
}

// ---------------------------------------------------------------- preview
let srcData: ImageData | null = null;
/** One of your own photos (owner 2026-11-21: several at once): the file, read again when you pick it so only the picked
 *  one is kept large, a small copy for the grid, and its grid picture. Nothing leaves the browser. */
interface OwnPhoto { id: string; name: string; file: Blob; small: ImageData; big: ImageData | null; tile: HTMLCanvasElement; key?: string;
  /** A raw file (.ORF or DNG): the original, and its white balance (src/rawfile.ts, owner 2026-11-30). */
  raw?: { file: Blob; wb: RawWb; asShot: RawWb } }
/** A raw photo's white balance: kelvin and tint (as the Temperature / Tint sliders), and the exact gains when they
 *  come from the camera (as shot) or the eyedropper. */
interface RawWb { kelvin: number; tint: number; exact?: [number, number] }
/** The raw photo being shown: its decoded sensor data (kept for the one photo on show only) and last development. */
let rawOn: { id: string; raw: RawPhoto; lin: { w: number; h: number; rgb: Float32Array } | null } | null = null;
let rawPicking = false;
// a raw photo's white balance: at the top of the right sidebar (owner 2026-12-02), above the film's settings
const rawCtl: HTMLElement = h('div', { class: 'raw-wb', hidden: true });
const isRaw = (f: Blob & { name?: string }) => isRawName(f.name ?? '');
const own: OwnPhoto[] = [];
/** Your photos kept for your next visit (owner 2026-11-23): a preview-size copy of each in this browser's storage. */
const shelf = (() => { try { return typeof indexedDB === 'undefined' ? null : new PhotoShelf(idbPhotoKV()); } catch { return null; } })();
let keepWarned = false;
const keepFailed = () => { if (!keepWarned) { keepWarned = true; toast('This browser would not keep your photos: they are here until you close the page', 'err'); } };
let rawKeepWarned = false;
const rawKeepFailed = () => { if (!rawKeepWarned) { rawKeepWarned = true; toast('This browser has no room to keep the raw file: next time the photo is there as shot (add the raw file again for its white balance)', 'err'); } };
let ownSeq = 0;
const tileJobs = new JobQueue();
let canvas: HTMLCanvasElement;
let beforeCv: HTMLCanvasElement;
let pvEv = 0;   // the preview's Exposure in stops (src/exposure.ts): never in the look or the card
let beforeOf: ImageData | null = null;
let previewQueued = false;

/** Exposure under the photo (src/exposure.ts): preview only, in the camera's 1/3 EV steps, −3 to +3. */
function exposureSlider(): HTMLElement {
  const out = h('output', {}, '0 EV');
  const row = h('label', { class: 'ev', title: 'Preview only: shows the photo as if shot this many stops over (+) or under (−), with the film on. Not saved in the look, not sent to the camera. Double-click to go back to 0.' });
  let queued = false;
  const inp = h('input', { type: 'range', min: '-9', max: '9', step: '1', value: '0', 'aria-label': 'Exposure, preview only',
    oninput: () => {
      const v = Number(inp.value) / 3;
      out.textContent = evLabel(v); row.classList.toggle('on', v !== 0);
      if (queued) return;
      queued = true;
      requestAnimationFrame(() => { queued = false; pvEv = Number(inp.value) / 3; schedulePreview(); });
    },
    ondblclick: () => { inp.value = '0'; inp.dispatchEvent(new Event('input')); } });
  row.append(h('span', {}, 'Exposure'), inp, out, h('span', { class: 'ev-tag' }, 'preview only'));
  return row;
}

function buildPreview() {
  canvas = h('canvas', { class: 'pv', 'aria-label': 'Approximate preview of the selected look' });
  const thumbs = h('div', { class: 'thumbs' },
    ...samples().map((s) => h('button', { class: `thumb${S.image === s.id ? ' on' : ''}`, 'data-id': s.id, onclick: () => pickImage(s.id), title: s.label },
      h('img', { src: `./samples/${s.id}.jpg?v=${SAMPLE_REV}`, alt: s.label, loading: 'lazy' }))),
    h('button', { class: 'thumb own', onclick: () => $<HTMLInputElement>('#photo').click(), title: `Add up to ${MAX_OWN} of your own photos (they stay on this device)` },
      h('span', {}, '+ Your photos')));
  // before / after: the untouched photo on its own canvas, clipped at a line you drag on the photo (or arrow keys)
  beforeCv = h('canvas', { class: 'before', 'aria-hidden': 'true' }); beforeOf = null;
  const divider = h('div', { class: 'divider', role: 'slider', tabindex: '0', 'aria-label': 'Before and after divider', 'aria-valuemin': '0', 'aria-valuemax': '100' },
    h('span', { class: 'knob', 'aria-hidden': 'true' }, '‹ ›'));
  const frame = h('div', { class: 'pv-frame' }, canvas, beforeCv, divider);
  const setCut = (v: number) => {
    S.cut = Math.max(0, Math.min(100, v)); frame.style.setProperty('--cut', `${S.cut}%`);
    divider.setAttribute('aria-valuenow', String(Math.round(S.cut))); divider.setAttribute('aria-valuetext', `${Math.round(S.cut)}% before`);
  };
  let dragging = false;
  const at = (e: PointerEvent) => { const r = frame.getBoundingClientRect(); setCut(((e.clientX - r.left) / r.width) * 100); };
  frame.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    if (rawPicking) { pickRawWhite(frame, e); e.preventDefault(); return; }
    dragging = true; frame.setPointerCapture(e.pointerId); at(e); e.preventDefault();
  });
  frame.addEventListener('pointermove', (e) => { if (dragging) at(e); });
  frame.addEventListener('pointerup', () => { dragging = false; }); frame.addEventListener('pointercancel', () => { dragging = false; });
  divider.addEventListener('keydown', (e) => {
    const step = ({ ArrowLeft: -2, ArrowRight: 2, PageDown: -10, PageUp: 10 } as Record<string, number>)[e.key];
    if (step) { setCut(S.cut + step); e.preventDefault(); }
    else if (e.key === 'Home') { setCut(0); e.preventDefault(); } else if (e.key === 'End') { setCut(100); e.preventDefault(); }
  });
  setCut(S.cut);
  const aspectHelp = helpParts('Image Aspect', [
    'Shows the photo at one of the camera\'s Image Aspect shapes: 4:3 (the whole photo), 3:2, 16:9, 1:1, 3:4, and the crops 5:4, XPan and 21:9 (firmware v0.40).',
    'It is a camera setting, not part of the look: the preview makes the look on the whole photo, then cuts it as the camera does, and the Border sits inside the cut.',
    'How to use: pick a shape. On the camera: the super control panel or the Image Aspect menu.']);
  thumbs.prepend(h('span', { class: 'strip-lbl' }, 'Samples'));
  // owner 2026-12-02: "a scrollable film strip at the bottom like many other photo editors": your photos, then the samples
  const strip = h('div', { class: 'strip', 'aria-label': 'Photos' }, h('div', { id: 'own', class: 'own-photos' }), thumbs);
  strip.addEventListener('wheel', (e) => { if (Math.abs(e.deltaY) > Math.abs(e.deltaX)) { strip.scrollLeft += e.deltaY; e.preventDefault(); } }, { passive: false });
  $('#preview').replaceChildren(
    h('div', { class: 'pv-wrap' }, frame, (badgeL = h('span', { class: 'badge' }, 'Before')), (badgeR = h('span', { class: 'badge r' }, 'After · approximate')), libBar),
    h('div', { class: 'pv-opts' },
      exposureSlider(),
      comparePicker(),
      h('label', { class: 'aspect' },
        'Image Aspect ',
        h('select', { onchange: (e: Event) => { S.aspect = (e.target as HTMLSelectElement).value; try { localStorage.setItem('caduceus.om3.aspect', S.aspect); } catch { /* storage blocked */ } schedulePreview(); } },
          ...ASPECTS.map((a) => h('option', { value: a.id, selected: a.id === S.aspect }, a.label))), aspectHelp.q),
      h('span', { class: 'help' }, 'Includes Contrast, Sharp, Shading, Film Grain, Border, Glow, Halation and the lens corners.'),
      h('button', { class: 'link', onclick: () => $<HTMLInputElement>('#photo').click() }, 'Add your own photos…')),
    aspectHelp.box,
    strip,
    cmpTable,
    h('p', { class: 'help' }, 'Drag the line on the photo to compare before and after. Shading, grain, border, glow and the lens corners follow the camera\'s own maths, checked against photos from an OM-3; colours are close but not exact (strong blues and purples differ most), so check a new look on the camera. Your own photos never leave this browser: it keeps a copy of each for your next visit, until you remove it.'));
  renderOwn();
  pickImage(S.image);
  loadKept();
  document.addEventListener('keydown', (e) => { if (rawPicking && e.key === 'Escape') setRawPicking(false); });
}

async function pickImage(id: string) {
  S.image = id;
  document.querySelectorAll('.thumb, .own-tile').forEach((t) => t.classList.toggle('on', (t as HTMLElement).dataset.id === id));
  const p = own.find((x) => x.id === id);
  for (const o of own) if (o !== p) o.big = null;   // only the picked photo is kept large
  if (rawOn && rawOn.id !== id) rawOn = null;          // only the raw photo on show keeps its sensor data
  renderRawCtl();
  if (p) {
    if (p.raw && !rawOn) {
      try {
        // unpacked away from the page first (rawcache.ts): the page keeps working, the tile shows it is opening
        const tile = document.querySelector(`.own-tile[data-id="${CSS.escape(id)}"]`);
        tile?.classList.add('opening');
        await unpackAhead(p.raw.file, p.name).finally(() => tile?.classList.remove('opening'));
        if (S.image !== id) return;   // another photo was picked meanwhile
        rawOn = { id, raw: rawOpen(await p.raw.file.arrayBuffer(), p.name), lin: null };
        p.big = await rawDevelop(p, previewPx());
        const bmp = await createImageBitmap(p.big);     // the grid picture with the white balance kept from last time
        p.small = toImageData(bmp, bmp.width, bmp.height, TILE_PX, true); bmp.close(); drawTile(p);
      } catch { toast('That raw file could not be read again', 'err'); return; }
    } else if (!p.big) {
      try { p.big = (await readPhoto(p.file, { big: true, small: false })).big; } catch { toast('That photo could not be read again', 'err'); return; }
    }
    if (S.image === id) { srcData = p.big; renderRawCtl(); schedulePreview(); }
    // the raw photos beside it, unpacked ahead so stepping to them is quick
    const i = own.indexOf(p);
    void unpackBeside([own[i + 1], own[i - 1], own[i + 2], own[i - 2]].flatMap((x) => (x?.raw ? [{ file: x.raw.file, name: x.name }] : [])));
    return;
  }
  try {
    const img = new Image();
    img.src = `./samples/${id}.jpg?v=${SAMPLE_REV}`;
    await img.decode();
    srcData = toImageData(img, img.naturalWidth, img.naturalHeight);
    if (S.image === id) schedulePreview();
  } catch { toast('Could not load the sample image', 'err'); }
}

/** The preview's working size (long side, px): enough for the preview at this screen's pixel density (sharp on
 *  Retina), between 1024 and 2048 so the colour engine stays quick. */
function previewPx(): number {
  const pane = document.getElementById('preview');
  const css = Math.max(pane ? pane.clientWidth - 28 : 0, window.innerHeight * 0.7);
  return Math.max(1024, Math.min(2048, Math.ceil(css * (window.devicePixelRatio || 1))));
}

function toImageData(img: CanvasImageSource, w: number, h0: number, max = previewPx(), smooth = false): ImageData {
  const { w: W, h: H } = fitSize(w, h0, max);
  const c = document.createElement('canvas');
  c.width = W; c.height = H;
  const ctx = c.getContext('2d', { willReadFrequently: true })!;
  if (smooth) ctx.imageSmoothingQuality = 'high';   // the grid's small copies: a big step down, so no jaggies
  ctx.drawImage(img, 0, 0, W, H);
  return ctx.getImageData(0, 0, W, H);
}

/** A TIFF is read at most this big (long side, px): twice the preview's largest working size. */
const TIFF_PX = 4096;
/** One of your photos as an upright bitmap. TIFFs go through LookLab's own reader (only Safari opens them itself);
 *  wide-gamut ones (Adobe RGB, ProPhoto …) come back in sRGB, as the browser shows other photos. */
async function photoBitmap(f: Blob): Promise<ImageBitmap> {
  if (isTiff(new Uint8Array(await f.slice(0, 4).arrayBuffer()))) {
    const t = await decodeTiff(await f.arrayBuffer(), { maxSide: TIFF_PX });
    return createImageBitmap(new ImageData(t.data as Uint8ClampedArray<ArrayBuffer>, t.width, t.height));
  }
  return createImageBitmap(f, { imageOrientation: 'from-image' } as ImageBitmapOptions);
}

/** Reads one of your photos (turned upright from its EXIF) into the copies asked for: `big` for the preview, `small`
 *  for the grid. */
async function readPhoto(f: Blob, want: { big: boolean; small: boolean; keep?: boolean }): Promise<{ big: ImageData | null; small: ImageData | null; keep: Blob | null }> {
  const bmp = isRaw(f) ? await rawBitmap(f) : await photoBitmap(f);
  try {
    return {
      big: want.big ? toImageData(bmp, bmp.width, bmp.height) : null,
      small: want.small ? toImageData(bmp, bmp.width, bmp.height, TILE_PX, true) : null,
      keep: want.keep ? await keepCopy(bmp) : null,
    };
  } finally { bmp.close(); }
}

/** A raw file developed as shot, as a bitmap (for the grid, the kept copy and the first look). */
async function rawBitmap(f: Blob & { name?: string }): Promise<ImageBitmap> {
  const buf = await f.arrayBuffer(), name = f.name ?? '', head = rawHead(buf, name);
  if ('why' in head) {
    // a DNG LookLab can't develop (JPEG XL, lossy): its own JPEG preview, when it is big enough to be the photo
    const pv = head.preview;
    if (!pv || Math.max(pv.w, pv.h) < MIN_PREVIEW) throw new RawError(`${name}: ${head.why} Export it as a DNG without JPEG XL (or as a TIFF or JPEG).`);
    const bmp = await createImageBitmap(new Blob([new Uint8Array(buf, pv.offset, pv.length)], { type: 'image/jpeg' }));
    return turned(bmp, head.orientation);
  }
  const raw = rawOpen(buf, name), d = raw.develop(raw.asShot);
  return createImageBitmap(new ImageData(rawToRgba(d.rgb, d.w, d.h), d.w, d.h));
}
/** A bitmap turned upright for an EXIF orientation (3, 6, 8: the ones cameras write). */
async function turned(bmp: ImageBitmap, o: number): Promise<ImageBitmap> {
  if (o !== 3 && o !== 6 && o !== 8) return bmp;
  const side = o !== 3, c = document.createElement('canvas');
  c.width = side ? bmp.height : bmp.width; c.height = side ? bmp.width : bmp.height;
  const ctx = c.getContext('2d')!;
  ctx.translate(c.width / 2, c.height / 2); ctx.rotate(o === 3 ? Math.PI : o === 6 ? Math.PI / 2 : -Math.PI / 2);
  ctx.drawImage(bmp, -bmp.width / 2, -bmp.height / 2); bmp.close();
  return createImageBitmap(c);
}
/** A raw file's white balance notes (an ORF's sit in its first megabytes; a DNG is read whole), or null when it
 *  can only be shown from its preview. */
async function rawNotes(f: Blob, name: string): Promise<RawHead | null> {
  const orf = /\.orf$/i.test(name);
  const h = rawHead(await (orf ? f.slice(0, Math.min(f.size, 4 << 20)) : f).arrayBuffer(), name);
  return 'why' in h ? null : h;
}
/** The gains (red, blue; green 1) for a raw photo's white balance. */
function rawGains(raw: RawHead, wb: RawWb): Gains {
  if (wb.exact) return wb.exact;
  const q = raw.wbForKelvin(wb.kelvin), t = 2 ** (0.008 * wb.tint);
  return [q[0] * t, q[1] * t];
}
/** For a raw photo, a film's WB mode is the white balance the camera would shoot with: the raw developed at that
 *  kelvin, for the After side (made in the background the first time, then kept for that kelvin). */
// the raw photo developed at a film's WB, by photo and Kelvin (a few kept: the film you edit and the one Compare shows)
const rawFilm = new Map<string, ImageData>();
let rawFilmBusy = false;
function rawAfterSrc(l: Look): ImageData | null {
  const p = own.find((x) => x.id === S.image), r = rawOn;
  if (!p?.raw || !r || r.id !== p.id) return null;
  const k = filmWbKelvin(l.film_wb);
  if (!k) return null;
  const key = `${p.id}|${k}`, have = rawFilm.get(key);
  if (have) return have;
  if (!rawFilmBusy) {
    rawFilmBusy = true;
    (async () => {
      const d = r.raw.develop(r.raw.wbForKelvin(k));
      const bmp = await createImageBitmap(new ImageData(rawToRgba(d.rgb, d.w, d.h), d.w, d.h));
      try { if (rawFilm.size >= 3) rawFilm.delete(rawFilm.keys().next().value!); rawFilm.set(key, toImageData(bmp, bmp.width, bmp.height)); } finally { bmp.close(); }
    })().catch(() => { /* keep the plain preview */ }).finally(() => { rawFilmBusy = false; schedulePreview(); });
  }
  return null;
}
/** Develops the raw photo on show with its white balance, at most `max` px on its long side. */
async function rawDevelop(p: OwnPhoto, max: number): Promise<ImageData> {
  const r = rawOn!, d = r.raw.develop(rawGains(r.raw, p.raw!.wb));
  r.lin = d;
  const bmp = await createImageBitmap(new ImageData(rawToRgba(d.rgb, d.w, d.h), d.w, d.h));
  try { return toImageData(bmp, bmp.width, bmp.height, max); } finally { bmp.close(); }
}
let rawBusy = false, rawAgain = false;
/** After a white balance change: develop again (one at a time; the last change wins), the grid picture too. */
async function rawRedo() {
  const p = own.find((x) => x.id === S.image);
  if (!p?.raw || !rawOn || rawOn.id !== p.id) return;
  if (rawBusy) { rawAgain = true; return; }
  rawBusy = true;
  try {
    do {
      rawAgain = false;
      p.big = await rawDevelop(p, previewPx());
      if (S.image === p.id) { srcData = p.big; schedulePreview(); }
    } while (rawAgain);
    const bmp = await createImageBitmap(p.big!);
    p.small = toImageData(bmp, bmp.width, bmp.height, TILE_PX, true); bmp.close();
    drawTile(p);
    if (p.key && shelf) shelf.setWb(p.key, p.raw.wb).catch(() => {});   // remembered for the next visit
  } finally { rawBusy = false; }
}

/** The raw photo's white balance under the preview (only for a raw file added this visit): Temperature in kelvin
 *  (the camera's own white balance for each colour temperature, from the file), Tint, an eyedropper, As shot. */
function renderRawCtl() {
  if (!rawCtl) return;
  const p = own.find((x) => x.id === S.image);
  if (!p?.raw || !rawOn || rawOn.id !== p.id) { rawCtl.hidden = true; rawCtl.replaceChildren(); return; }
  rawCtl.hidden = false;
  const wb = p.raw.wb, as = p.raw.asShot;
  const set = (k: 'kelvin' | 'tint', v: number) => {
    if (k === 'kelvin' && v < 2000) v = as.kelvin;                  // the slider's double-click (0): as shot
    const now = p.raw!.wb;
    p.raw!.wb = { kelvin: k === 'kelvin' ? v : now.kelvin, tint: k === 'tint' ? v : now.tint };
    rawRedo();
  };
  const row = (k: 'kelvin' | 'tint', label: string, cls: string) => {
    const kel = k === 'kelvin';
    const { inp, out } = slider(kel ? 2000 : -100, kel ? 14000 : 100, wb[k], (v) => set(k, v), kel ? (v) => `${v} K` : undefined, `Raw ${label}`);
    if (kel) inp.step = '50';
    inp.classList.add(cls);
    return h('div', { class: 'crow pwb-row' }, h('span', { class: 'cname' }, label), steps(inp), out);
  };
  const hp = helpParts('Raw white balance', [
    'Your raw file (.ORF, or a DNG such as DxO PureRAW\'s) is developed here from the sensor data, so white balance works as in Lightroom or DxO: the colours are made again, not shifted. Temperature uses the camera\'s own white balance for each colour temperature, read from the file (for a DNG, from its colour matrices, so its kelvin can differ a little from the camera\'s); Tint moves between green (−) and magenta (+).',
    'How to use: click the eyedropper, then something in the photo that should be grey or white; or move the sliders. As shot puts back what the camera chose. The Before side shows it. The After side shows the film: with the film\'s WB mode on Auto it keeps this white balance; with a WB mode set (Sunny, Shade, a kelvin…) the raw is developed at that one instead, as the camera would shoot with it, so the two are not added together.',
    'The development follows the camera\'s Natural look (its tone curve, measured from OM-3 JPEGs), so it is close to the camera\'s own JPEG but not exact. The raw file is kept in this browser for your next visit (about 17 MB for an .ORF, 40 to 70 MB for a DNG), with the white balance you set; if the browser has no room for it, the photo is kept as shot.']);
  rawCtl.replaceChildren(
    h('div', { class: 'cam-head' },
      h('span', { class: 'lbl' }, 'Raw white balance', hp.q),
      h('span', { class: 'help' }, `as shot ${as.kelvin} K, ${signed(as.tint)}`),
      h('button', { class: 'link', onclick: () => { p.raw!.wb = { ...as }; renderRawCtl(); rawRedo(); } }, 'As shot')),
    hp.box,
    h('div', { class: 'pwb-pick' },
      h('button', { class: `pwb-drop${rawPicking ? ' on' : ''}`, 'aria-pressed': String(rawPicking), title: 'White balance eyedropper: click a grey or white spot in the photo', onclick: () => setRawPicking(!rawPicking) },
        dropIcon(), rawPicking ? 'Click a grey or white spot… (Esc)' : 'Eyedropper')),
    row('kelvin', 'Temperature', 'pwb-temp'),
    row('tint', 'Tint', 'pwb-tint'));
}
function dropIcon(): SVGSVGElement {
  const s = svgEl('svg', { viewBox: '0 0 24 24', width: 16, height: 16, 'aria-hidden': 'true' });
  s.append(svgEl('path', { d: 'M14.5 4.5l5 5M17 2.5l4.5 4.5-3 3-4.5-4.5zM14 8l-8.5 8.5L4 21l4.5-1.5L17 11', fill: 'none', stroke: 'currentColor', 'stroke-width': 1.7, 'stroke-linejoin': 'round' }));
  return s;
}
function setRawPicking(on: boolean) {
  rawPicking = on;
  document.querySelector('.pv-frame')?.classList.toggle('picking', on);
  renderRawCtl();
}
/** The eyedropper on a raw photo: the clicked spot (a small square of the developed linear colour) made neutral in the
 *  camera's own colour space, then shown as kelvin and tint. */
function pickRawWhite(frame: HTMLElement, e: PointerEvent) {
  const p = own.find((x) => x.id === S.image), r = rawOn;
  if (!p?.raw || !r?.lin) { setRawPicking(false); return; }
  const L = r.lin, rect = frame.getBoundingClientRect(), cr = cropRect(L.w, L.h, S.aspect);
  const cx = cr.x + ((e.clientX - rect.left) / rect.width) * cr.w, cy = cr.y + ((e.clientY - rect.top) / rect.height) * cr.h;
  const rad = Math.max(2, Math.round(L.w / 300));
  let m = [0, 0, 0], n = 0, clip = 0;
  for (let y = Math.max(0, Math.round(cy) - rad); y <= Math.min(L.h - 1, Math.round(cy) + rad); y++) for (let x = Math.max(0, Math.round(cx) - rad); x <= Math.min(L.w - 1, Math.round(cx) + rad); x++) {
    const q = (y * L.w + x) * 3;
    if (L.rgb[q] > 0.98 || L.rgb[q + 1] > 0.98 || L.rgb[q + 2] > 0.98) clip++;
    m[0] += L.rgb[q]; m[1] += L.rgb[q + 1]; m[2] += L.rgb[q + 2]; n++;
  }
  m = m.map((v) => v / Math.max(1, n));
  if (clip > n / 2) { toast('That spot is blown out (pure white): its colour can\'t be told. Pick a light grey or an off-white.', 'err'); return; }
  if (Math.min(...m) < 0.002) { toast('That spot is too dark to tell its colour. Pick a light grey or an off-white.', 'err'); return; }
  // back to the camera's white-balanced space (the colour matrix inverted), then the gains that make it neutral
  const M = r.raw.matrix(rawGains(r.raw, p.raw.wb)), inv = inv3(M), v = [0, 1, 2].map((i) => inv[3 * i] * m[0] + inv[3 * i + 1] * m[1] + inv[3 * i + 2] * m[2]);
  if (Math.min(...v) <= 0) { toast('That spot\'s colour is out of reach. Pick a light grey or an off-white.', 'err'); return; }
  const g = rawGains(r.raw, p.raw.wb), exact: Gains = [g[0] * v[1] / v[0], g[1] * v[1] / v[2]];
  const { kelvin, tint } = r.raw.kelvinForWb(exact);
  p.raw.wb = { kelvin, tint, exact };
  setRawPicking(false);
  rawRedo();
  toast(`Temperature ${kelvin} K, Tint ${signed(tint)}`);
}
function inv3(a: number[]): number[] {
  const [A, B, C, D, E, F, G, H, I] = a, det = A * (E * I - F * H) - B * (D * I - F * G) + C * (D * H - E * G);
  return [(E * I - F * H) / det, (C * H - B * I) / det, (B * F - C * E) / det, (F * G - D * I) / det, (A * I - C * G) / det, (C * D - A * F) / det, (D * H - E * G) / det, (B * G - A * H) / det, (A * E - B * D) / det];
}

/** The copy kept for your next visit: upright, at most KEEP_PX on its long side, as a JPEG. */
async function keepCopy(bmp: ImageBitmap): Promise<Blob | null> {
  const { w, h: hh } = fitSize(bmp.width, bmp.height, KEEP_PX);
  const c = document.createElement('canvas');
  c.width = w; c.height = hh;
  const ctx = c.getContext('2d')!;
  ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(bmp, 0, 0, w, hh);
  return new Promise((ok) => c.toBlob((b) => ok(b), 'image/jpeg', 0.92));
}

/** At start: your photos from your last visit, back in the grid (the big preview stays on the sample). */
async function loadKept() {
  if (!shelf) return;
  let kept;
  try { kept = await shelf.list(); } catch { return; }
  for (const k of kept) {
    if (own.length >= MAX_OWN) break;
    try {
      const { small } = await readPhoto(k.blob, { big: false, small: true });
      const p: OwnPhoto = { id: `own${++ownSeq}`, name: k.name, file: k.blob, small: small!, big: null, tile: h('canvas', { class: 'own-cv' }), key: k.key };
      if (k.raw) {                                     // a raw photo kept whole: still raw, with its white balance
        try {
          const head = await rawNotes(k.raw, k.name);
          if (head) {
            const as = { ...head.kelvinForWb(head.asShot), exact: head.asShot };
            p.raw = { file: k.raw, wb: k.wb ? { ...k.wb } : { ...as }, asShot: as };
          }
        } catch { /* the kept copy still shows it */ }
      }
      drawTile(p); own.push(p);
    } catch { shelf.remove(k.key).catch(() => {}); }   // a copy this browser can no longer read
  }
  if (own.length) renderOwn();
}

/** Adds the photos you picked (up to MAX_OWN in all) to the grid, and shows the first of them large. */
async function onPhoto(e: Event) {
  const inp = e.target as HTMLInputElement;
  const files = Array.from(inp.files ?? []);
  inp.value = '';
  if (!files.length) return;
  const { take, notImages, overMax } = takeFiles(own.length, files);
  let bad = notImages, shown = false, why = '';
  for (const f of take) {
    try {
      const { big, small, keep } = await readPhoto(f, { big: !shown, small: true, keep: !!shelf });   // the others are read large when picked
      const p: OwnPhoto = { id: `own${++ownSeq}`, name: f.name || 'Photo', file: keep ?? f, small: small!, big, tile: h('canvas', { class: 'own-cv' }) };
      const head = isRaw(f) ? await rawNotes(f, f.name) : null;   // null too for a DNG shown from its preview
      if (head) {
        const as = { ...head.kelvinForWb(head.asShot), exact: head.asShot };
        p.raw = { file: f, wb: { ...as }, asShot: as };
        if (!keep) p.file = f;
      }
      drawTile(p);
      own.push(p); renderOwn();
      if (!shown) { shown = true; pickImage(p.id); }
      if (shelf && keep) {
        try {
          if (p.raw) {
            // the original raw file too (about 17 MB), so the photo is still raw next time; a browser with no room for
            // it keeps the photo as shot
            try { p.key = await shelf.add(p.name, keep, { raw: f, wb: p.raw.wb }); }
            catch { p.key = await shelf.add(p.name, keep); rawKeepFailed(); }
          } else p.key = await shelf.add(p.name, keep);
          if (!own.includes(p)) await shelf.remove(p.key);
        } catch { keepFailed(); }
      }
    } catch (err) {
      bad++;
      if (!why && err instanceof TiffError) why = `${f.name}: ${err.message}`;
      else if (!why && err instanceof RawError) why = err.message;
    }
  }
  const msg = [overMax ? `Up to ${MAX_OWN} photos at once: ${overMax} not added.` : '', bad ? `${bad} file${bad > 1 ? 's' : ''} could not be read as a photo.` : '', why].filter(Boolean).join(' ');
  if (msg) toast(msg, 'err');
}

/** The grid of your own photos, each with the film on; click one to see it large. */
function renderOwn() {
  const box = document.getElementById('own');
  if (!box) return;
  box.hidden = !own.length;
  document.getElementById('preview')?.classList.toggle('has-own', own.length > 0);
  if (!own.length) { box.replaceChildren(); schedulePreview(); return; }   // the frame goes back to its full height
  box.replaceChildren(
    h('div', { class: 'own-head' },
      h('b', {}, `Your photos (${own.length} of ${MAX_OWN})`),
      h('span', { class: 'help' }, 'Click one to see it large. Kept in this browser for next time.'),
      own.length < MAX_OWN ? h('button', { class: 'link', onclick: () => $<HTMLInputElement>('#photo').click() }, 'Add…') : null,
      h('button', { class: 'link', onclick: removeAllOwn }, 'Remove all')),
    h('div', { class: 'own-grid' }, ...own.map((p) => h('div', { class: `own-tile${S.image === p.id ? ' on' : ''}`, 'data-id': p.id },
      h('button', { class: 'own-pick', onclick: () => { pickImage(p.id); showBig(); }, title: p.name, 'aria-label': `Show ${p.name} large` }, p.tile),
      h('button', { class: 'own-x', onclick: () => removeOwn(p.id), title: 'Remove this photo', 'aria-label': `Remove ${p.name}` }, '×')))));
}

/** After a click in the grid: scroll the pane back up if most of the big photo is out of view. */
function showBig() {
  const pane = document.getElementById('preview'), frame = canvas?.parentElement;
  if (!pane || !frame) return;
  const f = frame.getBoundingClientRect(), v = pane.getBoundingClientRect();
  if (f.top + f.height / 2 < v.top) pane.scrollTo({ top: 0, behavior: 'smooth' });
}

function removeOwn(id: string) {
  const i = own.findIndex((p) => p.id === id);
  if (i < 0) return;
  const [gone] = own.splice(i, 1);
  if (gone.key) shelf?.remove(gone.key).catch(() => {});
  renderOwn();
  if (S.image === id) pickImage(own[Math.min(i, own.length - 1)]?.id ?? samples()[0].id);
}

function removeAllOwn() {
  const showing = own.some((p) => p.id === S.image);
  own.length = 0; tileJobs.cancel(); renderOwn();
  shelf?.clear().catch(() => {});
  if (showing) pickImage(samples()[0].id);
}

/** One grid picture: the current film on the small copy, at the preview's Image Aspect. */
function drawTile(p: OwnPhoto) {
  const src = exposed(p.small, pvEv), cr = cropRect(src.width, src.height, S.aspect), cv = p.tile;
  if (cv.width !== cr.w || cv.height !== cr.h) { cv.width = cr.w; cv.height = cr.h; }
  const ctx = cv.getContext('2d')!;
  const l = cur();
  if (!l) { ctx.putImageData(src, -cr.x, -cr.y, cr.x, cr.y, cr.w, cr.h); return; }
  const out = ctx.createImageData(src.width, src.height);
  renderLook(src, out, splitPv(l), { advice: true, camera: CAM, crop: cr, quiet: true });
  ctx.putImageData(out, -cr.x, -cr.y, cr.x, cr.y, cr.w, cr.h);
}

/** The photo frame: the photo's shape, as wide as the pane allows but no taller than 70% of the window (60% with
 *  your own photos in the grid). */
function sizeFrame(w: number, h: number) {
  const frame = canvas.parentElement as HTMLElement | null;
  if (!frame) return;
  frameWH = [w, h];
  frame.style.aspectRatio = `${w} / ${h}`;
  const pane = document.getElementById('preview'), wrap = frame.closest<HTMLElement>('.pv-wrap');
  if (pane && wrap && WIDE.matches) {
    // the wide layout: the middle pane never scrolls (owner 2026-12-02), so the photo takes the room the rest leaves
    const cs = getComputedStyle(pane);
    let room = pane.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
    for (const c of pane.children as HTMLCollectionOf<HTMLElement>) {
      if (c === wrap || c === cmpTable || !c.getClientRects().length) continue;   // Compare's settings: below, the pane scrolls to them
      const m = getComputedStyle(c);
      room -= c.offsetHeight + parseFloat(m.marginTop) + parseFloat(m.marginBottom);
    }
    frame.style.width = `min(100%, ${Math.max(120, Math.floor(room - 4) * w / h).toFixed(1)}px)`;
    return;
  }
  frame.style.width = `min(100%, ${(70 * w / h).toFixed(2)}vh)`;
}
/** The wide layout (style.css): three panes one screen high, the side panes scroll, the photo fits the middle. */
const WIDE = window.matchMedia('(min-width: 1181px)');
let frameWH: [number, number] | null = null;
const refit = () => { if (frameWH) sizeFrame(...frameWH); };
WIDE.addEventListener('change', refit);

function schedulePreview() {
  // the grid redraws one picture at a time, shortly after the last change (a slider drag moves the big preview only)
  if (own.length) tileJobs.run(own.map((p) => () => drawTile(p)), 150);
  if (previewQueued) return;
  previewQueued = true;
  requestAnimationFrame(() => {
    previewQueued = false;
    drawCmpTable();
    if (!srcData || !canvas) return;
    const cr = cropRect(srcData.width, srcData.height, S.aspect);   // Image Aspect: the part the camera keeps
    if (canvas.width !== cr.w || canvas.height !== cr.h) { canvas.width = cr.w; canvas.height = cr.h; }
    sizeFrame(cr.w, cr.h);
    // Before: the untouched photo (drawn once per photo and crop), or the film Compare shows
    const src = exposed(srcData, pvEv), cmp = cmpChoice ? cmpLook(cmpChoice) : null;
    const key = `${S.aspect}|${pvEv}|${cmp ? `${cmpChoice}|${JSON.stringify(cmp)}|${rawAfterSrc(splitPv(cmp)) ? 1 : 0}` : ''}`;
    if (beforeOf !== srcData || beforeCv.dataset.aspect !== key) {
      beforeCv.width = cr.w; beforeCv.height = cr.h;
      const bctx = beforeCv.getContext('2d')!;
      if (cmp) drawLookOn(bctx, src, cmp, cr); else bctx.putImageData(src, -cr.x, -cr.y, cr.x, cr.y, cr.w, cr.h);
      beforeOf = srcData; beforeCv.dataset.aspect = key;
    }
    const ctx = canvas.getContext('2d')!;
    const l = libShow?.look ?? cur();
    if (!l) { ctx.putImageData(src, -cr.x, -cr.y, cr.x, cr.y, cr.w, cr.h); return; }
    drawLookOn(ctx, src, l, cr);
    afterPreview?.();
  });
}
/** A look on the photo in a preview canvas, cut for Image Aspect. A raw photo under a film with a WB mode is the raw
 *  developed at the film's WB (as the camera shoots with it), so the film's WB is not added on top of the photo's. */
function drawLookOn(ctx: CanvasRenderingContext2D, src: ImageData, l: Look, cr: ReturnType<typeof cropRect>) {
  const out = ctx.createImageData(src.width, src.height);
  const lk = splitPv(l), raw = rawAfterSrc(lk), alt = raw && exposed(raw, pvEv);
  if (alt && alt.width === src.width && alt.height === src.height) {
    const { film_wb: _fw, ...noWb } = lk;
    renderLook(alt, out, noWb, { advice: true, camera: CAM, crop: cr });
  } else renderLook(src, out, lk, { advice: true, camera: CAM, crop: cr });
  ctx.putImageData(out, -cr.x, -cr.y, cr.x, cr.y, cr.w, cr.h);
}
/** The open editor's notes that depend on the preview (Halation: shown or not on this photo). */
let afterPreview: (() => void) | null = null;

// ---------------------------------------------------------------- import / export / share
// ---------------------------------------------------------------- backup (src/backup.ts)
const countsText = (c: Counts) => `${c.lists} list${c.lists === 1 ? '' : 's'} with ${c.looks} film${c.looks === 1 ? '' : 's'}, ${c.saved} saved film sim${c.saved === 1 ? '' : 's'}, ${c.photos} photo${c.photos === 1 ? '' : 's'}${c.rawPhotos ? ` (${c.rawPhotos} raw)` : ''}`;
/** Save backup: everything LookLab keeps in this browser, as one file. */
async function saveBackup() {
  try {
    flush();
    const b = await collect('LookLab');
    download(`looklab-backup-${b.made.slice(0, 10)}.looklab`, encodeBackup(b), 'application/octet-stream');
    toast(`Backup saved: ${countsText(countBackup(b))}. Import backup… brings it back, here or in another browser.`);
  } catch (e) { toast(`Backup failed: ${(e as Error).message}`, 'err'); }
}
/** Import backup…: a backup file, checked, then confirmed before anything changes; the page reloads with it. */
function importBackup() {
  const inp = h('input', { type: 'file', accept: '.looklab', hidden: true });
  inp.addEventListener('change', async () => {
    const f = inp.files?.[0]; inp.remove();
    if (!f) return;
    try {
      const b = decodeBackup(await f.arrayBuffer());
      if (!confirm(`Replace everything LookLab keeps in this browser with this backup?\n\n${f.name}\nmade ${new Date(b.made).toLocaleString()}\n${countsText(countBackup(b))}\n\nYour current lists, saved film sims and photos here are replaced.`)) return;
      noSave = true;
      await restore(b);
      location.reload();
    } catch (e) { noSave = false; toast(`Backup not imported: ${(e as Error).message}`, 'err'); }
  });
  document.body.append(inp);
  inp.click();
}

function openFile() { $<HTMLInputElement>('#file').click(); }
/** One Open… for everything that brings a look in (owner 2026-12-02: "combine open, from lut/preset/paste link into one
 *  box"): choose or drop a file (the card's files, looks files, one look, a camera JPEG, LUTs and presets), or paste a
 *  link or code. */
function openBox() {
  const pick = h('button', { type: 'button', class: 'primary', onclick: () => { dlg.close(); openFile(); } }, 'Choose a file…');
  const zone = h('div', { class: 'open-zone',
    ondragover: (e: DragEvent) => { if (e.dataTransfer?.types.includes('Files')) { e.preventDefault(); e.stopPropagation(); zone.classList.add('over'); } },
    ondragleave: () => zone.classList.remove('over'),
    ondrop: (e: DragEvent) => { e.preventDefault(); e.stopPropagation(); zone.classList.remove('over'); const f = [...(e.dataTransfer?.files ?? [])]; dlg.close(); if (f.length) void om3OpenFiles(f); },
  }, h('div', {}, h('b', {}, 'Drop a file here'), h('span', {}, 'or')), pick);
  const kinds = h('ul', { class: 'open-kinds' }, ...([
    ['Your card\'s films', 'OM3MOD/FILMS.BIN, or LOOKS.BIN (pick its CURVES.BIN with it to keep each film\'s curves and colour mix)'],
    ['A looks file or one look', '.json, from LookLab or from someone else'],
    ['A photo from the camera', 'a JPEG taken with a Caduceus film: its film comes back'],
    ['A film from a LUT or preset', '.cube LUT, Lightroom preset (.xmp, .lrtemplate), Capture One style (.costyle)'],
  ] as const).map(([b, t]) => h('li', {}, h('b', {}, b), ` · ${t}`)));
  const ta = h('textarea', { rows: 2, spellcheck: 'false', placeholder: 'A shared look or looks link (…#op1_… or …#ob1_…), or a photo\'s om3 code' });
  const msg = h('p', { class: 'help' });
  const go = h('button', { type: 'button', disabled: true }, 'Open link');
  ta.addEventListener('input', () => { go.disabled = !ta.value.trim(); msg.textContent = ''; msg.className = 'help'; });
  go.addEventListener('click', async () => { if (await om3ImportCode(ta.value, false)) dlg.close(); else msg.className = 'help err'; });
  importCodeMsg = (m) => (msg.textContent = m);
  const dlg = modal('Open a look', h('div', { class: 'open-box' }, zone, kinds, h('div', { class: 'open-or' }, 'or paste a link or code'), h('div', { class: 'open-paste' }, ta, go), msg));
  pick.focus();
}
function pasteDialog() {
  const ta = h('textarea', { rows: 3, placeholder: 'Paste a shared look or looks link (…#op1_… or …#ob1_…), or a photo\'s om3 code', spellcheck: 'false' });
  const msg = h('p', { class: 'help' });
  const go = h('button', { class: 'primary' }, 'Open');
  const dlg = modal('Paste a link', h('div', {}, ta, msg), [go]);
  go.addEventListener('click', async () => {
    const r = await om3ImportCode(ta.value, false);
    if (r) dlg.close(); else msg.className = 'help err';
  });
  ta.addEventListener('input', () => { msg.textContent = ''; });
  importCodeMsg = (m) => (msg.textContent = m);
  ta.focus();
}
let importCodeMsg: (m: string) => void = (m) => toast(m, 'err');

const rrName = (n: string) => n.replace(/[^\w.-]+/g, '-').replace(/^-+|-+$/g, '') || 'look';
// ---------------------------------------------------------------- OM-3 (Caduceus for OM-3)
// The OM-3 has no look list: each of COLOR 1-4 holds five numbered looks (the camera's Film page, dial 1-5).
const OB_PREFIX = 'ob1_', OP_PREFIX = 'op1_';
const OM3_GH = 'https://github.com/androidfanman/caduceus-om3';
const at = (k: number, v: number) => (k < 0 ? `film ${CAM_N + v + 1} (not on the camera)` : `FILM ${k * PER + v + 1}`);   // owner 2026-11-08: one list, FILM 1-20 (COLOR k = (n - 1) / 5 on the card)

function newBank(kind: 'library' | 'empty') {
  if (!confirm(kind === 'library' ? 'Reset to the 20 films in the standard FILM 1–20 order? Your current films are replaced (Undo brings them back).'
    : 'Empty all 20 looks? Your current looks are removed (Undo brings them back).')) return;
  O.bank = kind === 'library' ? defaultBank(LIBRARY, fromLibrary) : emptyBank();
  O.k = 0; O.v = 0;
  save(); renderAll();
  toast(kind === 'library' ? 'Reset to the 20 films (FILM 1–20)' : 'All films emptied');
}

let bankDrag: [number, number] | null = null;
function swapSlots(a: [number, number], b: [number, number]) {
  if (a[0] === b[0] && a[1] === b[1]) return;
  const t = slotGet(a[0], a[1]);
  slotSet(a[0], a[1], slotGet(b[0], b[1]));
  slotSet(b[0], b[1], t);
  [O.k, O.v] = b;
  fixSel();
  save(); renderAll(); focusSel();
}
function clearSlot(k: number, v: number) {
  const l = slotGet(k, v);
  if (!l) return;
  slotSet(k, v, null);
  O.k = k; O.v = v; fixSel();
  save(); renderAll();
  toast(`Removed "${l.name}" from ${at(k, v)} (Undo brings it back)`);
}
/** The saved-lists bar above the looks: pick a list to load it, save the current looks as a new list, rename or
 *  delete. */
function listsBar(): HTMLElement {
  const names = listNames();
  const sel = h('select', { 'aria-label': 'Saved list', onchange: (e: Event) => switchList((e.target as HTMLSelectElement).value) },
    ...names.map((n) => h('option', { value: n, selected: n === LISTS.current }, n)));
  return h('div', { class: 'lists-bar' },
    h('label', { class: 'field' }, h('span', { class: 'lbl' }, 'List'), sel),
    h('div', { class: 'lists-btns' },
      h('button', { onclick: () => nameDialog('New empty list', '', 'Create', (n) => {
        flush(); LISTS.lists[n] = emptyBank(); delete LISTS.more[n]; switchList(n, `New empty list "${n}". Add films from Film sims, or paste them.`);
      }), title: 'Start a new, empty list of films' }, 'New list…'),
      h('button', { onclick: () => nameDialog('Save as a new list', '', 'Save', (n) => {
        flush(); LISTS.lists[n] = JSON.parse(JSON.stringify(O.bank)) as Bank; if (O.more.length) LISTS.more[n] = JSON.parse(JSON.stringify(O.more)) as Look[]; switchList(n, `Saved as "${n}". You're now on "${n}"; changes save into it.`);
      }), title: 'Save all 20 films under a new name' }, 'Save as…'),
      h('button', { onclick: () => nameDialog(`Rename "${LISTS.current}"`, LISTS.current, 'Rename', (n) => {
        const b = LISTS.lists[LISTS.current]; delete LISTS.lists[LISTS.current]; delete LISTS.more[LISTS.current];
        LISTS.lists[n] = b; LISTS.current = n; O.name = n; flush(); renderList(); toast(`Renamed to "${n}"`);
      }) }, 'Rename'),
      h('button', { class: 'danger', disabled: names.length < 2, title: names.length < 2 ? 'The only list can\'t be deleted' : undefined, onclick: () => {
        if (!confirm(`Delete the list "${LISTS.current}"? Its looks are removed from this browser (this can't be undone).`)) return;
        const gone = LISTS.current; delete LISTS.lists[gone]; delete LISTS.more[gone];
        LISTS.current = listNames()[0]; O.bank = LISTS.lists[LISTS.current]; O.more = LISTS.more[LISTS.current] ?? []; O.name = LISTS.current; O.k = 0; O.v = 0;
        hist = new History(snapshot(), 200); undoUi(); flush(); renderAll(); toast(`Deleted "${gone}"; now on "${LISTS.current}"`);
      } }, 'Delete')));
}
function switchList(n: string, msg?: string) {
  if (!LISTS.lists[n]) return;
  flush();
  LISTS.current = n; O.bank = LISTS.lists[n]; O.more = LISTS.more[n] ?? []; O.name = n; O.k = 0; O.v = 0;
  hist = new History(snapshot(), 200); undoUi();
  flush(); renderAll(); toast(msg ?? `Loaded "${n}"`);
}
function nameDialog(title: string, value: string, ok: string, done: (name: string) => void) {
  const help = h('p', { class: 'help' }, `Up to ${LIST_NAME_MAX} characters.`);
  const input = h('input', { type: 'text', value, maxlength: LIST_NAME_MAX, 'aria-label': 'List name', autocomplete: 'off' });
  const problem = (n: string) => (!n ? 'Type a name.' : n !== value && LISTS.lists[n] ? `There's already a list called "${n}".` : null);
  const submit = () => {
    const n = input.value.trim(), p = problem(n);
    if (p) { help.textContent = p; help.className = 'help err'; input.focus(); return; }
    dlg.close(); if (n !== value || !value) done(n);
  };
  input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); submit(); } });
  const dlg = modal(title, h('div', { class: 'name-dlg' }, input, help),
    [h('button', { onclick: () => dlg.close() }, 'Cancel'), h('button', { class: 'primary', onclick: submit }, ok)]);
  input.focus(); input.select();
}

function renderBank() {
  const el = $('#list');
  el.classList.toggle('lib-on', sideTab === 'lib');
  if (sideTab === 'lib') { el.replaceChildren(sideTabs(), libEl); libDraw(); return; }
  const bad = new Set(validateBank(O.bank).map((p) => p.look));
  const used = O.bank.flat().filter(Boolean).length;
  // owner 2026-11-08: one list FILM 1-20, as on the camera (FILM n = COLOR (n - 1) / 5 + 1, look (n - 1) % 5 + 1 in LOOKS.BIN);
  // owner 2026-12-12: then as many more as you like (21, 22, ...), not on the camera
  const last = CAM_N + O.more.length - 1;
  const row = (k: number, v: number, l: Look | null) => {
    const n = posOf(k, v), off = k < 0;
    const sel = k === O.k && v === O.v;
    const li = h('li', {
      class: `look${off ? ' spare' : ''}${sel ? ' sel' : ''}${l ? '' : ' empty-slot'}${bad.has(n) ? ' bad' : ''}`, 'data-at': n,
      draggable: l ? 'true' : 'false', tabindex: 0,
      onclick: () => { O.k = k; O.v = v; endLibPreview(); renderAll(); },
      onkeydown: (e: KeyboardEvent) => {
        const go = (m: number) => { if (m >= 0 && m <= Math.max(last, CAM_N - 1)) { [O.k, O.v] = slotAt(m); renderAll(); focusSel(); } };
        if (e.key === 'ArrowUp' && e.altKey && n > 0 && l) { swapSlots([k, v], slotAt(n - 1)); e.preventDefault(); }
        else if (e.key === 'ArrowDown' && e.altKey && n < last && l) { swapSlots([k, v], slotAt(n + 1)); e.preventDefault(); }
        else if (e.key === 'ArrowUp') { go(n - 1); e.preventDefault(); }
        else if (e.key === 'ArrowDown') { go(n + 1); e.preventDefault(); }
        else if ((e.key === 'Delete' || e.key === 'Backspace') && l) { clearSlot(k, v); e.preventDefault(); }
        else if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === 'c') { copyFilm(k, v); e.preventDefault(); }
        else if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === 'v') { pasteFilm(k, v); e.preventDefault(); }
      },
      oncontextmenu: (e: MouseEvent) => filmMenu(e, k, v),
      ondragstart: (e: DragEvent) => { bankDrag = [k, v]; e.dataTransfer?.setData('text/plain', `${k},${v}`); li.classList.add('dragging'); },
      ondragend: () => li.classList.remove('dragging'),
      ondragover: (e: DragEvent) => { e.preventDefault(); li.classList.add('over'); },
      ondragleave: () => li.classList.remove('over'),
      ondrop: (e: DragEvent) => {
        e.preventDefault(); li.classList.remove('over');
        const lib = e.dataTransfer?.getData(LIB_DRAG);
        if (lib) libDrop(JSON.parse(lib) as LibPick, k, v); else if (bankDrag) swapSlots(bankDrag, [k, v]);
        bankDrag = null;
      },
    },
    h('span', { class: 'grip', 'aria-hidden': 'true' }, l ? '⋮⋮' : ''),
    h('span', { class: 'idx' }, String(n + 1)),
    h('span', { class: 'nm' }, l ? l.name || '(no name)' : 'Empty'),
    h('span'),
    h('span', { class: 'row-btns' },
      h('button', { class: 'icon', title: 'Move up (Alt+↑)', 'aria-label': 'Move up', disabled: n === 0 || !l, onclick: (e: Event) => { e.stopPropagation(); swapSlots([k, v], slotAt(n - 1)); } }, '↑'),
      h('button', { class: 'icon', title: 'Move down (Alt+↓)', 'aria-label': 'Move down', disabled: n >= last || !l, onclick: (e: Event) => { e.stopPropagation(); swapSlots([k, v], slotAt(n + 1)); } }, '↓'),
      h('button', { class: 'icon danger', title: off ? 'Remove from the list' : 'Remove (leaves the number empty)', 'aria-label': 'Remove', disabled: !l, onclick: (e: Event) => { e.stopPropagation(); clearSlot(k, v); } }, '×')));
    return li;
  };
  const films = h('ol', { class: 'looks bank' }, ...O.bank.flatMap((r, k) => r.map((l, v) => row(k, v, l))));
  // a film dropped here goes last, after FILM 20 (its place in FILM 1-20 is left empty)
  const drop = h('li', { class: 'look spare-drop', 'aria-hidden': 'true',
    oncontextmenu: (e: MouseEvent) => filmMenu(e, MORE, O.more.length),
    ondragover: (e: DragEvent) => { e.preventDefault(); drop.classList.add('over'); },
    ondragleave: () => drop.classList.remove('over'),
    ondrop: (e: DragEvent) => {
      e.preventDefault(); drop.classList.remove('over');
      const lib = e.dataTransfer?.getData(LIB_DRAG);
      if (lib) libDrop(JSON.parse(lib) as LibPick, MORE, O.more.length); else if (bankDrag && bankDrag[0] >= 0) swapSlots(bankDrag, [MORE, O.more.length]);
      bankDrag = null;
    },
  }, h('span', { class: 'nm' }, O.more.length ? 'Drop a film here to put it last' : 'Drop a film here to keep it off the camera'));
  el.replaceChildren(
    sideTabs(),
    listsBar(),
    h('div', { class: 'list-head' }, h('span', {}, 'Films on the camera'), h('span', { class: 'count' }, `${used} / ${CAM_N}`)),
    films,
    h('p', { class: 'help' }, 'The camera lists these as FILM 1–20 in Picture Mode, after COLOR 1–4, in this order. Drag a film to another place, or use ↑ ↓. Empty places are left out of the camera\'s list (the films after them move up a number).'),
    h('div', { class: 'list-head spare-head' }, h('span', {}, 'More films (not on the camera)'), h('span', { class: 'count' }, String(O.more.length))),
    h('ol', { class: 'looks bank spare' }, ...O.more.map((l, v) => row(MORE, v, l)), drop),
    h('p', { class: 'help' }, 'Keep as many films here as you like: try them on your photos, change and share them. Only FILM 1–20 go to the camera: drag a film up into FILM 1–20 (the film there moves down here), or use Put on camera….'));
}

// Copy / Paste a film (owner 2026-12-02): right-click a film or a number, or Ctrl / ⌘ C and V on a picked film. The copy
// is the whole look, so it can be pasted into another list too; one Undo each.
let copied: Look | null = null;
function copyFilm(k: number, v: number) {
  const l = slotGet(k, v);
  if (!l) { toast('That number is empty: nothing to copy.'); return; }
  copied = JSON.parse(JSON.stringify(l)) as Look;
  toast(`Copied "${l.name}". Right-click a number and Paste (or Ctrl / ⌘ V).`);
}
function pasteFilm(k: number, v: number) {
  if (!copied) { toast('Copy a film first (right-click it, Copy).'); return; }
  const have = slotGet(k, v);
  if (have && !confirm(`Replace ${at(k, v)} ("${have.name}") with the copied "${copied.name}"?`)) return;
  const l = parseLook(JSON.parse(JSON.stringify(copied)), copied.name);
  if (copied.origin !== undefined) l.origin = copied.origin;
  if (copied.lib !== undefined) l.lib = copied.lib;
  slotSet(k, v, l); O.k = k; O.v = Math.min(v, k < 0 ? O.more.length - 1 : v);
  save(); renderAll(); focusSel();
  toast(`Pasted "${l.name}" as ${at(O.k, O.v)} (Undo takes it out)`);
}
function filmMenu(e: MouseEvent, k: number, v: number) {
  e.preventDefault();
  document.querySelector('.ctx-menu')?.remove();
  const have = slotGet(k, v);
  const close = () => { m.remove(); document.removeEventListener('mousedown', out, true); document.removeEventListener('keydown', esc, true); window.removeEventListener('blur', close); };
  const out = (ev: Event) => { if (!m.contains(ev.target as Node)) close(); };
  const esc = (ev: KeyboardEvent) => { if (ev.key === 'Escape') close(); };
  const item = (text: string, on: () => void, off: boolean) => h('button', { type: 'button', role: 'menuitem', disabled: off, onclick: () => { close(); on(); } }, text);
  const m = h('div', { class: 'ctx-menu', role: 'menu' },
    item(have ? `Copy "${have.name}"` : 'Copy', () => copyFilm(k, v), !have),
    item(copied ? `Paste "${copied.name}"${have ? ' (replaces)' : ''}` : 'Paste', () => pasteFilm(k, v), !copied));
  document.body.append(m);
  const r = m.getBoundingClientRect();
  m.style.left = `${Math.min(e.clientX, innerWidth - r.width - 8)}px`;
  m.style.top = `${Math.min(e.clientY, innerHeight - r.height - 8)}px`;
  document.addEventListener('mousedown', out, true); document.addEventListener('keydown', esc, true); window.addEventListener('blur', close);
}

/** Put on camera…: pick which of FILM 1-20 the selected film after FILM 20 goes to; the film there (if any) takes its place. */
function putOnCamera() {
  const from = O.v, l = O.k < 0 ? O.more[from] : undefined;
  if (!l) return;
  const dlg = modal(`Put "${l.name}" on the camera`, h('div', { class: 'replace-box' },
    h('p', { class: 'help' }, `Pick the place for "${l.name}". The film there moves down to film ${CAM_N + from + 1}, so nothing is lost (Undo also brings it back).`),
    h('div', { class: 'replace-grid' }, ...O.bank.map((row, k) => h('div', { class: 'replace-col' },
      ...row.map((x, v) => h('button', { class: 'replace-slot', title: `${at(k, v)}: ${x?.name ?? 'Empty'}`, onclick: () => {
        dlg.close(); swapSlots([MORE, from], [k, v]);
        toast(`"${l.name}" is now ${at(k, v)}${x ? `; "${x.name}" moved to film ${CAM_N + from + 1} (not on the camera)` : ''}`);
      } }, h('span', { class: 'num' }, String(k * PER + v + 1)), h('span', { class: 'nm' }, x?.name ?? 'Empty')))))),
    h('div', { class: 'modal-actions' }, h('button', { onclick: () => dlg.close() }, 'Cancel'))));
}

// ---- Film Rolls (test firmware): the film's roll, its canister on the camera's film selection row and the ISO a roll
// of it is shot at (owner, 2026-11-25: a custom film sim with its own ISO, loaded as a film roll). Off unless switched
// on in Export (owner: "Not everyone is going to add this to their SD card"); then a folded section at the bottom of
// each film. The length is picked on the camera, so the canister here has none. Saving it to the card comes next.
const ROLLS_KEY = 'caduceus.om3.rolls', ROLLS_OPEN_KEY = 'caduceus.om3.rolls.open';
const readFlag = (k: string) => { try { return localStorage.getItem(k) === '1'; } catch { return false; } };
const writeFlag = (k: string, on: boolean) => { try { if (on) localStorage.setItem(k, '1'); else localStorage.removeItem(k); } catch { /* storage blocked */ } };
const rollsOn = () => readFlag(ROLLS_KEY);
function setRollsOn(on: boolean) { writeFlag(ROLLS_KEY, on); if (on) writeFlag(ROLLS_OPEN_KEY, true); renderEditor(); }
const GREY: [number, number, number] = [0x8a, 0x8a, 0x8a];
/** A canister (no length, no label: as on the camera before a roll is loaded) as a canvas `w` CSS px wide. */
function rollCanvas(groups: ReturnType<typeof rollFilm>, w: number): HTMLCanvasElement {
  const X = 66, W = 124, H = 218, DY = 18;   // the canister: surface x 66..190, from just above its top cap
  const dpr = Math.max(1, Math.min(3, window.devicePixelRatio || 1)), z = (w / W) * dpr;
  const c = h('canvas', { class: 'roll-can', width: Math.round(W * z), height: Math.round(H * z), style: `width:${w}px;height:${Math.round((H * w) / W)}px` });
  const ctx = c.getContext('2d');
  if (ctx) { ctx.translate(-X * z, -DY * z); drawGroups(ctx, [...rollBase(), ...groups], z, 0); }
  return c;
}
const rollGroups = (r: Roll) => rollFilm(r.name, r.iso, null, hexRgb(r.color));

function rollPanel(l: Look, changed: () => void): HTMLElement {
  const def = defaultRoll(l);
  const set = <K extends keyof Roll>(k: K, v: Roll[K]) => {
    const r = { ...(l.roll ?? {}) } as Partial<Roll>;
    if (v === def[k]) delete r[k]; else r[k] = v;
    if (Object.keys(r).length) l.roll = r; else delete l.roll;
    draw(); changed();
  };
  const can = h('div', { class: 'roll-can-wrap' });
  const sumDot = h('span', { class: 'roll-dot' }), sumText = h('span', {});
  const nameCount = h('span', { class: 'roll-count' });
  const tooBig = h('p', { class: 'warn', hidden: true }, h('b', {}, 'Too detailed for the camera: '), 'letters like @ & % 8 take a lot of drawing; the camera would show no canister for this film. Use fewer of them or a shorter name.');
  const draw = () => {
    const r = rollOf(l);
    can.replaceChildren(rollCanvas(rollGroups(r), 92));
    sumDot.style.background = r.color; sumText.textContent = `${r.name} · ISO ${r.iso}`;
    nameCount.textContent = `${r.name.length} / ${ROLL_NAME_MAX}`;
    tooBig.hidden = !rollTooBig(r);
    colorInp.value = r.color;
    swatches.querySelectorAll('button').forEach((b) => b.classList.toggle('on', (b as HTMLElement).dataset.c === r.color));
  };
  const nameInp = h('input', {
    type: 'text', value: rollOf(l).name, maxlength: ROLL_NAME_MAX, spellcheck: 'false', autocomplete: 'off', 'aria-label': 'Name on the canister',
    onchange: checkpoint, onkeydown: enterCommits,
    oninput: (e: Event) => draft(() => {
      const t = e.target as HTMLInputElement, v = cleanRollName(t.value);
      if (v !== t.value) t.value = v;
      set('name', v || def.name);
    }),
  });
  const isoSel = h('select', { 'aria-label': 'Roll ISO', onchange: (e: Event) => { set('iso', Number((e.target as HTMLSelectElement).value)); checkpoint(); } },
    ...ROLL_ISOS.map((v) => h('option', { value: String(v), selected: v === rollOf(l).iso }, `ISO ${v}`)));
  const colorInp = h('input', { type: 'color', value: rollOf(l).color, 'aria-label': 'Canister colour', oninput: (e: Event) => draft(() => set('color', (e.target as HTMLInputElement).value.toLowerCase())), onchange: checkpoint });
  const swatches = h('div', { class: 'roll-swatches', role: 'group', 'aria-label': 'Colours of the default films' },
    ...ROLL_SWATCHES.map((c) => h('button', { type: 'button', class: 'roll-sw', 'data-c': c, style: `background:${c}`, title: c, 'aria-label': `Colour ${c}`, onclick: () => { set('color', c); checkpoint(); } })));
  const hp = helpParts('Film Roll', [
    'Film Rolls (test firmware, from the card files in OM3MOD/FILMROLL/): load a roll of this film on the camera and the whole roll is shot at this ISO, with this canister on Picture Mode\'s film selection row. The number of exposures is picked on the camera (rear dial).',
    'Name: the short name on the canister, up to 12 letters (past 7 they get smaller). ISO: 200 to 6400, printed on the canister. Colour: the canister\'s body; the letters turn dark on light colours and light on dark ones. COLOR 1–4 keep a grey canister and ISO 400.',
    'Not using Film Rolls? Turn it off: the section goes away (Export › Film Rolls turns it back on).',
    h('p', {}, h('b', {}, 'Test page: '), 'saving the canisters and ISOs to the card comes next.')]);
  const open = readFlag(ROLLS_OPEN_KEY);
  const head = h('button', { type: 'button', class: 'roll-head', 'aria-expanded': String(open), onclick: () => { writeFlag(ROLLS_OPEN_KEY, !open); renderEditor(); } },
    h('span', { class: 'roll-sum' }, sumDot, sumText), h('span', { class: 'roll-chev', 'aria-hidden': 'true' }, open ? '▾' : '▸'));
  const body = !open ? null : h('div', { class: 'roll-body' },
    can,
    h('div', { class: 'roll-fields' },
      h('label', { class: 'roll-row' }, h('span', { class: 'roll-lbl' }, 'Name'), h('span', { class: 'roll-name' }, nameInp, nameCount)),
      h('label', { class: 'roll-row' }, h('span', { class: 'roll-lbl' }, 'ISO'), isoSel),
      h('div', { class: 'roll-row' }, h('span', { class: 'roll-lbl' }, 'Colour'), h('div', { class: 'roll-color' }, colorInp, swatches)),
      tooBig,
      h('div', { class: 'roll-links' },
        h('button', { class: 'link', onclick: rollShelf, title: 'Every film\'s canister, in the camera\'s order' }, 'See the shelf'),
        l.roll ? h('button', { class: 'link', onclick: () => { delete l.roll; renderEditor(); changed(); checkpoint(); } }, 'Reset') : null,
        h('button', { class: 'link roll-off', onclick: () => { setRollsOn(false); toast('Film Rolls turned off: Export › Film Rolls turns it back on'); } }, 'Turn off Film Rolls'))));
  draw();
  return h('div', { class: `group cam roll-panel${open ? ' open' : ''}` },
    h('div', { class: 'cam-head' }, h('span', { class: 'lbl' }, 'Film Roll ', h('span', { class: 'tag-test' }, 'test'), hp.q), head),
    hp.box, body);
}

/** Every film's canister as the camera's shelf: FILM 1–20 (the numbers the camera gives them: empty places are left
 *  out), then COLOR 1–4. Click one to open it. */
function rollShelf() {
  const tiles: HTMLElement[] = [];
  let n = 0;
  O.bank.forEach((row, k) => row.forEach((l, v) => {
    if (!l) return;
    n += 1;
    const r = rollOf(l), sel = k === O.k && v === O.v;
    tiles.push(h('button', { type: 'button', class: `roll-tile${sel ? ' sel' : ''}${l.roll ? ' own' : ''}`, title: `${l.name}: ISO ${r.iso}`, onclick: () => { O.k = k; O.v = v; dlg.close(); renderAll(); } },
      rollCanvas(rollGroups(r), 80), h('span', { class: 'roll-tile-n' }, `FILM ${n}`), h('span', { class: 'roll-tile-l' }, `${l.name} · ISO ${r.iso}`)));
  }));
  for (let c = 1; c <= 4; c++) tiles.push(h('div', { class: 'roll-tile' }, rollCanvas(rollFilm('COLOR', c, null, GREY), 80), h('span', { class: 'roll-tile-n' }, `COLOR ${c}`), h('span', { class: 'roll-tile-l' }, 'ISO 400')));
  const dlg = modal('Film Rolls shelf', h('div', {},
    h('p', { class: 'help' }, 'Each film\'s canister as the camera draws it, in the camera\'s order. Films you changed have a dot. Click one to open it.'),
    h('div', { class: 'roll-shelf' }, ...tiles)));
}

/** The editor for a number with no look: make one. */
function emptySlotPanel(): HTMLElement {
  const k = O.k, v = O.v;
  const put = (l: Look, msg: string) => { slotSet(k, v, l); save(); renderAll(); toast(msg); };
  return h('div', { class: 'empty-slot-panel' },
    h('h3', {}, `${at(k, v)}: Empty`),
    h('p', { class: 'help' }, 'On the camera this number shows "Empty" and loads neutral settings. Give it a look:'),
    h('div', { class: 'pick-row' },
      h('button', { class: 'primary', onclick: () => put(blankProfile(`Look ${v + 1}`), `New blank look in ${at(k, v)}`) }, 'Blank look'),
      h('button', { onclick: () => { setSideTab('lib'); libInto = { k, v }; } }, 'From the film sims…'),
      h('button', { onclick: om3LibraryPicker }, 'From the built-in library…'),
      h('button', { onclick: pasteDialog }, 'Paste a link…')),
    h('p', { class: 'help' }, 'Library looks are the starter looks of Caduceus for the E-P7 by cakelesscoder, converted for the OM-3: Hue, Light and WB shifts are limited to ±5, a halation glow becomes a plain glow (the OM-3 glow has no colour), and Blur is left out. NR, Glow / Clarity and Art Effects carry over (firmware v0.20).'));
}

function om3Changes(c: { changed: string[]; dropped: string[] }): string {
  const parts = [];
  if (c.changed.length) parts.push(`limited to the OM-3 range: ${c.changed.join(', ')}`);
  if (c.dropped.length) parts.push(`left out: ${c.dropped.join(', ')}`);
  return parts.length ? ` (${parts.join('; ')})` : '';
}

function om3LibraryPicker() {
  const k = O.k, v = O.v;
  const inBank = new Set(O.bank.flat().filter(Boolean).map((l) => l!.name.toLowerCase()));
  const list = h('div', { class: 'pick-list' }, ...LIBRARY.looks.filter((l) => l.kind === 'colour').map((l) => h('button', {
    class: 'pick', onclick: () => {
      const c = toOm3(fromLibrary(l));
      if (!c.look) return;
      slotSet(k, v, c.look); save(); renderAll(); dlg.close();
      toast(`"${c.look.name}" is now ${at(k, v)}${om3Changes(c)}`);
    },
  }, h('b', {}, l.name), inBank.has(l.name.toLowerCase()) ? h('span', { class: 'tag' }, 'in looks') : null, h('small', {}, l.notes))));
  const dlg = modal(`Library look for ${at(k, v)}`, list);
}

// ---------------------------------------------------------------- your own film sims ("User created", owner 2026-11-23)
let SAVED: Look[] = (() => { try { return readSaved(localStorage.getItem(STORE_SAVED)); } catch { return []; } })();
function storeSaved() {
  try { localStorage.setItem(STORE_SAVED, writeSaved(SAVED)); } catch { toast('Could not save: this browser blocks storage for this page', 'err'); }
}
/** "Save film sim": a copy of the look goes into Film sims › User created (same name: asks to replace it). */
function saveFilm(l: Look) {
  const name = l.name.trim();
  if (!name) { toast('Give the look a name first', 'err'); return; }
  if (savedIndex(SAVED, name) >= 0 && !confirm(`"${name}" is already in your saved films (Library › Saved). Replace it with this version?`)) return;
  const r = putSaved(SAVED, l);
  SAVED = r.looks; storeSaved();
  toast(`${r.replaced ? 'Updated' : 'Saved'} "${name}" in your saved films (Library › Saved)`);
}

type Src = { name: string; make: () => Look };
/** Puts a film in the list: into `into` when it is empty, else into the picked FILM when empty, else the first empty
 *  FILM. With all 20 in use it asks: after FILM 20 (not on the camera), or in place of one of FILM 1–20. */
function addToList(f: Src, into?: { k: number; v: number }) {
  const place = (t: { k: number; v: number }) => {
    const old = slotGet(t.k, t.v);
    slotSet(t.k, t.v, f.make()); O.k = t.k; O.v = t.v;
    save(); renderAll();
    if (t.k < 0) document.querySelector(`#list li.look[data-at="${posOf(t.k, t.v)}"]`)?.scrollIntoView({ block: 'nearest' });
    toast(old ? `${f.name} replaced "${old.name}" in ${at(t.k, t.v)}` : `${f.name} added as ${at(t.k, t.v)}`);
  };
  const t = into && into.k >= 0 && !O.bank[into.k][into.v] ? into : freeFilm();
  if (t) { place(t); return; }
  const box = h('div', { class: 'replace-box' });
  const dlg = modal(`Add ${f.name}`, box);
  const choose = () => {
    box.replaceChildren(
      h('p', { class: 'help' }, `Pick the look ${f.name} replaces. The look you pick is overwritten (Undo brings it back).`),
      h('div', { class: 'replace-grid' }, ...O.bank.map((row, k) => h('div', { class: 'replace-col' },
        ...row.map((l, v) => h('button', { class: 'replace-slot', title: `Replace ${at(k, v)}: ${l?.name ?? 'Empty'}`, onclick: () => { dlg.close(); place({ k, v }); } },
          h('span', { class: 'num' }, String(k * PER + v + 1)), h('span', { class: 'nm' }, l?.name ?? 'Empty')))))),
      h('div', { class: 'modal-actions' }, h('button', { onclick: () => dlg.close() }, 'Cancel')));
  };
  box.replaceChildren(
    h('p', {}, `All 20 films (FILM 1–20) are in use. Add ${f.name} after them as film ${CAM_N + O.more.length + 1} (not on the camera), or replace one of FILM 1–20?`),
    h('div', { class: 'modal-actions' },
      h('button', { onclick: () => dlg.close() }, 'Cancel'),
      h('button', { onclick: choose }, 'Replace a film…'),
      h('button', { class: 'primary', onclick: () => { dlg.close(); place({ k: MORE, v: O.more.length }); } }, `Add as film ${CAM_N + O.more.length + 1}`)));
}

// ---- the film sims Library in the sidebar (owner 2026-12-02: a Library tab beside the list, in place of the Film sims
// window). Click a film: it shows on the big photo at once. + (or a double-click, or dragging it onto a number) puts it
// in your list. Sections and makers fold, remembered; the Library is A to Z except The 20 (FILM 1–20 order).
type LibPick = { kind: 'film' | 'saved'; name: string };
const SIDE_KEY = 'caduceus.om3.sidetab', FOLD_KEY = 'caduceus.om3.libfold', LIB_DRAG = 'application/x-looklab-film';
let sideTab: 'mine' | 'lib' = (() => { try { return localStorage.getItem(SIDE_KEY) === 'lib' ? 'lib' : 'mine'; } catch { return 'mine'; } })();
let libInto: { k: number; v: number } | undefined;   // "From the film sims…" on an empty number: the film goes there
let libShow: (LibPick & { look: Look }) | null = null;   // the Library's film on the big photo
const libLook = (p: LibPick): Look | null => {
  if (p.kind === 'saved') { const i = savedIndex(SAVED, p.name); return i < 0 ? null : fromSaved(SAVED[i]); }
  const f = filmByName(p.name);
  return f ? filmLook(f) : null;
};
const libSrc = (p: LibPick): Src | null => (libLook(p) ? { name: p.name, make: () => libLook(p)! } : null);
function libAdd(p: LibPick) {
  const f = libSrc(p);
  if (!f) return;
  const into = libInto; libInto = undefined;
  addToList(f, into);
}
/** Where a film of the Library (or a saved film, by name) already is in your list. */
function whereInList(p: LibPick): string[] {
  const key = p.name.trim().toLowerCase();
  const is = (l: Look) => (p.kind === 'saved' ? l.name.trim().toLowerCase() === key : filmOf(l)?.name === p.name);
  return [...O.bank.flatMap((row, k) => row.flatMap((l, v) => (l && is(l) ? [`FILM ${k * PER + v + 1}`] : []))),
    ...O.more.flatMap((l, v) => (is(l) ? [`film ${CAM_N + v + 1}`] : []))];
}
function setSideTab(t: 'mine' | 'lib') {
  sideTab = t;
  try { localStorage.setItem(SIDE_KEY, t); } catch { /* not kept */ }
  if (t === 'mine') { libInto = undefined; endLibPreview(); }
  renderList();
  if (t === 'lib') libEl.querySelector<HTMLInputElement>('input[type="search"]')?.focus({ preventScroll: true });
}
function sideTabs(): HTMLElement {
  const tab = (id: 'mine' | 'lib', text: string) => {
    let spring = 0;   // drag a film over "My films": it opens, to drop the film on a number
    return h('button', { type: 'button', role: 'tab', class: sideTab === id ? 'on' : '', 'aria-selected': String(sideTab === id), onclick: () => setSideTab(id),
      ondragenter: () => { clearTimeout(spring); spring = window.setTimeout(() => { if (sideTab !== id) setSideTab(id); }, 350); },
      ondragleave: () => clearTimeout(spring) }, text);
  };
  return h('div', { class: 'side-tabs', role: 'tablist' }, tab('mine', 'My films'), tab('lib', 'Library'));
}
let libGroup = 'all', libQuery = '';
const libFolded = new Set<string>((() => { try { return JSON.parse(localStorage.getItem(FOLD_KEY) ?? '[]') as string[]; } catch { return []; } })());
const libRows = h('div', { class: 'lib-rows' });
const libChips = h('div', { class: 'lib-chips' });
const libEl = h('div', { class: 'lib' },
  h('input', { type: 'search', placeholder: 'Search films…', 'aria-label': 'Search films', oninput: (e: Event) => { libQuery = (e.target as HTMLInputElement).value.trim().toLowerCase(); libDraw(); } }),
  libChips, libRows,
  h('p', { class: 'help' }, 'Click a film to see it on your photo. + puts it in your list (in the empty number you picked, or the first empty one); or drag it onto a number.'));
function libDraw() {
  const groups: [string, string][] = [['all', 'All'], ['saved', 'Saved'], ...LIB_GROUPS.map(([g, l]) => [g, l] as [string, string])];
  libChips.replaceChildren(...groups.map(([g, label]) => h('button', { type: 'button', class: g === libGroup ? 'on' : '', onclick: () => { libGroup = g; libDraw(); } }, label)));
  const q = libQuery, hit = (name: string, more = '') => !q || `${name} ${more}`.toLowerCase().includes(q);
  const row = (p: LibPick, sub: string, num?: number) => {
    const where = whereInList(p);
    const on = libShow && libShow.kind === p.kind && libShow.name === p.name;
    return h('div', { class: `lib-row${on ? ' on' : ''}`, draggable: 'true', tabindex: 0, title: `${p.name}: click to see it on your photo`,
      onclick: () => libPreview(p), ondblclick: () => libAdd(p), onkeydown: (e: KeyboardEvent) => { if (e.key === 'Enter') libPreview(p); },
      ondragstart: (e: DragEvent) => { e.dataTransfer?.setData(LIB_DRAG, JSON.stringify(p)); if (e.dataTransfer) e.dataTransfer.effectAllowed = 'copy'; } },
      h('div', { class: 'lib-t' }, h('b', {}, num ? `${num}. ${p.name}` : p.name), h('small', {}, sub)),
      h('span', { class: 'lib-in', title: where.length ? `Already in your list: ${where.join(', ')}` : '' }, where.length ? `✓ ${where.join(', ')}` : ''),
      h('button', { type: 'button', class: 'lib-add', title: `Put ${p.name} in your list`, 'aria-label': `Add ${p.name} to your list`, onclick: (e: Event) => { e.stopPropagation(); libAdd(p); } }, '+'),
      p.kind === 'saved' ? h('button', { type: 'button', class: 'lib-del', title: `Delete ${p.name} from your saved films`, 'aria-label': `Delete ${p.name}`, onclick: (e: Event) => {
        e.stopPropagation();
        if (!confirm(`Delete "${p.name}" from your saved films? Films already in your list keep it.`)) return;
        SAVED = SAVED.filter((x) => x.name !== p.name); storeSaved();
        if (libShow?.kind === 'saved' && libShow.name === p.name) endLibPreview();
        libDraw(); toast(`Deleted "${p.name}" from your saved films`);
      } }, '×') : null);
  };
  const head = (tag: 'h3' | 'h4', title: string, key: string, n: number) => {
    const shut = libFolded.has(key) && !q;
    const flip = () => {
      if (q) return;
      if (libFolded.has(key)) libFolded.delete(key); else libFolded.add(key);
      try { localStorage.setItem(FOLD_KEY, JSON.stringify([...libFolded])); } catch { /* not kept */ }
      libDraw();
    };
    return h(tag, { class: `fold-h${shut ? ' shut' : ''}`, tabindex: 0, role: 'button', 'aria-expanded': String(!shut), onclick: flip,
      onkeydown: (e: KeyboardEvent) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); flip(); } } }, h('span', {}, title), h('small', {}, String(n)));
  };
  const open = (key: string) => !libFolded.has(key) || !!q;
  const out: HTMLElement[] = [];
  if (libGroup === 'all' || libGroup === 'saved') {
    const kids = [...SAVED].sort(byName).filter((l) => hit(l.name, l.notes)).map((l) => row({ kind: 'saved', name: l.name }, l.notes || 'Your own film'));
    if (kids.length) out.push(head('h3', 'Your saved films', 'saved', kids.length), ...(open('saved') ? kids : []));
    else if (libGroup === 'saved') out.push(h('p', { class: 'help' }, SAVED.length ? 'No saved film matches.' : 'No saved films yet. Press Save film sim next to a film\'s name to keep it here.'));
  }
  if (libGroup === 'all' || libGroup === 'camera') {
    const kids = CAMERA_FILMS.filter((f) => hit(f.name, f.film)).map((f) => row({ kind: 'film', name: f.name }, f.film, CAMERA_FILMS.indexOf(f) + 1));
    if (kids.length) out.push(head('h3', 'The 20 (FILM 1–20 order)', 'camera', kids.length), ...(open('camera') ? kids : []));
  }
  const secs = librarySections((f) => (libGroup === 'all' || libGroup === f.group) && hit(f.name, f.film));
  for (const g of [...new Set(secs.map(([g]) => g))]) {
    const parts = secs.filter(([x]) => x === g), n = parts.reduce((a, [, , , fs]) => a + fs.length, 0);
    out.push(head('h3', parts[0][1], g, n));
    if (!open(g)) continue;
    for (const [, , brand, fs] of parts) {
      const kids = fs.map((f) => row({ kind: 'film', name: f.name }, f.film));
      if (!brand) { out.push(...kids); continue; }
      const sub = `${g}/${brand}`;
      out.push(head('h4', brand, sub, kids.length), ...(open(sub) ? kids : []));
    }
  }
  if (!out.length) out.push(h('p', { class: 'help' }, 'No film matches.'));
  libRows.replaceChildren(...out);
}
function libPreview(p: LibPick) {
  const look = libLook(p);
  if (!look) return;
  libShow = { ...p, look };
  libBar.hidden = false;
  libBarName.textContent = `Library: ${p.name}`;
  showBadges(); schedulePreview(); libDraw();
}
function endLibPreview() {
  if (!libShow) return;
  libShow = null; libBar.hidden = true;
  showBadges(); schedulePreview(); if (sideTab === 'lib') libDraw();
}
/** A Library film dropped on a number of your list (or after FILM 20). */
function libDrop(p: LibPick, k: number, v: number) {
  const f = libSrc(p);
  if (!f) return;
  const have = slotGet(k, v);
  if (have && !confirm(`Replace ${at(k, v)} ("${have.name}") with ${p.name}?`)) return;
  slotSet(k, v, f.make()); O.k = k; O.v = Math.min(v, k < 0 ? O.more.length - 1 : v);
  save(); renderAll();
  toast(have ? `${p.name} replaced "${have.name}" in ${at(O.k, O.v)}` : `${p.name} added as ${at(O.k, O.v)}`);
}
const libBarName = h('span', {});
const libBar = h('div', { class: 'lib-bar', hidden: true }, libBarName,
  h('button', { type: 'button', class: 'primary', onclick: () => { if (libShow) libAdd(libShow); } }, '+ Add to my list'),
  h('button', { type: 'button', title: 'Back to the film you are editing', onclick: () => endLibPreview() }, 'Done'));
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && libShow && !document.querySelector('dialog[open]')) endLibPreview(); });

// ---- Compare (owner 2026-12-02: "compare film sims on the middle image ... how kodachrome 64 looks against 400H"): under
// the photo, Before or any film of your list, your saved films or the Library; the left of the line shows that film,
// the right the film you are editing. Values: slot:N (N = the place in your list), saved:NAME, film:NAME.
let cmpChoice = '';
function cmpChoices(): [string, [string, string][]][] {
  const list = [...O.bank.flat().flatMap((l, i) => (l ? [[`slot:${i}`, `FILM ${i + 1} · ${l.name}`] as [string, string]] : [])),
    ...O.more.map((l, v) => [`slot:${CAM_N + v}`, `${CAM_N + v + 1} · ${l.name}`] as [string, string])];
  const saved = [...SAVED].sort(byName).map((l) => [`saved:${l.name}`, l.name] as [string, string]);
  const cam = CAMERA_FILMS.map((f, i) => [`film:${f.name}`, `${i + 1}. ${f.name}`] as [string, string]);
  const more = librarySections().map(([, title, brand, fs]) => [`${title}${brand ? ` · ${brand}` : ''}`, fs.map((f) => [`film:${f.name}`, f.name] as [string, string])] as [string, [string, string][]]);
  return ([['Your list', list], ['Your saved films', saved], ['The 20 (FILM 1–20 order)', cam], ...more] as [string, [string, string][]][]).filter(([, x]) => x.length);
}
function cmpLook(c: string): Look | null {
  const i = c.indexOf(':'), kind = c.slice(0, i), v = c.slice(i + 1);
  if (kind === 'slot') { const [k, j] = slotAt(Number(v)); return slotGet(k, j); }
  if (kind === 'saved') { const n = savedIndex(SAVED, v); return n < 0 ? null : SAVED[n]; }
  if (kind === 'film') { const f = filmByName(v); return f ? filmLook(f) : null; }
  return null;
}
/** Where a Compare choice comes from (owner 2026-12-02: two films of the same name, "I don't know which side is which"). */
function cmpWhere(c: string): string {
  const i = c.indexOf(':'), kind = c.slice(0, i), v = c.slice(i + 1);
  if (kind === 'slot') return Number(v) < CAM_N ? `FILM ${Number(v) + 1} of your list` : `Film ${Number(v) + 1} of your list`;
  if (kind === 'saved') return 'Your saved film';
  return CAMERA_FILMS.some((f) => f.name === v) ? 'Library · The 20' : 'Library';
}
let badgeL: HTMLElement, badgeR: HTMLElement, cmpBtn: HTMLButtonElement;
/** The badges over the photo: while comparing, each side's film and where it comes from; Before / After otherwise. */
function showBadges() {
  if (!badgeL) return;
  const two = (el: HTMLElement, where: string, name: string) => { el.replaceChildren(h('span', { class: 'b-where' }, where), h('span', { class: 'b-name' }, name)); el.title = `${where}: ${name}`; };
  const b = cmpChoice ? cmpLook(cmpChoice) : null, mine = cur();
  if (b) {
    two(badgeL, `Left · ${cmpWhere(cmpChoice)}`, b.name);
    if (libShow) two(badgeR, 'Right · Library', libShow.name);
    else two(badgeR, `Right · ${mine ? `${at(O.k, O.v).replace(' (not on the camera)', '')}, editing` : 'editing'}`, mine?.name || 'This film');
  } else {
    badgeL.textContent = 'Before'; badgeL.title = '';
    badgeR.textContent = libShow ? `${libShow.name} · Library` : 'After · approximate'; badgeR.title = '';
  }
  badgeL.classList.toggle('cmp', !!b); badgeR.classList.toggle('cmp', !!b);
  if (cmpBtn) cmpBtn.textContent = b ? `${b.name} · ${cmpWhere(cmpChoice)}` : 'Before (no film)';
  drawCmpTable();
}
function comparePicker(): HTMLElement {
  const search = h('input', { type: 'search', placeholder: 'Search films…', 'aria-label': 'Search films to compare' });
  const list = h('div', { class: 'cmp-list', role: 'listbox' });
  const pop = h('div', { class: 'cmp-pop', hidden: true }, search, list);
  const close = () => { pop.hidden = true; cmpBtn.setAttribute('aria-expanded', 'false'); };
  const pick = (v: string) => { cmpChoice = v; close(); showBadges(); schedulePreview(); };
  const fill = () => {
    const q = search.value.trim().toLowerCase();
    const item = (value: string, text: string) => h('button', { type: 'button', role: 'option', class: value === cmpChoice ? 'on' : '', 'aria-selected': String(value === cmpChoice), onclick: () => pick(value) }, text);
    const out: HTMLElement[] = [];
    if (!q || 'before no film'.includes(q)) out.push(item('', 'Before (no film)'));
    for (const [group, items] of cmpChoices()) {
      const hits = items.filter(([, t]) => !q || t.toLowerCase().includes(q));
      if (hits.length) out.push(h('h4', {}, group), ...hits.map(([v, t]) => item(v, t)));
    }
    if (!out.length) out.push(h('p', { class: 'help' }, 'No film matches.'));
    list.replaceChildren(...out);
  };
  cmpBtn = h('button', { type: 'button', class: 'cmp-btn', 'aria-haspopup': 'listbox', onclick: () => {
    if (!pop.hidden) { close(); return; }
    search.value = ''; fill(); pop.hidden = false; cmpBtn.setAttribute('aria-expanded', 'true');
    list.querySelector<HTMLElement>('.on')?.scrollIntoView({ block: 'center' });
    search.focus();
  } }, 'Before (no film)');
  search.addEventListener('input', fill);
  search.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') { e.preventDefault(); close(); cmpBtn.focus(); }
    else if (e.key === 'Enter') { e.preventDefault(); list.querySelector<HTMLButtonElement>('button')?.click(); }
  });
  document.addEventListener('mousedown', (e) => { if (!pop.hidden && !pop.contains(e.target as Node) && e.target !== cmpBtn) close(); }, true);
  cmpSee = h('button', { type: 'button', class: 'link', hidden: true, title: 'Both films\' settings side by side, under the photos',
    onclick: () => { if (!cmpShown) cmpOpen(true); cmpTable.scrollIntoView({ behavior: 'smooth', block: 'start' }); } }, 'Show settings');
  return h('div', { class: 'cmp-row', title: 'Show another film on the left of the line, the film you are editing on the right. Drag the line to compare. Before shows the photo without a film.' },
    h('span', {}, 'Compare'), cmpBtn, pop, cmpSee);
}

// ---- Compare's settings side by side (a suggestion on the Discord, 2026-12-13; owner: "Yeah! Thats a great idea!!"): while
// Compare shows another film, both films' settings under the photos, in the editor's order and names; by default only
// the settings that differ. In the wide layout the photo keeps its size and the middle pane scrolls while they show
// (the one exception to "the middle window should never scroll", owner 2026-12-13).
let cmpSee: HTMLButtonElement;
const cmpPref = (k: string) => { try { return localStorage.getItem(k) !== '0'; } catch { return true; } };
const cmpSave = (k: string, on: boolean) => { try { localStorage.setItem(k, on ? '1' : '0'); } catch { /* storage blocked */ } };
let cmpOnlyDiff = cmpPref('caduceus.om3.cmpdiff'), cmpShown = cmpPref('caduceus.om3.cmpshow');
/** Shows or hides the settings under the photos (the photo takes the room back in the wide layout). */
function cmpOpen(on: boolean) { cmpShown = on; cmpSave('caduceus.om3.cmpshow', on); drawCmpTable(); schedulePreview(); }
const cmpTable = h('section', { class: 'cmp-table', hidden: true, 'aria-label': 'The two films\' settings side by side' });
function drawCmpTable() {
  const a = cmpChoice ? cmpLook(cmpChoice) : null, b = libShow ? libShow.look : cur();
  cmpTable.hidden = !a || !b || !cmpShown;
  if (cmpSee) { cmpSee.hidden = !a || !b; cmpSee.textContent = cmpShown ? 'Settings ↓' : 'Show settings'; }
  // owner 2026-12-13 ("Scroll down to settings"): the photo keeps its size and the middle pane scrolls down to them
  const pane = document.getElementById('preview');
  if (pane) { pane.classList.toggle('cmp-on', !cmpTable.hidden); if (cmpTable.hidden) pane.scrollTop = 0; }
  if (!a || !b) { cmpTable.replaceChildren(); return; }
  const rows = compareRows(a, b), diff = rows.filter((r) => r.differs).length;
  const shown = rows.filter((r) => (cmpOnlyDiff ? r.differs : r.differs || !r.neutral));
  const only = h('input', { type: 'checkbox', checked: cmpOnlyDiff, onchange: (e: Event) => {
    cmpOnlyDiff = (e.target as HTMLInputElement).checked;
    cmpSave('caduceus.om3.cmpdiff', cmpOnlyDiff);
    drawCmpTable(); schedulePreview();
  } });
  const body: HTMLElement[] = [];
  let group = '';
  for (const r of shown) {
    if (r.group !== group) { group = r.group; body.push(h('tr', { class: 'cmp-group' }, h('th', { colspan: 3, scope: 'colgroup' }, group))); }
    body.push(h('tr', { class: r.differs ? 'cmp-diff' : '' }, h('th', { scope: 'row' }, r.label), h('td', {}, r.a), h('td', {}, r.b)));
  }
  const rightName = libShow ? libShow.name : b.name;
  cmpTable.replaceChildren(
    h('div', { class: 'cmp-head' },
      h('h3', {}, 'Settings side by side'),
      h('span', { class: 'help' }, diff ? `${diff} setting${diff === 1 ? '' : 's'} differ` : 'The same settings'),
      h('label', { class: 'cmp-only' }, only, ' Only what differs'),
      h('button', { type: 'button', class: 'link', title: 'Hide the settings (Show settings, next to Compare, brings them back)', onclick: () => { cmpOpen(false); cmpBtn?.scrollIntoView({ block: 'nearest' }); } }, 'Hide')),
    shown.length
      ? h('table', {},
        h('thead', {}, h('tr', {}, h('th', { scope: 'col' }, 'Setting'),
          h('th', { scope: 'col', title: cmpWhere(cmpChoice) }, h('span', { class: 'cmp-side' }, 'Left'), a.name),
          h('th', { scope: 'col' }, h('span', { class: 'cmp-side' }, 'Right'), rightName))),
        h('tbody', {}, ...body))
      : h('p', { class: 'help' }, cmpOnlyDiff ? 'Both films have the same settings.' : 'Both films are at the camera\'s standard settings.'),
    ...(cmpOnlyDiff ? [] : [h('p', { class: 'help' }, 'Settings at zero or off in both films are left out.')]));
}

/** Film ISO (firmware v0.41-beta8): the ISO the camera holds while this film is picked, saved as OM3MOD/FILMISO.BIN. */
function filmIsoRow(l: Look, changed: () => void) {
  const warn = h('p', { class: 'warn', role: 'status' });
  const showWarn = () => {
    warn.hidden = !l.film_iso || om3Fw42();
    warn.replaceChildren(h('b', {}, 'Needs firmware v0.41: '), 'the export is set to an older firmware, so the ISO is not saved to the card. Choose v0.41 or later under Export › Firmware on the camera.');
  };
  const sel = h('select', {
    'aria-label': 'Film ISO',
    onchange: (e: Event) => {
      const v = Number((e.target as HTMLSelectElement).value);
      if (v) l.film_iso = v; else delete l.film_iso;
      showWarn(); changed();
    },
  }, h('option', { value: '', selected: !l.film_iso }, 'None (the camera\'s own ISO)'),
  ...ISO_VALUES.map(([n]) => h('option', { value: String(n), selected: l.film_iso === n }, isoName(n))));
  showWarn();
  return h('div', { class: 'field film-iso' },
    h('label', { class: 'film-iso-row' }, h('span', { class: 'lbl' }, 'Film ISO'), sel),
    h('span', { class: 'help' }, 'Like a roll of film: while this film is picked, the camera holds this ISO in photos (not video) and gives your own ISO back with a film that has none. Needs Caduceus v0.41 or later, with its CODE.BIN in OM3MOD.'),
    warn);
}

function renderOm3Editor(l: Look) {
  // v0.21: Grain with Glow / Clarity or an Art Effect takes the camera's slow route: say so next to the Grain setting
  const grainWarn = h('p', { class: 'warn', role: 'status' });
  const showWarn = () => {
    grainWarn.replaceChildren(
      ...(slowGrain(l) ? [h('b', {}, 'Slower saving: '), 'Glow / Clarity and Frame together with grain use a slower way (about 3 seconds more per photo, no fast burst). Grain with any one of them, or with Shading, is as fast as normal. '] : []),
      ...(monoGrain(l) ? [h('b', {}, 'Firmware v0.24.1 only: '), 'Shading with grain turned the photo black and white there, so looks saved for v0.24.1 get Shading 0.'] : []));
    grainWarn.hidden = !slowGrain(l) && !monoGrain(l);
  };
  const fxChanged = () => { changed(); showWarn(); };
  showWarn();
  const el = $('#editor');
  const k = O.k, v = O.v;
  const changed = () => { save(); schedulePreview(); refreshProblems(); };
  const np = om3NameProblem(l.name);
  const nameInput = h('input', {
    type: 'text', value: l.name, maxlength: OM3_NAME_MAX, spellcheck: 'false', autocomplete: 'off', 'aria-describedby': 'name-help',
    onchange: checkpoint, onkeydown: enterCommits,
    oninput: (e: Event) => draft(() => {
      l.name = (e.target as HTMLInputElement).value;
      const p = om3NameProblem(l.name);
      $('#name-help').textContent = p ?? `${l.name.length} / ${OM3_NAME_MAX} · shown under the wheel on the Film page`;
      $('#name-help').className = p ? 'help err' : 'help';
      const row = document.querySelector(`#list li[data-at="${posOf(k, v)}"] .nm`);
      if (row) row.textContent = l.name || '(no name)';
      changed();
    }),
  });
  const notesBytes = () => new TextEncoder().encode(l.notes).length;
  const film = filmOf(l), mine = film ? null : savedSourceOf(l, SAVED, (n) => !!filmByName(n)), orig = film || mine ? undefined : libraryOrigin(l, LIBRARY);
  el.replaceChildren(
    h('div', { class: 'ed-head' },
      h('label', { class: 'field grow' }, h('span', { class: 'lbl' }, `Name · ${at(k, v)}`), nameInput,
        h('span', { id: 'name-help', class: np ? 'help err' : 'help' }, np ?? `${l.name.length} / ${OM3_NAME_MAX} · shown under the wheel on the Film page`)),
      h('div', { class: 'ed-btns' },
        h('button', {
          class: 'share-btn', title: film ? `Restore the ${film.name} film sim's values` : mine ? `Back to your saved film sim "${mine.name}"` : orig ? `Restore the built-in "${orig.name}" values (OM-3 version)` : 'Set every value to neutral',
          onclick: () => {
            const r = film ? Object.assign(filmLook(film), { name: l.name }) : mine ? fromSaved(mine, l.name) : toOm3(resetLook(l, LIBRARY, [])).look ?? blankProfile(l.name);
            if (l.film_iso) r.film_iso = l.film_iso; else delete r.film_iso;   // the film's ISO is not one of its values: kept
            slotSet(k, v, r); save(); renderAll();
            toast(film ? `"${r.name}" restored to the ${film.name} film sim` : mine ? `"${r.name}" restored to your saved film sim "${mine.name}"` : orig ? `"${r.name}" restored to the built-in values` : `"${l.name}" reset to neutral`);
          },
        }, 'Reset look'),
        // owner 2026-12-02: "There should be an option though to reset all (which resets everything to 0)"
        h('button', {
          class: 'share-btn', title: 'Every setting to 0 (the name, notes and Film ISO stay). Reset look brings the film back.',
          onclick: () => {
            const r: Look = { ...blankProfile(l.name), notes: l.notes };
            if (l.origin !== undefined) r.origin = l.origin;
            if (l.lib !== undefined) r.lib = l.lib;
            if (l.film_iso) r.film_iso = l.film_iso;
            slotSet(k, v, r); save(); renderAll();
            const from = film?.name ?? mine?.name;
            toast(`"${l.name}": every setting reset to 0${from ? ` (Reset look brings ${from} back)` : ''}. Undo brings them back.`);
          },
        }, 'Reset all'),
        h('button', { class: 'share-btn', onclick: () => saveFilm(l), title: 'Keep a copy of this look in your saved films (Library › Saved), to add it again later' }, 'Save film sim'),
        h('button', { class: 'share-btn', onclick: () => om3ShareProfile(l), title: 'Share this look as a link' }, 'Share'))),
    filmIsoRow(l, changed),
    h('label', { class: 'field' }, h('span', { class: 'lbl' }, 'Notes'),
      h('textarea', {
        rows: 3, maxlength: 400, placeholder: 'What the look is for…', onchange: checkpoint,
        oninput: (e: Event) => draft(() => {
          l.notes = (e.target as HTMLTextAreaElement).value;
          const b = notesBytes();
          $('#notes-help').textContent = `${b} / ${NOTE_MAX} bytes · kept in the looks file (not on the card)`;
          $('#notes-help').className = b > NOTE_MAX ? 'help err' : 'help';
          changed();
        }),
      }, l.notes),
      h('span', { id: 'notes-help', class: notesBytes() > NOTE_MAX ? 'help err' : 'help' }, `${notesBytes()} / ${NOTE_MAX} bytes · kept in the looks file (not on the card)`)),
    wbPanel(l, changed),
    toneCurvePanel(l, changed),
    hslPanel(l, changed, 'colour'),
    hslPanel(l, changed, 'split'),
    mixPanel(l, changed),
    swapRow(l, changed),
    h('div', { class: 'group cam rows' },
      crow('Contrast', OM3.contrast, () => l.advice.contrast ?? 0, (x) => { l.advice.contrast = x; }, [
        'The camera\'s Contrast for this film, −2 to +2. + makes the picture punchier: on the OM-3 mostly brighter highlights, with slightly deeper shadows; − makes it flatter and softer.',
        'How to use: drag the slider or use − / +; double-click to zero. For finer control of the tones, use the Tone Curve.']),
      (() => {
        const { inp, out } = slider(SHARP.lo, SHARP.hi, l.advice.sharpness ?? 0, (x) => { l.advice.sharpness = x; changed(); }, sharpLabel, 'Sharpness');
        return withHelp(h('div', { class: 'crow' }, h('span', { class: 'cname' }, 'Sharpness'), steps(inp), out), 'Sharpness', [
          'The camera\'s sharpening for photos with this film: 0 is its normal, +1 and +2 crisper, −1 to −4 softer, −5 Off (no sharpening, the most film-like).',
          'How to use: drag the slider or use − / +; double-click for 0. The preview shows the change at this size; up close the camera\'s effect is finer.',
          fwLine('Firmware v0.22', 'needed below −2.')]);
      })(),
      cseg('Noise Filter', [['off', 'Menu'], ['film', 'Off'], ['fine', 'Low'], ['standard', 'Std'], ['high', 'High']], l.grain,
        (x) => { l.grain = x as Look['grain']; renderEditor(); changed(); }, [
          'The camera\'s noise reduction for photos with this film. Menu keeps whatever the camera\'s menu is set to; Off, Low, Std (Standard) and High override it for this film. Lower settings keep more fine detail and a little noise (more film-like); High smooths more, which helps at high ISO.',
          'How to use: pick one. Not shown in the preview.']),
      cseg('Vignette Correction', [['off', 'Off'], ['on', 'On']], l.lens_correction ? 'on' : 'off', (x) => {
        if (x === 'on') l.lens_correction = true; else delete l.lens_correction;
        renderEditor(); changed();
      }, [
        'Off leaves the lens\'s own darker corners, as many film cameras did; On lets the camera brighten them as it normally does.',
        'How to use: pick Off or On. The preview shows Off as a typical prime at f/4 (corners about 15 % darker); wide-open apertures and wide lenses darken the corners more.',
        fwLine('Firmware v0.21', 'needed for the choice; before it every film keeps the camera\'s correction.')])),
    h('div', { class: 'group cam rows' },
      crow('Shading Effect', OM3.shading, () => l.vignette, (x) => { l.vignette = x; }, [
        'The camera\'s own Shading, −5 to +5: − darkens the edges and corners toward black, + lightens them toward white; the middle of the picture is left alone.',
        'Every level is strong: even 1 takes the corners most of the way, and each step adds a little more (measured on an OM-3).',
        'How to use: drag the slider or use − / +; double-click to zero.']),
      (() => {
        const e = l.effect, v = !e ? 0 : e.type === 'clarity' ? e.strength : -e.strength;
        const { inp, out } = slider(-OM3.fx, OM3.fx, v, (x) => {
          l.effect = x === 0 ? null : x > 0 ? { type: 'clarity', strength: x } : { type: 'bloom', strength: -x };
          fxChanged();
        }, (x) => (x === 0 ? '0' : x > 0 ? `+${x}` : String(x)), 'Glow / Clarity');
        return withHelp(h('div', { class: 'crow' }, h('span', { class: 'cname' }, pmIcon('glow'), 'Glow / Clarity'), steps(inp), out), 'Glow / Clarity', [
          '+ Clarity: more local contrast, so textures and mid-tones look crisper, 1 to 5. − Glow: a soft, dreamy glow mixed into the photo (the camera\'s Soft Focus), 1 to 5. A film has one or the other.',
          'How to use: drag right for Clarity, left for Glow; double-click to zero.',
          fwLine('Firmware up to v0.42-beta', 'the camera shows + and − the other way round. The film looks the same.'),
          fwLine('Firmware v0.20', 'needed.')]);
      })(),
      ...(() => {
        const note = h('p', {});
        const show = () => {                     // after each preview: is the glow on this photo?
          const v = l.halation ?? 0, r = lastHalation;
          note.hidden = !v || (om3Fw28() && r !== 'off' && r !== 'none');
          if (!om3Fw28()) { note.className = 'warn'; note.replaceChildren(h('b', {}, 'Needs firmware v0.28: '), 'the export is set to an older firmware, so Halation is not previewed or saved. Choose "v0.28 or later" under Export › Firmware on the camera.'); }
          else if (r === 'off') { note.className = 'help'; note.replaceChildren(h('b', {}, 'Not on this photo: '), 'like the camera, Halation fades out in bright, daylight photos. Pick a night photo with lights, such as Night street or Blue hour, to see it.'); }
          else { note.className = 'help'; note.replaceChildren(h('b', {}, 'Not on this photo: '), 'it has no bright lights for the glow to form around.'); }
        };
        afterPreview = show;
        const { inp, out } = slider(0, OM3.halation, l.halation ?? 0, (x) => { if (x) l.halation = x; else delete l.halation; changed(); }, (x) => (x ? `+${x}` : '0'), 'Halation strength');
        show();
        // v0.40.3: Halation Radius (by fernandezk26); menu-order: one page with the strength on the camera, Bloom (0, the
        // v0.40 halo) retired: it runs as Medium
        const rz = l.halation_radius || 2;
        const rzRow = cseg('Radius', [['1', 'Tight'], ['2', 'Medium'], ['3', 'Wide']], String(rz), (x) => {
          l.halation_radius = Number(x);
          renderEditor(); changed();
        }, [
          'How far the glow reaches around a light: Tight (close to the light), Medium or Wide (furthest). Up to v0.41 there was a fourth, Bloom (the soft halo of v0.40); a film set to Bloom now uses Medium.',
          'How to use: pick one. With v0.41 or later chosen under Export › Firmware on the camera, CURVES.BIN carries it to the camera. For older firmware the looks file has no place for the radius: set it on the camera after loading the looks. A photo\'s code carries it, so Open… on a photo or a pasted code brings it back.',
          fwLine('Firmware v0.40.3', 'needed.')],
          rz !== 2 && !om3Fw41() ? h('p', { class: 'help' }, h('b', {}, 'Set on the camera: '), `the looks file has no place for the radius: set Radius ${['', 'Tight', 'Medium', 'Wide'][rz]} on the camera after loading the looks.`) : null);
        return [withHelp(h('div', { class: 'crow' }, h('span', { class: 'cname' }, pmIcon('halo'), 'Halation'), steps(inp), out), 'Halation', [
          'A red-orange glow around bright lights in darker scenes, as on cinema film, 1 to 5. Like the camera, it fades out in bright daylight photos; pick a night photo with lights (Night street, Blue hour) to see it. Works with or without Glow. How far the glow reaches: Radius, under it. On the camera both are on the one Halation page: the rear dial the strength, the front dial the radius.',
          'How to use: drag the slider or use − / +; double-click to zero.',
          fwLine('Firmware v0.28', 'needed; saving a photo with Halation takes a little longer.')], note), rzRow];
      })()),
    h('div', { class: 'group cam rows' },
      ...(() => {                                // v0.40: Film Grain Off, 1..5 and Grain Size, as the camera's rows
        const note = h('p', { class: 'help' });
        const show = () => {
          const st = grainStrength(l), sz = l.grain_size ?? 2;
          note.hidden = !st || ((st === 2 || st === 3 || st === 5) && sz === 2) || om3Fw41();   // card grain: CURVES.BIN v2 carries both
          const saved = [0, 2, 2, 3, 5, 5][st];
          note.replaceChildren(h('b', {}, 'Set on the camera: '), `the looks file keeps grain as 2, 3 or 5 at Medium (Low / Med / High on older firmware), so this look saves as ${saved} Medium. Set ${st !== saved ? `Film Grain ${st}` : ''}${st !== saved && sz !== 2 ? ' and ' : ''}${sz !== 2 ? `Size ${sz === 1 ? 'Fine' : 'Coarse'}` : ''} on the camera after loading the looks.`);
        };
        const { inp, out } = slider(0, 5, grainStrength(l), (x) => { setGrainStrength(l, x); show(); changed(); }, (x) => (x ? String(x) : 'Off'), 'Film Grain strength');
        const sizeRow = cseg('Size', [['1', 'Fine'], ['2', 'Medium'], ['3', 'Coarse']], String(l.grain_size ?? 2), (x) => {
          if (x === '2') delete l.grain_size; else l.grain_size = Number(x);
          renderEditor(); changed();
        }, [
          'How big the grain is: Fine, Medium or Coarse.',
          'How to use: pick one. With v0.41 or later chosen under Export › Firmware on the camera, CURVES.BIN carries it to the camera. For older firmware the looks file has no place for the size, so films start at Medium: set Fine or Coarse on the camera after loading the looks.',
          fwLine('Firmware v0.40', 'needed.')]);
        show();
        return [withHelp(h('div', { class: 'crow' }, h('span', { class: 'cname' }, 'Film Grain'), steps(inp), out), 'Film Grain', [
          'Colour film grain the camera adds as the photo develops: Off, or 1 (light) to 5 (strong). It is the same in the shadows and the highlights, with a little colour speckle, as on colour film. The preview shows it as the photo looks at this size.',
          'How to use: drag the slider or use − / +; then pick its size under it. On the camera both are on the one Film Grain page: the rear dial the strength, the front dial the size.',
          'The looks file holds 2, 3 or 5 (Low / Med / High on firmware before v0.40); with v0.41 or later chosen under Export › Firmware on the camera, CURVES.BIN carries 1 and 4 too. For older firmware set 1 or 4 on the camera after loading the looks.',
          fwLine('Firmware v0.40', 'needed for 1 to 5 and the size.')]),
          sizeRow, note];
      })(),
      ...(() => {
        const note = h('p', {});
        const show = () => {
          note.hidden = !l.border;
          if (!om3Fw28()) { note.className = 'warn'; note.replaceChildren(h('b', {}, 'Needs firmware v0.40: '), 'the export is set to an older firmware, so the Border is not previewed or saved. Choose "v0.28 or later" under Export › Firmware on the camera.'); }
          else note.hidden = true;
        };
        const { inp, out } = slider(-OM3.border, OM3.border, l.border ?? 0, (x) => { if (x) l.border = x; else delete l.border; show(); changed(); }, (x) => (x > 0 ? `+${x} white` : x < 0 ? `${x} black` : '0'), 'Border');
        show();
        return [withHelp(h('div', { class: 'crow' }, h('span', { class: 'cname' }, 'Border'), steps(inp), out), 'Border', [
          'A plain border around the photo, the same width on every side: + white, − black, from 1.5 % (1) to 7.5 % (5) of the photo\'s short side. JPEGs only: the photo keeps its size and the border covers its outer edge; at a crop (Image Aspect) it sits inside the crop.',
          'How to use: drag right for white, left for black; double-click for none.',
          fwLine('Firmware v0.40', 'needed (black from v0.40-beta); older firmware ignores it.')], note)];
      })(),
      grainWarn),
    ...(rollsOn() ? [rollPanel(l, changed)] : []),
    h('div', { id: 'problems' }));
  refreshProblems();
}

// ---- OM-3 links: a whole bank (ob1_) or one look (op1_), deflated JSON. Unlike look codes they keep Contrast and Sharp.
async function zpipe(data: Uint8Array, s: CompressionStream | DecompressionStream): Promise<Uint8Array> {
  const out = new Response(new Blob([data as BlobPart]).stream().pipeThrough(s));
  return new Uint8Array(await out.arrayBuffer());
}
const toB64u = (b: Uint8Array) => { let s = ''; for (const x of b) s += String.fromCharCode(x); return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''); };
const fromB64u = (s: string) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), (c) => c.charCodeAt(0));
/** A whole bank as it leaves the tool: the newest firmware any of its looks needs, and each look with its own. */
const exportBank = () => ({ schema: BANK_SCHEMA, min_fw: FW_NAME[bankMinFw(O.bank)], name: O.name, bank: O.bank.map((r) => r.map((l) => (l ? exportLook(l) : null))),
  ...(O.more.length ? { more: O.more.map(exportLook) } : {}) });
/** "Needs Caduceus v0.26 or later on the camera." when more than the oldest the tool exports for. */
const fwNote = (fw: Fw) => (fw > 20 ? `Needs Caduceus v${FW_NAME[fw]} or later on the camera.` : '');
async function encodeOm3(prefix: string, v: unknown) { return prefix + toB64u(await zpipe(new TextEncoder().encode(JSON.stringify(v)), new CompressionStream('deflate'))); }
async function decodeOm3(prefix: string, t: string): Promise<unknown> {
  const s = t.trim().replace(/^.*#/, '').replace(/\s+/g, '');
  try { return JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(await zpipe(fromB64u(s.slice(prefix.length)), new DecompressionStream('deflate')))); }
  catch { throw new Error('This link is damaged or incomplete: copy it again.'); }
}
const isOm3Code = (t: string, p: string) => new RegExp(`(^|#)\\s*${p}`).test(t.trim());

/** `more`: the file's films after FILM 20; a file without them (the card's LOOKS.BIN, older files) keeps yours. */
function replaceBank(bank: Bank, msg: string, name?: string, more?: Look[]) {
  O.bank = bank; if (name) O.name = name; if (more) O.more = more; O.k = 0; O.v = 0;
  save(); renderAll();
  const probs = validateBank(bank);
  toast(probs.length ? `${msg}. ${probs.length} problem(s) to fix before export.` : msg, probs.length ? 'err' : 'ok');
}
async function om3OnFile(e: Event) {
  const input = e.target as HTMLInputElement, files = [...(input.files ?? [])];
  input.value = '';
  await om3OpenFiles(files);
}
async function om3OpenFiles(files: File[]) {
  // Several files at once (the card's LOOKS.BIN with its CURVES.BIN): the looks first, then the curves and mix on them.
  const read = await Promise.all(files.map(async (f) => ({ f, bytes: new Uint8Array(await f.arrayBuffer()) })));
  const after = (b: Uint8Array) => (b.length >= 4 && ['OM3K', 'OMPI'].includes(String.fromCharCode(...b.subarray(0, 4))) ? 1 : 0);   // CURVES.BIN, FILMISO.BIN
  read.sort((a, b) => after(a.bytes) - after(b.bytes));
  for (const { f, bytes } of read) await om3OpenOne(f, bytes);
}
async function om3OpenOne(f: File, bytes: Uint8Array) {
  if (/\.(cube|xmp|lrtemplate|costyle)$/i.test(f.name)) { await gradeDialog(f); return; }
  const magic = bytes.length >= 4 ? String.fromCharCode(...bytes.subarray(0, 4)) : '';
  try {
    if (magic === 'OM3P') { const bk = readProfiles(bytes, om3Fw28()); replaceBank(bk, `Opened ${f.name} (${bk.flat().filter(Boolean).length} looks)`); return; }
    if (magic === 'OM3K') { om3OpenCurves(bytes, f.name); return; }
    if (magic === 'OMPI') { om3OpenFilmIso(bytes, f.name); return; }
    if (magic === 'OMFS') { await om3OpenFilms(f, bytes); return; }
    if (magic === 'OM3N') { toast('That is NAMES.BIN (the name pictures). Open LOOKS.BIN instead: it holds the names too.', 'err'); return; }
    if (bytes[0] === 0xff && bytes[1] === 0xd8) {                                  // v0.27: a JPEG from the camera: its om3.1. code
      const txt = new TextDecoder('latin1').decode(bytes.subarray(0, Math.min(bytes.length, 262144)));
      const m = /Caduceus [^\0]*?om3\.1\.[A-Za-z0-9_-]{43}/.exec(txt) ?? PHOTO_RE.exec(txt);
      if (!m) {                                                                      // no photo code (COLOR on its own settings): the look in the XMP (docs/FORMATS.md "XMP fields")
        let x: ReturnType<typeof lookFromPhoto> | null = null;
        try { x = lookFromPhoto(bytes); } catch { /* no cad: fields either */ }
        if (x) { placeLook({ look: x.look, changed: [], dropped: [] }); return; }
        toast('This photo has no Caduceus film code (taken without a film, or before v0.27).', 'err'); return;
      }
      const film = m[0].startsWith('om3.2.') ? /FILM \d+ [\x20-\x7e]{1,16}(?=\0)/.exec(txt)?.[0] : null;   // om3.2: the code alone; the name is in ImageDescription
      await om3ImportCode(film ? `${film} ${m[0]}` : m[0], false); return;
    }
    const j = JSON.parse(new TextDecoder().decode(bytes));
    if (j && j.schema === BANK_SCHEMA) { const b = parseBank(j, parseLook); replaceBank(b.bank, `Opened "${b.name}"`, b.name, b.more); return; }
    if (isOneLook(j)) { placeLook({ look: parseLook(j, f.name), changed: [], dropped: [] }); return; }
    if (isRecipe(j)) { placeLook({ look: lookFromRecipe(j), changed: [], dropped: [] }); return; }   // a readable recipe with its photo code
    throw new Error('not an OM-3 file');
  } catch (err) { toast(`Not an OM-3 FILMS.BIN, LOOKS.BIN, CURVES.BIN, FILMISO.BIN or looks file: ${(err as Error).message}`, 'err'); }
}
/** One look's JSON (a look as it leaves the tool, schema caduceus-om3-look/N, or the same fields without the schema). */
const isOneLook = (j: unknown): j is Record<string, unknown> => !!j && typeof j === 'object' && !Array.isArray(j)
  && typeof (j as Record<string, unknown>).name === 'string' && Array.isArray((j as Record<string, unknown>).hue)
  && ((j as Record<string, unknown>).schema === undefined || /^caduceus-om3-look\//.test(String((j as Record<string, unknown>).schema)));
/** FILMS.BIN (firmware v0.41): its LOOKS.BIN first, then its CURVES.BIN and FILMISO.BIN on those looks (NAMES.BIN
 *  is the name pictures: LOOKS.BIN holds the names). */
async function om3OpenFilms(f: File, bytes: Uint8Array) {
  const parts = filmsParts(bytes), order = ['LOOKS.BIN', 'CURVES.BIN', 'FILMISO.BIN'];
  const use = parts.filter((p) => order.includes(p.name)).sort((a, b) => order.indexOf(a.name) - order.indexOf(b.name));
  if (!use.length) throw new Error('this FILMS.BIN holds no films');
  for (const p of use) await om3OpenOne(new File([p.data as BlobPart], `${f.name} (${p.name})`), p.data);
}
/** CURVES.BIN (firmware v0.30): each film's curves and colour mix, back on the looks of the LOOKS.BIN it was saved with. */
function om3OpenCurves(bytes: Uint8Array, name: string) {
  const { matched, looks } = applyCurvesBin(O.bank, readCurvesBin(bytes));
  if (!matched) { toast(`${name} was saved for other looks: none of these ${looks} matches it. Open the LOOKS.BIN saved with it first, or both together.`, 'err'); return; }
  save(); renderAll();
  toast(`Curves and colour mix from ${name} on ${matched} of ${looks} looks${matched < looks ? ' (the others were changed since, or come from another set)' : ''}`);
}

/** FILMISO.BIN (firmware v0.41-beta8): each film's ISO, back on the looks of the LOOKS.BIN it was saved with. */
function om3OpenFilmIso(bytes: Uint8Array, name: string) {
  const { matched, looks } = applyFilmIsoBin(O.bank, profilesBin(O.bank, 28), readFilmIsoBin(bytes));
  if (!matched) { toast(`${name} was saved for other looks: none of these ${looks} matches it. Open the LOOKS.BIN saved with it first, or both together.`, 'err'); return; }
  save(); renderAll();
  toast(`Film ISOs from ${name} on ${matched} of ${looks} looks${matched < looks ? ' (the others were changed since, or come from another set)' : ''}`);
}

async function om3OnGradeFile(e: Event) {
  const f = (e.target as HTMLInputElement).files?.[0];
  (e.target as HTMLInputElement).value = '';
  if (f) await gradeDialog(f);
}

/** The first free FILM (the selected one when empty, then one in the same COLOR), or null when all 20 are in use. */
function freeFilm(): { k: number; v: number } | null {
  if (O.k >= 0) {
    if (!O.bank[O.k][O.v]) return { k: O.k, v: O.v };
    const free = O.bank[O.k].findIndex((x) => !x);
    if (free >= 0) return { k: O.k, v: free };
  }
  const any = O.bank.flat().findIndex((x) => !x);
  return any >= 0 ? { k: Math.floor(any / PER), v: any % PER } : null;
}

/** A film from the user's own .cube LUT, Lightroom preset or Capture One style (#103): the camera settings that come closest (src/convert.ts),
 *  previewed next to the grade itself on the current photo. The file stays in the browser. */
async function gradeDialog(f: File) {
  const text = await f.text();
  let tf: Transform, kind: string, title: string;
  const warn: Node[] = [];
  let extras: ReturnType<typeof lightroomExtras> | null = null;
  try {
    if (/\.cube$/i.test(f.name)) {
      const cube = parseCube(text);
      tf = (c) => cubeApply(cube, c); kind = 'LUT'; title = cube.title || f.name.replace(/\.cube$/i, '');
      if (looksLikeLog(`${cube.title} ${f.name}`, tf)) warn.push(h('p', { class: 'warn' }, h('b', {}, 'This LUT looks made for Log video. '),
        'It expects flat Log footage, not a finished photo, so on a camera JPEG it is far too strong. The film below follows it anyway: use a LUT made for normal (Rec.709 / sRGB) pictures for a good result.'));
    } else if (/\.costyle$/i.test(f.name) || /<SL[\s>]/.test(text.slice(0, 400))) {
      const p = parseCaptureOne(text, f.name);
      tf = captureOneTransform(p); kind = 'Capture One style'; title = p.name;
      extras = captureOneExtras(p);
      if (Object.keys(p.e).length === 0) throw new Error('This style has no settings.');
    } else {
      const p = parseLightroom(text, f.name);
      p.table = (await lightroomTable(text)) ?? undefined;   // a creative profile's colours (most film presets keep them there)
      tf = lightroomTransform(p); kind = 'Lightroom preset'; title = p.name;
      extras = lightroomExtras(p);
      if (Object.keys(p.s).length === 0 && Object.keys(p.curves).length === 0 && !p.table) throw new Error('This preset has no develop settings.');
      const prof = lightroomProfileName(text);
      if (prof) warn.push(h('p', { class: 'warn' }, h('b', {}, `This preset uses the profile "${prof}", which isn't inside this file. `),
        'Its colours are in the profile\'s own .xmp file (some sellers keep those in a separate "profiles" folder): open that file here to get them. The film below has only what this preset itself holds.'));
    }
  } catch (err) { toast(`Can't read ${f.name}: ${(err as Error).message}`, 'err'); return; }
  const full = title.replace(/[_]+/g, ' ').replace(/\s+/g, ' ').trim();
  const cut = full.length <= OM3_NAME_MAX ? full : (full.slice(0, OM3_NAME_MAX + 1).replace(/\s+\S*$/, '') || full.slice(0, OM3_NAME_MAX));
  const name = cut.trim() || 'My grade';
  const status = h('p', { class: 'help' }, 'Finding the camera settings that come closest… 0 %');
  const body = h('div', { class: 'grade' }, status);
  const dlg = modal(`Film from ${f.name}`, body);
  const res = await fitLook(tf, name, (x) => new Promise<void>((r) => { status.textContent = `Finding the camera settings that come closest… ${Math.round(x * 100)} %`; setTimeout(r, 0); }),
    { curves: fwSetting() >= 28 });   // the RGB curves and Color Mix, as the previews show them (splitPv)
  if (!dlg.open) return;
  const look = res.look;
  look.notes = `Made from the ${kind} "${title}" (an approximation with the camera's own settings).`.slice(0, 200);
  if (extras) {
    const x = extras.look;
    if (x.film_grain) Object.assign(look, { film_grain: x.film_grain, grain_strength: x.grain_strength, grain_size: x.grain_size });
    if (x.vignette) look.vignette = x.vignette;
    if (x.effect) look.effect = x.effect;
    if (x.advice?.sharpness) look.advice.sharpness = x.advice.sharpness;
  }
  // previews: the grade itself and the film, on the current photo
  const pvs: Node[] = [];
  if (srcData) {
    const sc = Math.min(1, 480 / srcData.width), W = Math.max(1, Math.round(srcData.width * sc)), H = Math.max(1, Math.round(srcData.height * sc));
    const small = document.createElement('canvas'); small.width = W; small.height = H;
    const full = document.createElement('canvas'); full.width = srcData.width; full.height = srcData.height;
    full.getContext('2d')!.putImageData(srcData, 0, 0);
    small.getContext('2d')!.drawImage(full, 0, 0, W, H);
    const base = small.getContext('2d')!.getImageData(0, 0, W, H);
    const graded = new ImageData(W, H), film = new ImageData(W, H), memo = new Map<number, RGB>();
    for (let i = 0; i < W * H * 4; i += 4) {
      const key = (base.data[i] >> 2) << 12 | (base.data[i + 1] >> 2) << 6 | (base.data[i + 2] >> 2);
      let o = memo.get(key);
      if (!o) { o = tf([base.data[i] / 255, base.data[i + 1] / 255, base.data[i + 2] / 255]); memo.set(key, o); }
      graded.data[i] = o[0] * 255 + 0.5; graded.data[i + 1] = o[1] * 255 + 0.5; graded.data[i + 2] = o[2] * 255 + 0.5; graded.data[i + 3] = 255;
    }
    renderLook(base, film, splitPv(look), { advice: true, camera: CAM });
    const cv = (d: ImageData, label: string) => { const c = h('canvas', { class: 'film-pv', 'aria-label': label }); c.width = W; c.height = H; c.getContext('2d')!.putImageData(d, 0, 0); return h('figure', {}, c, h('figcaption', {}, label)); };
    pvs.push(h('div', { class: 'grade-pv' }, cv(graded, `Your ${kind}`), cv(film, 'The OM-3 film (camera settings)')));
  } else pvs.push(h('p', { class: 'help' }, 'Pick a photo in the preview to compare the two.'));
  const words = { close: 'Close match', fair: 'Fair match', rough: 'Rough match' }[res.quality];
  const more = { close: 'The camera gets very near this grade.', fair: 'The overall feel carries over; some colours differ.',
    rough: 'This grade does things the camera\'s settings can\'t (for example moving one shade differently from its neighbours): the film keeps its general direction.' }[res.quality];
  const nameIn = h('input', { type: 'text', id: 'grade-name', value: name, maxlength: String(OM3_NAME_MAX), 'aria-label': 'Film name' });
  const notes: Node[] = [];
  if (extras?.mapped.length) notes.push(h('p', { class: 'help' }, h('b', {}, 'Also carried over: '), extras.mapped.join(' · ')));
  if (extras?.dropped.length) notes.push(h('p', { class: 'help' }, h('b', {}, 'Left out (no camera setting): '), extras.dropped.join(', ')));
  const add = h('button', { class: 'primary', onclick: () => {
    const t = freeFilm();
    look.name = (nameIn.value.trim() || name).slice(0, OM3_NAME_MAX);
    const np = om3NameProblem(look.name); if (np) { toast(np, 'err'); return; }
    dlg.close(); putLook(look, t, '');
  } }, 'Add as a film');
  body.replaceChildren(
    ...warn,
    ...pvs,
    h('p', { class: 'grade-score' }, h('b', {}, words), ` · colour difference ${res.after.toFixed(1)} (the camera's normal look: ${res.before.toFixed(1)}; lower is closer). `, more),
    ...notes,
    h('label', { class: 'grade-name' }, 'Film name ', nameIn),
    h('p', { class: 'help' }, `The film uses only the camera's own settings, so you can change it like any other. Your ${kind} stays on your computer: it isn't stored here or uploaded.`),
    h('div', { class: 'modal-actions' }, h('button', { onclick: () => dlg.close() }, 'Cancel'), add));
}

/** Put a look in the first free FILM, or after FILM 20 (not on the camera) when all 20 are in use: opening a look
 *  never replaces one of your films (owner 2026-12-02). */
function putLook(look: Look, t: { k: number; v: number } | null, more: string) {
  const [k, v] = t ? [t.k, t.v] : [MORE, O.more.length];
  slotSet(k, v, look); O.k = k; O.v = v;
  save(); renderAll();
  if (!t) document.querySelector(`#list li.look[data-at="${posOf(k, v)}"]`)?.scrollIntoView({ block: 'nearest' });
  toast(t ? `Added "${look.name}" as ${at(k, v)}${more}`
    : `All 20 films are in use, so "${look.name}" was added as film ${CAM_N + v + 1} (not on the camera). Put on camera… swaps it in${more}`);
}
function placeLook(c: { look: Look; changed: string[]; dropped: string[] }): boolean {
  putLook(c.look, freeFilm(), `${om3Changes(c)}${minFw(c.look) > 20 ? ` · needs Caduceus v${FW_NAME[minFw(c.look)]} or later` : ''}`);
  return true;
}
async function om3ImportCode(t: string, fromLink: boolean): Promise<boolean> {
  try {
    if (isOm3Code(t, OB_PREFIX)) {
      const b = parseBank(await decodeOm3(OB_PREFIX, t), parseLook), m = b.more;
      const n = b.bank.flat().filter(Boolean).length + (m?.length ?? 0);
      if (!confirm(`Open the shared looks "${b.name}" (${n} looks)? They replace your current looks (Undo brings them back).`)) return fromLink;
      replaceBank(b.bank, `Opened "${b.name}"${bankMinFw(b.bank) > 20 ? ` · needs Caduceus v${FW_NAME[bankMinFw(b.bank)]} or later` : ''}`, b.name, m);
      return true;
    }
    const fromPhoto = PHOTO_RE.test(t) && !isOm3Code(t, OP_PREFIX);
    if (!fromPhoto && !isOm3Code(t, OP_PREFIX)) throw new Error('This is not an OM-3 look link (it starts with op1_ or ob1_) or a photo\'s om3.1. / om3.2. code.');
    const c: { look: Look | null; changed: string[]; dropped: string[] } = { look: fromPhoto ? lookFromPhotoCode(t) : parseLook(await decodeOm3(OP_PREFIX, t), 'look'), changed: [], dropped: [] };
    if (!c.look) throw new Error('That link holds no look.');
    return placeLook(c as { look: Look; changed: string[]; dropped: string[] });
  } catch (e) {
    importCodeMsg((e as Error).message);
    return false;
  }
}

/** The Share tab: a link to all the looks and their recipe codes. */
async function shareBody(): Promise<HTMLElement> {
  const code = await encodeOm3(OB_PREFIX, exportBank());
  const link = `${shareBase()}?camera=om3#${code}`;
  return h('div', { class: 'share' },
    h('p', {}, `A link to all ${O.bank.flat().filter(Boolean).length + O.more.length} OM-3 looks (names, notes, Contrast / Sharp / Shading). Opening it loads them here. Everything is inside the link itself: nothing is stored on a server.`),
    h('div', { class: 'code-box link' }, h('input', { type: 'text', readonly: true, value: link, onfocus: (e: Event) => (e.target as HTMLInputElement).select() }),
      h('button', { onclick: () => copy(link, 'Link copied') }, 'Copy link')),
    h('p', { class: 'help' }, `${link.length} characters. ${fwNote(bankMinFw(O.bank))} For one look, use the Share button next to its name.`),
    ...recipeCodes());
}
/** v0.28: the recipe codes (as the camera writes them into photos), one per film, to post anywhere. */
function recipeCodes(only?: Look): HTMLElement[] {
  const lines = O.bank.flat().map((l, i) => (l && (!only || l === only) ? recipeText(l, i + 1) : null)).filter((x): x is string => !!x);
  if (!lines.length) return [];
  const text = lines.join('\n');
  const box = lines.length === 1
    ? h('input', { type: 'text', readonly: true, value: text, onfocus: (e: Event) => (e.target as HTMLInputElement).select() })
    : h('textarea', { readonly: true, rows: Math.min(8, lines.length), onfocus: (e: Event) => (e.target as HTMLTextAreaElement).select() }, text);
  return [
    h('h4', { class: 'share-sub' }, lines.length === 1 ? 'Recipe code' : 'Recipe codes'),
    h('p', { class: 'help' }, `The short code the camera writes into each photo, ${lines.length === 1 ? 'for this film' : 'one line per film'}: post it anywhere. Paste it into LookLab (Open…) to get the film back, with every camera setting (not the notes).`),
    h('div', { class: 'code-box link' }, box, h('button', { onclick: () => copy(text, lines.length === 1 ? 'Code copied' : 'Codes copied') }, lines.length === 1 ? 'Copy code' : 'Copy all')),
  ];
}

async function om3ShareProfile(l: Look) {
  const code = await encodeOm3(OP_PREFIX, exportLook(l));
  const link = `${shareBase()}?camera=om3#${code}`;
  modal(`Share "${l.name}"`, h('div', { class: 'share' },
    h('p', {}, 'A link to this OM-3 look, with everything in it (including Contrast, Sharp and Shading):'),
    fwNote(minFw(l)) ? h('p', { class: 'help' }, fwNote(minFw(l))) : null,
    h('div', { class: 'code-box link' }, h('input', { type: 'text', readonly: true, value: link, onfocus: (e: Event) => (e.target as HTMLInputElement).select() }),
      h('button', { onclick: () => copy(link, 'Link copied') }, 'Copy link')),
    ...recipeCodes(l),
    h('div', { class: 'ex-row' },
      h('div', {}, h('b', {}, 'Look file (.json)'), h('p', { class: 'help' }, 'This look with everything in it, including its RGB curves and colour mix. Open… it here later (it is added to your list) or send it to someone.')),
      h('button', { onclick: () => download(`${rrName(l.name)}.om3look.json`, JSON.stringify(exportLook(l), null, 1), 'application/json') }, 'Download')),
    h('div', { class: 'ex-row' },
      h('div', {}, h('b', {}, 'RapidRAW preset'), h('p', { class: 'help' }, 'This look as a .rrpreset for RapidRAW (Presets › Import), for ORF files. An approximation of the camera look.')),
      h('button', { onclick: () => download(`${rrName(l.name)}.rrpreset`, rrpreset(bankPack([l]), 0), 'application/json') }, 'Download')),
    h('div', { class: 'ex-row' },
      h('div', {}, h('b', {}, 'Lightroom preset (.xmp)'), h('p', { class: 'help' }, 'The closest match to the camera: this look as a preset for Lightroom or Camera Raw, made for OM-3 raw files (other cameras\' work too, less exactly). Its colours and tone are in a profile the preset selects. The preset adds the white balance, sharpening, grain, vignetting and Clarity. Unzip and read the README first: it says what to delete before you import. Leaves your sliders free.')),
      h('button', { onclick: async () => download(`${rrName(l.name)}-lightroom.zip`, lightroomZip(await lightroomFiles(l, rrName(l.name))), 'application/zip') }, 'Download')),
    h('div', { class: 'ex-row' },
      h('div', {}, h('b', {}, 'Capture One style (.costyle)'), h('p', { class: 'help' }, 'This look for Capture One (Styles › Import), for raw files: curves, split toning as Color Balance, grain. The per-colour changes can\'t be written (the Color Editor\'s format isn\'t published). An approximation.')),
      h('button', { onclick: () => download(`${rrName(l.name)}.costyle`, c1Style(l), 'application/xml') }, 'Download'))));
}
const bankPack = (looks: Look[]): Pack => ({ schema: PACK_SCHEMA, name: O.name, looks, slots: {} });

function om3InstallDialog() {
  const link = (href: string, text: string) => h('a', { href, target: '_blank', rel: 'noopener' }, text);
  const code = (t: string) => h('code', {}, t);
  const step = (title: string, ...body: (Node | string | null)[]) => h('li', { class: 'step' }, h('b', {}, title), h('div', { class: 'step-body' }, ...body));
  const exportBtn = h('button', { onclick: () => { dlg.close(); om3ExportDialog(); } }, 'Open Export');
  const body = h('div', { class: 'install' },
    h('p', { class: 'warn' }, '⚠️ Unofficial, experimental firmware. Flashing can brick your camera; you do this at your own risk. The restore files return the camera to stock.'),
    h('ol', { class: 'steps' },
      step('Check your camera',
        h('p', {}, 'OM SYSTEM ', h('b', {}, 'OM-3'), ' on firmware ', h('b', {}, '1.1'), ' (Setup › Firmware), a charged battery and an SD card formatted in the camera.')),
      step('Download Caduceus for OM-3',
        h('p', {}, 'Open the ', link(`${OM3_GH}/releases/latest`, 'latest release'), ', download ', code('caduceus-om3-vX-install.zip'), ' (under Assets) and unzip it. There is no firmware file to download: OM\'s licence means you build it yourself from the official firmware.')),
      step('Build',
        h('p', {}, 'Double-click the ', code('Make SD card files'), ' launcher for your computer (Mac, Windows or Linux). It gets OM\'s official firmware, applies the patch, checks every file and writes an ', code('SD card files'), ' folder: copy ', code('DCOLYMP'), ' and ', code('OM3MOD'), ' (the 20 films are in it) to the root of the card, next to ', code('DCIM'), '. Keep the ', code('Keep on your computer'), ' folder (the official firmware, to go back).')),
      step('Your own looks instead (optional)',
        h('p', {}, 'Looks can also be made on the camera itself (Film page). To use the ones here instead of the 20 standard films:'),
        h('ol', { class: 'substeps' },
          h('li', {}, 'Edit, then ', h('b', {}, 'Export'), ' › Save to the SD card (or download the card folder zip). It writes ', code('LOOKS.BIN'), ', ', code('NAMES.BIN'), ' and ', code('CURVES.BIN'), ' into ', code('OM3MOD'), ': keep the three together.'),
          h('li', {}, 'Put the card back and half-press once.'),
          h('li', {}, 'The camera keeps its films and your changes in its own memory. It takes a card\'s films only when they differ from its own (up to v0.41-beta6: only a set it never had). Films that are the same in both keep the changes you made on the camera.'),
          h('li', {}, 'Still on v0.28 or older: to keep looks made on the camera, first ', h('b', {}, 'Open…'), ' the card\'s ', code('OM3MOD/LOOKS.BIN'), ' here (', code('PROFILES.BIN'), ' before v0.19).')),
        exportBtn),
      step('Flash',
        h('p', {}, 'Put the card in the camera, hold ', h('b', {}, 'OK'), ' and switch on. Wait for the update to finish (blinking LED) and don\'t switch off meanwhile. Then delete ', code('DCOLYMP/E1479999.BIN'), ' from the card.')),
      step('Shoot',
        h('p', {}, 'Picture Mode: after COLOR 1–4 the list shows ', h('b', {}, 'FILM 1–20'), ', in the order you set here. Pick one, then adjust its settings in the rows beside it; changes are saved into that film.')))
  );
  const dlg = modal('Install Caduceus for OM-3', body, [
    h('a', { class: 'btn', href: `${OM3_GH}/blob/main/docs/INSTALL.md`, target: '_blank', rel: 'noopener' }, 'Full guide on GitHub'),
    h('a', { class: 'btn primary', href: `${OM3_GH}/releases/latest`, target: '_blank', rel: 'noopener' }, 'Latest release'),
  ]);
}

type DirHandle = { name: string; getDirectoryHandle(n: string, o?: { create?: boolean }): Promise<DirHandle>; getFileHandle(n: string, o?: { create?: boolean }): Promise<{ createWritable(): Promise<{ write(d: BlobPart): Promise<void>; close(): Promise<void> }> }>; values(): AsyncIterable<{ name: string }>; removeEntry?(n: string): Promise<void> };
async function om3ToCard(files: { name: string; data: Uint8Array }[]) {
  const pick = (window as unknown as { showDirectoryPicker?: (o?: object) => Promise<DirHandle> }).showDirectoryPicker;
  if (!pick) { toast('This browser can\'t write to a folder: use the card folder zip instead.', 'err'); return; }
  let dir: DirHandle;
  try { dir = await pick({ mode: 'readwrite', id: 'om3card' }); } catch { return; }
  try {
    let om3 = dir;
    if (dir.name.toUpperCase() !== 'OM3MOD') om3 = await dir.getDirectoryHandle('OM3MOD', { create: true });
    for (const f of files) {
      const parts = f.name.split('/');   // Film Rolls: FILMROLL/ROLLART.BIN
      let d = om3;
      for (const sub of parts.slice(0, -1)) d = await d.getDirectoryHandle(sub, { create: true });
      const w = await (await d.getFileHandle(parts[parts.length - 1], { create: true })).createWritable();
      await w.write(f.data as BlobPart); await w.close();
    }
    // FILMS.BIN holds the films' card files now: take the separate ones off the card (the camera would read FILMS.BIN's first)
    const gone: string[] = [];
    if (files.some((f) => f.name === FILMS_BIN) && om3.removeEntry) {
      const held = new Set(FILMS_PARTS), here: string[] = [];
      for await (const e of om3.values()) if (held.has(e.name.toUpperCase())) here.push(e.name);
      for (const n of here) { try { await om3.removeEntry(n); gone.push(n); } catch { /* left on the card: FILMS.BIN wins anyway */ } }
    }
    // owner 2026-12-04: "it doesnt give me a prompt or popup or anything letting me know that the films have been added":
    // a window on top of Export says what was saved (the films by number and name, the files, the folder)
    const folder = dir.name === om3.name ? dir.name : `${dir.name}/OM3MOD`;
    const withFilms = files.some((f) => f.name === FILMS_BIN || f.name === 'LOOKS.BIN');
    const n = O.bank.flat().filter(Boolean).length;
    savedWindow(withFilms ? `${n} film${n === 1 ? '' : 's'} saved to the card` : 'Saved to the card', [
      h('p', {}, `Folder: ${folder}`),
      ...(withFilms ? [h('ol', { class: 'saved-films' }, ...O.bank.flat().map((l, i) => h('li', { class: l ? '' : 'empty' }, h('span', { class: 'n' }, `FILM ${i + 1}`), l ? l.name : '(empty)')))] : []),
      h('p', { class: 'help' }, `Files: ${files.map((f) => f.name).join(', ')}${gone.length ? ` (and took ${gone.join(', ')} off the card: they are in ${FILMS_BIN} now)` : ''}.`),
      ...(withFilms && O.more.length ? [h('p', { class: 'help' }, `Your ${O.more.length} film${O.more.length === 1 ? '' : 's'} after FILM 20 stay in LookLab only.`)] : []),
      h('p', {}, 'Put the card in the camera and half-press: the films load then.'),
    ]);
    toast(`Saved ${files.map((f) => f.name).join(', ')} to ${folder}. Put the card in the camera and half-press.`);
  } catch (e) {
    savedWindow('The films were not saved', [
      h('p', {}, `The card could not be written: ${(e as Error).message}`),
      h('p', {}, 'Check that the card is in the reader and not locked, then Save to card again.')], true);
  }
}
function savedWindow(title: string, parts: HTMLElement[], bad = false) {
  const ok = h('button', { class: 'primary', onclick: () => dlg.close() }, 'OK');
  const dlg = modal(title, h('div', { class: `saved-box${bad ? ' bad' : ''}` }, ...parts), [ok]);
  ok.focus();
}

/** Export & share (owner 2026-12-02: "combine share looks and export in the same thing"): one wider window, two tabs. */
function om3ExportDialog(tab: 'export' | 'share' = 'export') {
  const probs = validateBank(O.bank);
  const fname = (O.name || 'om3-looks').replace(/[^\w.-]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 40) || 'om3-looks';
  const n = O.bank.flat().filter(Boolean).length;
  const bankJson = () => JSON.stringify(exportBank(), null, 1) + '\n';
  let fw: Fw = fwSetting();
  const looksBin = () => profilesBin(O.bank, fw);
  const fwSel = h('select', { onchange: (e: Event) => {
    fw = Number((e.target as HTMLSelectElement).value) as Fw;
    try { localStorage.setItem('caduceus.om3.fw', String(fw)); } catch { /* storage blocked */ }
    fwHueSteps(fw);
    renderEditor(); schedulePreview(); wbNote();   // v0.26: split toning shows only with the v0.26 export; v0.28 its settings
  } }, h('option', { value: '44', selected: fw === 44 }, 'v0.42 or later (even hue steps)'), h('option', { value: '43', selected: fw === 43 }, 'v0.41 – v0.41.1 (one FILMS.BIN)'), h('option', { value: '42', selected: fw === 42 }, 'v0.41-beta8 – beta9 (and each film\'s ISO)'), h('option', { value: '41', selected: fw === 41 }, 'v0.41-beta6 – beta7 (grain and radius in CURVES.BIN)'), h('option', { value: '28', selected: fw === 28 }, 'v0.28 or later'), h('option', { value: '26', selected: fw === 26 }, 'v0.26.1 – v0.27.1'), h('option', { value: '25', selected: fw === 25 }, 'v0.26 (split toning)'), h('option', { value: '24', selected: fw === 24 }, 'v0.25'), h('option', { value: '23', selected: fw === 23 }, 'v0.24.1'), h('option', { value: '22', selected: fw === 22 }, 'v0.22'), h('option', { value: '21', selected: fw === 21 }, 'v0.21'), h('option', { value: '20', selected: fw === 20 }, 'v0.20 or older'));
  const wbBig = O.bank.flat().filter((l) => l?.wb && Math.max(Math.abs(l.wb.a_b), Math.abs(l.wb.g_m)) > 5).map((l) => l!.name);
  const wbBox = h('p', { class: 'warn' });
  const v28 = O.bank.flat().filter((l) => l && v28Parts(l).length).map((l) => `${l!.name} (${v28Parts(l!).join(', ')})`);
  const wbNote = () => {
    const big = wbBig.length && fw < 26, new28 = v28.length && fw < 28;
    wbBox.hidden = !big && !new28;
    wbBox.replaceChildren(
      ...(big ? [h('b', {}, 'WB beyond ±5: '), `${wbBig.join(', ')}. Firmware v0.26 and older refuse a LOOKS.BIN with a WB shift past ±5, so this export saves it as ±5. Choose "v0.26.1 – v0.27.1" or "v0.28 or later" for the full ±7. `] : []),
      ...(new28 ? [h('b', {}, 'v0.28 settings left out: '), `${v28.join('; ')}. Older firmware refuses a LOOKS.BIN with them, so this export saves these looks without them (Blacks / Whites as ±5, split toning in whole v0.26 steps). Choose "v0.28 or later" if the camera has v0.28.`] : []));
  };
  wbNote();
  // v0.30: CURVES.BIN (the films' RGB curves and colour mix) goes with LOOKS.BIN, made from the same bytes; older firmware never reads it
  // Film Rolls (test firmware, when switched on): the canisters and roll ISOs, OM3MOD/FILMROLL/ROLLART.BIN
  const rollBad = () => shelfOf(O.bank).looks.filter((l) => rollTooBig(rollOf(l))).map((l) => l.name);
  const rollFiles = () => (rollsOn() && !rollBad().length ? [{ name: 'FILMROLL/ROLLART.BIN', data: rollartBin(O.bank) }] : []);
  const filmFiles = async () => {
    const lb = looksBin();
    return [{ name: 'LOOKS.BIN', data: lb }, { name: 'NAMES.BIN', data: await namesBin(O.bank) as Uint8Array },
      ...(fw >= 28 ? [{ name: 'CURVES.BIN', data: curvesBin(lb, O.bank, fw >= 41) }] : []),
      ...(fw >= 42 ? [{ name: 'FILMISO.BIN', data: filmIsoBin(lb, O.bank) }] : [])];
  };
  // v0.41: the four in one OM3MOD/FILMS.BIN
  const cardFiles = async () => [...(fw >= 43 ? [{ name: FILMS_BIN, data: filmsBin(await filmFiles()) }] : await filmFiles()), ...rollFiles()];
  const busy = async (b: HTMLButtonElement, f: () => Promise<void>) => { b.disabled = true; try { await f(); } catch (e) { toast((e as Error).message, 'err'); } finally { b.disabled = probs.length > 0; } };
  const looks = O.bank.flat().filter(Boolean) as Look[];
  const rrAll = () => makeZip(looks.map((l, i) => ({ name: `${String(i + 1).padStart(2, '0')}-${rrName(l.name)}.rrpreset`, data: new TextEncoder().encode(rrpreset(bankPack(looks), i)) })));
  const c1All = () => makeZip(looks.map((l, i) => ({ name: `${String(i + 1).padStart(2, '0')}-${rrName(l.name)}.costyle`, data: new TextEncoder().encode(c1Style(l)) })));
  const fmt = (p: Problem) => (p.look !== undefined ? `${at(Math.floor(p.look / PER), p.look % PER)} (${O.bank[Math.floor(p.look / PER)][p.look % PER]?.name || 'no name'}): ` : '') + p.message;
  const toCard: HTMLButtonElement = h('button', { class: 'primary', disabled: probs.length > 0, onclick: () => busy(toCard, async () => om3ToCard(await cardFiles())) }, 'Save to card…');
  const zip: HTMLButtonElement = h('button', {
    disabled: probs.length > 0, onclick: () => busy(zip, async () => {
      const files = (await cardFiles()).map((f) => ({ name: `OM3MOD/${f.name}`, data: f.data }));
      files.push({ name: `${fname}.om3.json`, data: new TextEncoder().encode(bankJson()) });
      download(`${fname}-card.zip`, makeZip(files), 'application/zip');
    }),
  }, 'Download');
  const names: HTMLButtonElement = h('button', { disabled: probs.length > 0, onclick: () => busy(names, async () => download('NAMES.BIN', await namesBin(O.bank) as Uint8Array)) }, 'NAMES.BIN');
  const bad = rollBad();
  const rollCard: HTMLButtonElement = h('button', { disabled: bad.length > 0, onclick: () => busy(rollCard, async () => om3ToCard(rollFiles())) }, 'Save to card…');
  const rollRow = h('div', { class: 'ex-row ex-sub', hidden: !rollsOn() },
    h('div', {}, h('b', {}, 'Film Rolls canisters (ROLLART.BIN)'), h('p', { class: 'help' }, 'Each film\'s canister and roll ISO, in the camera\'s order. Save to the SD card (below) writes it too while Film Rolls is on; this button writes only it, to OM3MOD/FILMROLL/ROLLART.BIN, and leaves the films on the card alone.'),
      bad.length ? h('p', { class: 'warn' }, h('b', {}, 'Too detailed for the camera: '), `${bad.join(', ')}. Change the name on the canister first.`) : null),
    h('div', { class: 'ex-btns' }, rollCard, h('button', { disabled: bad.length > 0, onclick: () => download('ROLLART.BIN', rollartBin(O.bank)) }, 'ROLLART.BIN')));
  const lrProfiles: HTMLButtonElement = h('button', { disabled: !looks.length, onclick: async () => {
    lrProfiles.disabled = true;
    try {
      const files = [];
      for (const [i, l] of looks.entries()) files.push(...await lightroomFiles(l, `${String(i + 1).padStart(2, '0')}-${rrName(l.name)}`, `Caduceus · ${O.name}`));
      download(`${fname}-lightroom.zip`, lightroomZip(files), 'application/zip');
    } catch (e) { toast((e as Error).message, 'err'); } finally { lrProfiles.disabled = false; }
  } }, `All ${looks.length} (.zip)`);
  const exp = h('div', { class: 'export' },
    probs.length
      ? h('div', { class: 'problems-box' }, h('b', {}, `${probs.length} problem(s) to fix first:`), h('ul', { class: 'problems' }, ...probs.slice(0, 12).map((p) => h('li', {}, fmt(p)))))
      : h('p', { class: 'ok' }, `✓ ${n} looks pass the camera's checks (Caduceus for OM-3 v0.19 or later; NR, Glow / Clarity and Art Effects need v0.20, Grain and lens correction v0.21, Sharp v0.22, split toning v0.26, Halation, Tone Balance, the WB mode and Blacks / Whites past ±5 v0.28; the export leaves out what the chosen firmware can't take; on v0.17–v0.18 use the PROFILES.BIN file below).`),
    h('div', { class: 'ex-row' },
      h('div', {}, h('b', {}, 'Firmware on the camera'), h('p', { class: 'help' }, 'v0.42 changes how far each colour turns a Hue step: the preview follows the firmware you pick here, and so do the film sims\' Hue numbers when you add one or Reset look (looks already in your list keep their numbers). v0.41 reads the films\' card files from one OM3MOD/FILMS.BIN (and Film ISO\'s code is CODE.BIN); v0.41-beta8 adds FILMISO.BIN (each film\'s ISO; the camera needs that release\'s ISOLOCK.BIN in OM3MOD too); v0.41-beta6 Film Grain, Grain Size and Halation Radius in CURVES.BIN; v0.28 adds Halation, Tone Balance, the film\'s WB mode, split toning in half steps and Blacks / Whites to ±7; v0.26 split toning; v0.22 adds Sharp, v0.21 Grain and the lens vignette correction choice to LOOKS.BIN. Older firmware would reject a file with the newer settings, so they are left out for it: for v0.21 the look\'s sharpness goes to the camera\'s Sharpness setting instead (−2 to +2, softer values as −2); for v0.20 and older there is no grain either and every look keeps the camera\'s correction.')),
      fwSel),
    wbBox,
    h('div', { class: 'ex-row' },
      h('div', {}, h('b', {}, 'Film Rolls (test firmware)'), h('p', { class: 'help' }, 'Only for a card with the Film Rolls files (OM3MOD/FILMROLL/). On: each film gets a Film Roll section at the bottom, for the name, ISO and colour of its canister on the camera. Off: LookLab leaves Film Rolls out.')),
      (() => {
        const seg = h('div', { class: 'seg', role: 'radiogroup', 'aria-label': 'Film Rolls' });
        const draw = () => seg.replaceChildren(...([['0', 'Off'], ['1', 'On']] as const).map(([v, t]) => {
          const on = (v === '1') === rollsOn();
          return h('button', { role: 'radio', 'aria-checked': String(on), class: on ? 'on' : '', onclick: () => { setRollsOn(v === '1'); draw(); rollRow.hidden = !rollsOn(); } }, t);
        }));
        draw();
        return seg;
      })()),
    rollRow,
    h('div', { class: 'ex-row' },
      h('div', {}, h('b', {}, 'Save to the SD card'), h('p', { class: 'help' }, 'Pick the card (or its OM3MOD folder): writes OM3MOD/LOOKS.BIN and NAMES.BIN, and for v0.28 or later CURVES.BIN (from v0.30 the camera reads each film\'s RGB curves and colour mix from it; from v0.41-beta6 also its Film Grain, Grain Size and Halation Radius), and for v0.41-beta8 or later FILMISO.BIN (each film\'s ISO). For v0.41 or later all of them go in one OM3MOD/FILMS.BIN, and the separate files are taken off the card. Up to v0.28 this replaces the looks on the card, including ones made on the camera: Open… the card\'s LOOKS.BIN first to keep those. From v0.29 the camera keeps its own films and changes in its memory and takes these films only when they differ from its own (up to v0.41-beta6: only a set it never had). Chrome / Edge.')),
      toCard),
    h('div', { class: 'ex-row' },
      h('div', {}, h('b', {}, 'Card folder (.zip)'), h('p', { class: 'help' }, 'OM3MOD/LOOKS.BIN, OM3MOD/NAMES.BIN, OM3MOD/CURVES.BIN (v0.28 or later), OM3MOD/FILMISO.BIN (v0.41-beta8 or later), or for v0.41 or later all of them in OM3MOD/FILMS.BIN, and the looks file. Unzip at the card root (never into DCOLYMP/).')),
      zip),
    h('div', { class: 'ex-row' },
      h('div', {}, h('b', {}, 'Single files'), h('p', { class: 'help' }, 'LOOKS.BIN: the 20 looks. NAMES.BIN: their names as the camera shows them under the wheel ("Empty" for unused numbers). CURVES.BIN (v0.30): each film\'s RGB curves and colour mix, made for this LOOKS.BIN: save them together. FILMISO.BIN (v0.41-beta8): each film\'s ISO, made for this LOOKS.BIN too. FILMS.BIN (v0.41): all of these in one file. To bring a card\'s films back here with their curves, mix and ISOs, Open… its FILMS.BIN, or its LOOKS.BIN with CURVES.BIN and FILMISO.BIN together. All go in OM3MOD/. Still on firmware v0.17–v0.18? It reads the same looks as PROFILES.BIN.')),
      h('div', { class: 'ex-btns' },
        h('button', { disabled: probs.length > 0, onclick: () => download('LOOKS.BIN', looksBin()) }, 'LOOKS.BIN'),
        h('button', { disabled: probs.length > 0 || fw < 28, title: 'Firmware v0.30: the films\' RGB curves and colour mix, for the LOOKS.BIN above', onclick: () => download('CURVES.BIN', curvesBin(looksBin(), O.bank, fw >= 41)) }, 'CURVES.BIN'),
        h('button', { disabled: probs.length > 0 || fw < 42, title: 'Firmware v0.41-beta8: each film\'s ISO, for the LOOKS.BIN above', onclick: () => download('FILMISO.BIN', filmIsoBin(looksBin(), O.bank)) }, 'FILMISO.BIN'),
        h('button', { disabled: probs.length > 0 || fw < 43, title: 'Firmware v0.41: the four files above in one', onclick: () => filmFiles().then((f) => download(FILMS_BIN, filmsBin(f)), (e) => toast((e as Error).message, 'err')) }, 'FILMS.BIN'),
        h('button', { disabled: probs.length > 0, title: 'For firmware v0.17–v0.18', onclick: () => download('PROFILES.BIN', profilesBin(O.bank, 20)) }, 'PROFILES.BIN'),
        names)),
    h('div', { class: 'ex-row' },
      h('div', {}, h('b', {}, 'Looks file (.json)'), h('p', { class: 'help' }, 'Everything, including notes. Open it here later or send it to someone.')),
      h('button', { onclick: () => download(`${fname}.om3.json`, bankJson(), 'application/json') }, 'Download')),
    h('div', { class: 'ex-row' },
      h('div', {}, h('b', {}, 'RapidRAW presets (.rrpreset)'), h('p', { class: 'help' }, 'Every look as its own preset in a zip, for ORF files. Approximate.')),
      h('button', { disabled: !looks.length, onclick: () => download(`${fname}-rapidraw.zip`, rrAll(), 'application/zip') }, `All ${looks.length} (.zip)`)),
    h('div', { class: 'ex-row' },
      h('div', {}, h('b', {}, 'Lightroom presets (.xmp)'), h('p', { class: 'help' }, 'The closest match to the camera: every look as a preset for Lightroom or Camera Raw, made for OM-3 raw files (other cameras\' work too, less exactly). Each preset selects the look\'s profile and adds its white balance, sharpening, grain, vignetting and Clarity. Unzip and read the README first: it says what to delete before you import.')),
      lrProfiles),
    h('div', { class: 'ex-row' },
      h('div', {}, h('b', {}, 'Capture One styles (.costyle)'), h('p', { class: 'help' }, 'Every look as a Capture One style in a zip (unzip, then Styles › Import), for raw files. Without the per-colour changes. Approximate.')),
      h('button', { disabled: !looks.length, onclick: () => download(`${fname}-captureone.zip`, c1All(), 'application/zip') }, `All ${looks.length} (.zip)`)),
    h('p', { class: 'help' }, 'The camera checks every file and ignores one that fails. A new LOOKS.BIN keeps the camera on its current setting until you pick a film. From v0.29 the card brings in only the films (LOOKS.BIN, with CURVES.BIN from v0.30); the guide pictures and labels are built into the firmware. The camera takes a card\'s films when they differ from its own. Up to v0.41-beta6 it ignores a set it already had: change anything here to make it new.'));
  const shareBox = h('div', { class: 'share-tab' }, h('p', { class: 'help' }, 'Making the link…'));
  void shareBody().then((b) => shareBox.replaceChildren(b));
  const tabs = h('div', { class: 'exsh-tabs', role: 'tablist' });
  const show = (t: 'export' | 'share') => {
    exp.hidden = t !== 'export'; shareBox.hidden = t !== 'share';
    tabs.replaceChildren(...([['export', 'Export'], ['share', 'Share']] as const).map(([id, text]) =>
      h('button', { type: 'button', role: 'tab', class: id === t ? 'on' : '', 'aria-selected': String(id === t), onclick: () => show(id) }, text)));
  };
  show(tab);
  modal('Export & share', h('div', { class: 'exsh' }, tabs, exp, shareBox));
}

// ---------------------------------------------------------------- start
async function handleHash() {
  const code = decodeURIComponent(location.hash.slice(1));
  if (!code) return;
  history.replaceState(null, '', location.pathname + location.search);
  importCodeMsg = (m) => toast(`Link: ${m}`, 'err');
  await om3ImportCode(code, true);
  importCodeMsg = (m) => toast(m, 'err');
}

shell();
renderAll();
if (libNotice) toast(libNotice);
undoUi();
handleHash();
window.addEventListener('hashchange', handleHash);
