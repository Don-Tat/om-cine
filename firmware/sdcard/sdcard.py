"""Caduceus from the SD card: the card files made from firmware bytes, for build_sd.py (the build) and patch.py (each
person's own computer, from their own copy of the official firmware). Pure Python 3.8+, no extra packages.

A release publishes only this project's own bytes (releases/vX/sd.json): the loader (loader.s: a 5-byte hook and two
section tails) and CORE.BIN with the first bytes of the firmware functions it checks left as zeros. The rest is made
here from the official firmware and the release's own patch.json:
  loader_main()  stock main block + the loader's runs = the SD build's flashed firmware (as the camera holds it)
  fill_core()    CORE.BIN with those function bytes copied from the stock main block, its sum again
  caduceus()     CADUCEUS.BIN: the release's main block (stock + patch.json) as blocks, tails and checked records
                 over the loader image (the records carry the camera's own bytes, so it is never published)
"""
import struct, sys
from array import array

BASE = 0x60021020
FWID = 0x01471100
END_WORDS = (0x60045e94, 0x60045e9c)   # the boot loader's section 4 and section 6 end words (each a mov imm32's)
EXT1 = (0x6031e920, 0x6031eff0)        # section-1 tail, as editor.ld (the loader's code is here)
EXT4 = (0x60a8f100, 0x60a8f7f0)        # section-4 tail (the loader's record, sl_info)
TAILS = [EXT1, EXT4, (0x607187a8, 0x60718800), (0x6081fe10, 0x60820000), (0x60adb5b0, 0x60adb800),
         (0x60f49590, 0x60f49800), (0x6164afd0, 0x6164b000), (0x617e45f0, 0x617e4800), (0x619a9670, 0x619a9800),
         (0x61aa4300, 0x61aa4800)]    # editor.ld's .ext1 .. .ext10, each to its section's loaded end
CHUNK = 4096
SDFULL_TEXT = b'Caduceus SD card build: full (hooks in). Remove this file for load only.\r\n'


def wordsum(b):
    a = array('I')
    a.frombytes(bytes(b))
    if sys.byteorder == 'big':
        a.byteswap()
    return sum(a) & 0xFFFFFFFF


def diffs(a, b, lo=0, hi=None):
    """the offsets in lo..hi where a and b differ (4 KiB pieces compared first)"""
    hi = len(a) if hi is None else hi
    out = []
    for c in range(lo, hi, CHUNK):
        e = min(c + CHUNK, hi)
        if a[c:e] != b[c:e]:
            out.extend(i for i in range(c, e) if a[i] != b[i])
    return out


def runs_of(idx, gap=1):
    rs = []
    for i in idx:
        if rs and i - rs[-1][1] <= gap:
            rs[-1][1] = i
        else:
            rs.append([i, i])
    return rs


def loader_runs(stock, cam):
    """[[address hex, bytes hex], ...]: where the loader image differs from stock (for sd.json)"""
    return [[f'{a + BASE:#x}', bytes(cam[a:b + 1]).hex()] for a, b in runs_of(diffs(stock, cam))]


def loader_main(stock, runs):
    m = bytearray(stock)
    for addr, new in runs:
        o, b = int(addr, 16) - BASE, bytes.fromhex(new)
        m[o:o + len(b)] = b
    return m


def fill_core(template, stock, ids_at, count):
    """CORE.BIN (32-byte header + body) with its function table's bytes (count x {address, 8 bytes}, at ids_at in
    the file) taken from stock, and the header's body sum (+12) made again"""
    c = bytearray(template)
    for k in range(count):
        p = ids_at + 12 * k
        fa = struct.unpack_from('<I', c, p)[0]
        assert BASE <= fa < BASE + len(stock) - 8 and not any(c[p + 4:p + 12]), hex(fa)
        c[p + 4:p + 12] = stock[fa - BASE:fa - BASE + 8]
    struct.pack_into('<I', c, 12, wordsum(bytes(c[32:])))
    return bytes(c)


def blank_core(core, ids_at, count):
    """the publishable CORE.BIN template: the function table's bytes zeroed (they are the firmware's)"""
    c = bytearray(core)
    for k in range(count):
        c[ids_at + 12 * k + 4:ids_at + 12 * k + 12] = bytes(8)
    return bytes(c)


def caduceus(stock, rel, cam, label, skip_crossing_jumps=False, fmt=1, marks=()):
    """CADUCEUS.BIN (firmware/sdcard/v41.s): the release main block rel as blocks + a patch list over cam (stock +
    the loader, as the camera has it in memory; its hook site is one more record, back to what rel has there).
    Checks that cam + the file = rel byte for byte (all but the two end words, used only by the boot).
    fmt 1 (the v0.41 SD build as camera-tested 2026-12-12): the card code writes the records byte by byte.
    fmt 2: after the records' end mark, a word table: u32 n, n x {uncached address, word}: the tails' words, then
    each record's (its first word last), each word as it is in the finished image, for one aligned store each.
    marks (fmt 2 only): (address, word) pairs stored last, after the image equals rel: words that only a start from the
    card has (crop built-in, #204: crop.s cr_sdl = 1, the card code's sign that it came from the card)."""
    o = lambda a: a - BASE
    u32 = lambda b, a: struct.unpack_from('<I', b, o(a))[0]
    blocks, skip = [], set()
    for w in END_WORDS:
        lo, hi = u32(stock, w), u32(rel, w)
        assert hi > lo and u32(cam, w) == lo, hex(w)
        blocks.append((lo, hi))
        skip.update(range(o(w), o(w) + 4))
    recs = []                                  # (address, kind, new, expected)
    for k, (lo, hi) in enumerate(TAILS):
        if k < 2:                              # .ext1 / .ext4: the loader's own, written whole
            recs.append((lo, 2, rel[o(lo):o(hi)], None))
            continue
        assert set(cam[o(lo):o(hi)]) <= {0xff}, hex(lo)
        d = diffs(cam, rel, o(lo), o(hi))
        if d:
            recs.append((lo, 2, rel[o(lo):d[-1] + 1], None))
    out = sorted([(o(lo), o(hi)) for lo, hi in blocks] + [(o(lo), o(hi)) for lo, hi in TAILS])
    d, at = [], 0
    for lo, hi in out:
        d += diffs(cam, rel, at, lo)
        at = hi
    d += diffs(cam, rel, at)
    skipped = []
    for a, b in runs_of([i for i in d if i not in skip], 4):
        new = rel[a:b + 1]
        if skip_crossing_jumps and new[0] in (0xdc, 0xdd) and len(new) >= 5 and (a + BASE) // 16 != (a + BASE + 4) // 16:
            skipped.append((a + BASE, len(new)))   # diagnostic only: a hook jump across a 16-byte cache line, left out
            continue
        recs.append((a + BASE, 3, new, cam[a:b + 1]))
    pl = bytearray()
    for a, kind, new, exp in recs:
        assert 0 < len(new) < 65536 and (exp is None) == (kind == 2)
        r = struct.pack('<IHBB', a, len(new), kind, 0) + bytes(new) + bytes(exp or b'')
        pl += r + bytes(-len(r) % 4)
    pl += bytes(8)
    sim = bytearray(cam)                       # cam + blocks + records (kind 2, then 3) = rel
    for lo, hi in blocks:
        sim[o(lo):o(hi)] = rel[o(lo):o(hi)]
    for want in (2, 3):
        for a, kind, new, exp in recs:
            if kind == want:
                assert exp is None or sim[o(a):o(a) + len(new)] == exp
                sim[o(a):o(a) + len(new)] = new
    if fmt == 2:
        words = []
        for want in (2, 3):
            for a, kind, new, exp in recs:
                if kind != want:
                    continue
                ws = list(range(o(a) & ~3, (o(a) + len(new) + 3) & ~3, 4))
                for w in (ws if kind == 2 else ws[1:] + ws[:1]):
                    words.append(struct.pack('<I', w + BASE + 0x40000000) + bytes(sim[w:w + 4]))
        pl += struct.pack('<I', len(words)) + b''.join(words)
        chk = bytearray(cam)                   # the table alone (after the blocks) gives the same image
        for lo, hi in blocks:
            chk[o(lo):o(hi)] = rel[o(lo):o(hi)]
        for w in words:
            at = struct.unpack_from('<I', w)[0] - 0x40000000 - BASE
            chk[at:at + 4] = w[4:]
        assert chk == sim
        for a, w in marks:                     # after the check: the image is rel, then these words differ
            assert a % 4 == 0 and BASE <= a < BASE + len(rel), hex(a)
            pl[-4 - 8 * len(words):-8 * len(words)] = struct.pack('<I', len(words) + 1)
            words.append(struct.pack('<II', a + 0x40000000, w))
            pl += words[-1]
    else:
        assert not marks, 'marks need fmt 2'
    left = {i for a, n in skipped for i in range(a - BASE, a - BASE + n)}
    bad = [i for i in diffs(sim, rel) if i not in skip and i not in left]
    assert not bad, [hex(i + BASE) for i in bad[:8]]
    tab = b''.join(struct.pack('<IIII', lo, hi - lo, wordsum(rel[o(lo):o(hi)]), 0) for lo, hi in blocks)
    data = b''.join(bytes(rel[o(lo):o(hi)]) for lo, hi in blocks)
    spo = 64 + len(tab) + len(data)
    total = spo + len(pl)
    hdr = struct.pack('<IIIIIIIII', 0x4b334d4f, fmt, FWID, len(blocks), spo, len(pl), wordsum(pl), total,
                      wordsum(tab)) + label.ljust(28, b'\0')[:28]
    f = hdr + tab + data + bytes(pl)
    assert len(hdr) == 64 and len(f) == total
    k3 = [r for r in recs if r[1] == 3]
    return f, dict(blocks=[f'{lo:#x}..{hi:#x}' for lo, hi in blocks], block_bytes=len(data), patch_list_bytes=len(pl),
                   tails=sum(1 for r in recs if r[1] == 2), patches=len(k3), patch_bytes=sum(len(r[2]) for r in k3),
                   skipped=[[f'{a:#x}', n] for a, n in skipped])
