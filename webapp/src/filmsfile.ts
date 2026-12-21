// FILMS.BIN (firmware v0.41; docs/FORMATS.md "FILMS.BIN", reference card/mkfilms.py): the films' card files in
// one. 'OMFS' | u16 1 | u16 n (1..16) | n entries {name[12] NUL-padded, u32 offset, u32 size} | the parts, each from a
// 4-byte boundary. The camera reads a part as it would OM3MOD/<name>; a name the file does not hold comes from its own
// file as before.

export const FILMS_BIN = 'FILMS.BIN';
/** The card files LookLab puts in FILMS.BIN. */
export const FILMS_PARTS = ['LOOKS.BIN', 'NAMES.BIN', 'CURVES.BIN', 'FILMISO.BIN'];

/** FILMS.BIN holding `parts` in their order (name -> bytes): the same bytes as card/mkfilms.py. */
export function filmsBin(parts: { name: string; data: Uint8Array }[]): Uint8Array {
  if (parts.length < 1 || parts.length > 16) throw new Error(`FILMS.BIN holds 1 to 16 files, not ${parts.length}`);
  const head = 8 + 20 * parts.length;
  const size = parts.reduce((s, p) => s + p.data.length + ((4 - (p.data.length % 4)) % 4), head);
  const out = new Uint8Array(size), v = new DataView(out.buffer);
  out.set([0x4f, 0x4d, 0x46, 0x53]); v.setUint16(4, 1, true); v.setUint16(6, parts.length, true);
  let off = head;
  parts.forEach((p, i) => {
    if (!/^[A-Z0-9_.]{1,11}$/.test(p.name)) throw new Error(`not a card file name for FILMS.BIN: ${p.name}`);
    for (let k = 0; k < p.name.length; k++) out[8 + 20 * i + k] = p.name.charCodeAt(k);
    v.setUint32(8 + 20 * i + 12, off, true); v.setUint32(8 + 20 * i + 16, p.data.length, true);
    out.set(p.data, off);
    off += p.data.length + ((4 - (p.data.length % 4)) % 4);
  });
  return out;
}

export const isFilmsBin = (b: Uint8Array) => b.length >= 8 && String.fromCharCode(...b.subarray(0, 4)) === 'OMFS';

/** The parts of a FILMS.BIN, in the file's order. Throws on a file the camera would not read. */
export function filmsParts(b: Uint8Array): { name: string; data: Uint8Array }[] {
  const v = new DataView(b.buffer, b.byteOffset, b.byteLength);
  if (!isFilmsBin(b) || v.getUint16(4, true) !== 1) throw new Error('not a FILMS.BIN');
  const n = v.getUint16(6, true);
  if (n < 1 || n > 16 || b.length < 8 + 20 * n) throw new Error('FILMS.BIN is damaged');
  const out: { name: string; data: Uint8Array }[] = [];
  for (let i = 0; i < n; i++) {
    const e = 8 + 20 * i, raw = b.subarray(e, e + 12), end = raw.indexOf(0);
    const name = String.fromCharCode(...raw.subarray(0, end < 0 ? 12 : end));
    const off = v.getUint32(e + 12, true), size = v.getUint32(e + 16, true);
    if (off < 8 + 20 * n || off + size > b.length) throw new Error(`FILMS.BIN is damaged (${name})`);
    out.push({ name, data: b.slice(off, off + size) });
  }
  return out;
}
