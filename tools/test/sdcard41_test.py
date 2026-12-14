#!/usr/bin/env python3
"""Emulator tests for v0.41 from the SD card (firmware/sdcard/v41.s, build_sd.py --v041).

usage: OM3_EMU=.../om-emu/emu python3 tools/test/sdcard41_test.py BUILD_DIR V041_BUILD_DIR [--only NAME ...]

BUILD_DIR is build_sd.py's output made with --body firmware/sdcard/v41.s --v041 V041_BUILD_DIR/main.bin;
V041_BUILD_DIR is firmware/build.py's v0.41 output (main.bin, p.elf). om-emu does not run FastEndCb, so the tests boot
main-emu.bin (the loader on the shutter handler: a half-press makes its task) with CADUCEUS-emu.BIN (the same file,
its patch list made against that image). After the run they compare memory with v0.41's own image over every block,
tail and patch record (the driver's DUMPMEM), and read OM3MOD/SDLOAD.TXT. Caches, other CPUs, start-up timing and the
memory test's 10 s checks (om-emu's clock barely moves): camera only.
"""
import argparse, os, struct, subprocess, sys, tempfile
from pathlib import Path
REPO = Path(__file__).resolve().parents[1].parent
DRIVER = REPO / 'tools/emulator/session_ed1.mjs'
BASE = 0x60021020
WAITS = ' '.join(['wait'] * 8)


def node(*a, env=None):
    return subprocess.run(['node', *map(str, a)], env=env, capture_output=True, text=True, timeout=900)


def wordsum(b):
    return sum(struct.unpack(f'<{len(b) // 4}I', b)) & 0xffffffff


def parse41(f):
    """CADUCEUS.BIN -> (blocks [(addr, len, sum)], records [(addr, kind, new, expected)], patch list offset)"""
    nb, spo, spl = struct.unpack_from('<I', f, 12)[0], *struct.unpack_from('<II', f, 16)
    blocks = [struct.unpack_from('<III', f, 64 + 16 * i) for i in range(nb)]
    recs, p = [], spo
    while True:
        a, n, k, _ = struct.unpack_from('<IHBB', f, p)
        if a == 0:
            break
        new = f[p + 8:p + 8 + n]
        exp = f[p + 8 + n:p + 8 + 2 * n] if k == 3 else None
        recs.append((a, k, new, exp, p))
        p += (8 + n * (2 if k == 3 else 1) + 3) & ~3
    return blocks, recs, spo, spl


def fixsum(f):
    """the patch list's sum again, after a change"""
    f = bytearray(f)
    spo, spl = struct.unpack_from('<II', f, 16)
    struct.pack_into('<I', f, 24, wordsum(bytes(f[spo:spo + spl])))
    return bytes(f)


def syms(tc, elf):
    out = subprocess.run([Path(tc) / 'binutils/nm-new', elf], capture_output=True, text=True, check=True).stdout
    return {l.split()[2]: int(l.split()[0], 16) for l in out.splitlines() if len(l.split()) == 3}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('build')
    ap.add_argument('v041')
    ap.add_argument('--only', nargs='*')
    a = ap.parse_args()
    emu = os.environ.get('OM3_EMU') or sys.exit('OM3_EMU: the om-emu emu folder')
    tc = os.environ.get('OM3_TOOLCHAIN') or sys.exit('OM3_TOOLCHAIN: the binutils build folder')
    b, v = Path(a.build).resolve(), Path(a.v041).resolve()
    import json
    bj = json.loads((b / 'build.json').read_text())
    se = {k: int(x, 16) for k, x in bj['loader_emu'].items()}
    f41 = (b / 'CADUCEUS-emu.BIN').read_bytes()
    core = (b / 'CORE.BIN').read_bytes()
    full = (b / 'SDFULL.BIN').read_bytes()
    img = (b / 'main-emu.bin').read_bytes()
    v41 = (v / 'main.bin').read_bytes()
    debug = (REPO / 'debug-log/DEBUG.TXT').read_bytes() if (REPO / 'debug-log/DEBUG.TXT').is_file() else (REPO / 'releases/v0.41/DEBUG.TXT').read_bytes()
    lg_wk = syms(tc, v / 'p.elf')['lg_wk']
    blocks, recs, spo, spl = parse41(f41)
    left_out = {int(a, 16): n for a, n in bj.get('caduceus_bin', {}).get('skipped', [])}   # (diagnostic builds)
    ranges = [(x, n) for x, n, _ in blocks] + [(r[0], len(r[2])) for r in recs]
    workers = f"{se['sl_task']:x},{lg_wk:x}"

    def card(path, files):
        for args in (('new', path), ('mkdir', path, 'OM3MOD')):
            node(f'{emu}/bin/card.mjs', *args).check_returncode()
        for name, data in files.items():
            t = path.parent / f'put-{name}'
            t.write_bytes(data)
            node(f'{emu}/bin/card.mjs', 'put', path, t, f'OM3MOD/{name}').check_returncode()

    def boot(d, i, cin, tokens, extra=()):
        env = {**os.environ, 'OM_EMU_MODEL': 'E147', 'OM_WORKER_ENTRY': workers, 'CFLUSH_ANY': '1', 'NV_FILE': str(d / 'nv.bin'),
               'DUMPMEM': ','.join(f'{x:x}:{n:x}' for x, n in list(ranges) + list(extra)), 'DUMPOUT': str(d / f'mem{i}.bin')}
        out = d / f'card{i}.omsd'
        r = node(DRIVER, emu, b / 'main-emu.bin', cin, d / f'boot{i}.json', out, tokens, env=env)
        (d / f'boot{i}.log').write_text(r.stdout + r.stderr)
        g = node(f'{emu}/bin/card.mjs', 'get', out, 'OM3MOD/SDLOAD.TXT', d / f'sdload{i}.txt')
        lines = (d / f'sdload{i}.txt').read_text().splitlines() if g.returncode == 0 else None
        mem = (d / f'mem{i}.bin').read_bytes() if (d / f'mem{i}.bin').exists() else b''
        return r.returncode, out, lines, mem

    vsyms = syms(tc, v / 'p.elf')
    var_words = {x + i for x in vsyms.values() for i in range(4)}
    info = se['sl_info']

    def compare(mem, want_blocks, want_recs, vars_ok=False):
        """mem (DUMPMEM order) against v0.41 (True) or the booted image (False) -> errors. Against the booted image
        the loader's own record (sl_info, 60 bytes) is left out: the loader writes its state there. vars_ok: a byte
        of a word where a v0.41 symbol starts may differ, and up to 256 bytes of a block (v0.41's own variables and
        buffers, once its code runs)."""
        e, p = [], 0
        for k, (x, n) in enumerate(ranges):
            got = mem[p:p + n]
            p += n
            is_v41 = want_blocks if k < len(blocks) else want_recs
            exp = (v41 if is_v41 else img)[x - BASE:x - BASE + n]
            if is_v41 and k >= len(blocks):        # a left-out record's bytes: as booted (diagnostic builds)
                exp = bytearray(exp)
                for la, ln in left_out.items():
                    for i in range(max(la, x), min(la + ln, x + n)):
                        exp[i - x] = img[i - BASE]
                exp = bytes(exp)
            if got == exp:
                continue
            bad = [j for j in range(n) if j >= len(got) or got[j] != exp[j]]
            if not is_v41:
                bad = [j for j in bad if not info <= x + j < info + 60]
            if vars_ok:                        # (the body checked every block's sum before any hook went in)
                bad = [j for j in bad if x + j not in var_words]
                if k < len(blocks) and len(bad) <= 256:
                    bad = []
            if bad:
                i = bad[0]
                e.append(f"{'block' if k < len(blocks) else 'record'} {x:#x}: {got[i:i + 8].hex()} at {x + i:#x}, "
                         f"not {exp[i:i + 8].hex()} ({'v0.41' if is_v41 else 'as booted'}; {len(bad)} bytes)")
                if len(e) > 4:
                    break
        return e

    tests = {}

    def test(name):
        def f(fn):
            tests[name] = fn
            return fn
        return f

    def one(line, *words):
        return line is not None and all(w in line for w in words)

    @test('full-puts-v041-in')
    def _(d):
        card(d / 'c0.omsd', {'CORE.BIN': core, 'CADUCEUS.BIN': f41, 'SDFULL.BIN': full, 'DEBUG.TXT': debug})
        rc, c1, lines, mem = boot(d, 1, d / 'c0.omsd', f's1 {WAITS}')      # (no shutter event after the load)
        e = [] if rc == 0 else [f'boot 1: exit {rc} (boot1.log)']
        if not lines or len(lines) != 1 or not one(lines[0], '(full), start 1:', 'hooks in (locked '):
            e.append(f'SDLOAD.TXT: {lines}')
        e += compare(mem, True, True, vars_ok=True)
        # start 2: in again, then v0.41 at work (its debug log at the shutter events); its own variables change
        # from here, so only the patch records (code and tables) are compared
        rc, c2, lines, mem = boot(d, 2, c1, f's1 {WAITS} s1 wait wait s1 wait wait')
        if rc or not lines or len(lines) != 2 or not one(lines[1], '(full), start 2:', 'hooks in (locked '):
            e.append(f'second start: exit {rc}, {lines}')
        e += ['start 2: ' + x for x in compare(mem, True, True) if x.startswith('record') and
              not x.startswith(('record 0x6031e920', 'record 0x60a8f100'))]       # (.ext1 / .ext4 hold variables)
        g = node(f'{emu}/bin/card.mjs', 'get', c2, 'OM3MOD/CADLOG.TXT', d / 'cadlog2.txt')
        if g.returncode or 'Caduceus' not in (d / 'cadlog2.txt').read_text(errors='replace'):
            e.append("v0.41's debug log (CADLOG.TXT) not written after the load: v0.41's code did not run")
        return e

    @test('load-only-leaves-the-camera-stock')
    def _(d):
        card(d / 'c0.omsd', {'CORE.BIN': core, 'CADUCEUS.BIN': f41, 'DEBUG.TXT': debug})
        rc, _, lines, mem = boot(d, 1, d / 'c0.omsd', f's1 {WAITS}')
        e = [] if rc == 0 else [f'exit {rc} (boot1.log)']
        if not lines or not one(lines[0], '(load only), start 1:', 'blocks in and checked, hooks not put in'):
            e.append(f'SDLOAD.TXT: {lines}')
        return e + compare(mem, True, False)

    def refused(name, files, words, blocks_in, tokens=f's1 {WAITS}'):
        @test(name)
        def _(d):
            card(d / 'c0.omsd', files)
            rc, _, lines, mem = boot(d, 1, d / 'c0.omsd', tokens)
            e = [] if rc == 0 else [f'exit {rc} (boot1.log)']
            if words is None:
                if lines is not None:
                    e.append(f'SDLOAD.TXT written: {lines}')
                if blocks_in is False:
                    e += compare(mem, False, False)
            else:
                if not lines or not one(lines[0], *words):
                    e.append(f'SDLOAD.TXT: {lines}')
                e += compare(mem, blocks_in, False) if blocks_in is not None else \
                    [x for x in compare(mem, False, False) if not x.startswith('block')]
            return e

    k3 = [r for r in recs if r[1] == 3]
    changed = bytearray(f41)
    r = k3[len(k3) // 2]
    changed[r[4] + 8 + len(r[2])] ^= 0x01                 # one byte the camera must have: different
    flipped = bytearray(f41)
    flipped[64 + 16 * len(blocks) + 1000] ^= 0x01         # a byte of the first block
    other = bytearray(f41)
    struct.pack_into('<I', other, 8, 0x01481100)
    full_files = lambda f: {'CORE.BIN': core, 'CADUCEUS.BIN': bytes(f), 'SDFULL.BIN': full, 'DEBUG.TXT': debug}
    refused('a-different-camera-byte-writes-nothing', full_files(fixsum(changed)), ['(full)', 'not stock 1.1'], True)
    refused('a-bad-block-writes-nothing', full_files(flipped), ['(full)', "sum wrong after loading"], None)
    refused('other-firmware-file-refused', full_files(other), ['(full)', 'not a Caduceus file'], False)
    refused('no-caduceus-bin', {'CORE.BIN': core, 'SDFULL.BIN': full, 'DEBUG.TXT': debug}, ['(full)', 'no CADUCEUS.BIN'], False)

    @test('hooks-wait-for-the-shutter-button')
    def _(d):                                   # owner, 2026-12-12: a quick half-press at switch-on looped (camera)
        card(d / 'c0.omsd', full_files(f41))
        hk = next(r for r in recs if r[1] == 3 and r[0] != 0x60415216)   # a hook site the load leaves as booted
        held = img[hk[0] - BASE:hk[0] - BASE + len(hk[2])].hex()
        rc, _, lines, mem = boot(d, 1, d / 'c0.omsd',
                                 f's1:down {WAITS} expect:mem:{hk[0]:x}={held} s1:up {WAITS}')
        e = [] if rc == 0 else [f'exit {rc} (boot1.log: a hook went in while the half-press was held?)']
        if not lines or len(lines) != 1 or not one(lines[0], '(full), start 1:', 'for the shutter button to be released',
                                                   'hooks in (locked '):
            e.append(f'SDLOAD.TXT: {lines}')
        return e + compare(mem, True, True, vars_ok=True)

    @test('renamed-settings-are-found')
    def _(d):                                   # #137, camera 2026-12-13: ▲ / ◀'s Button Function pickers blank
        # The camera files its setting records (validator 0x6061912c, 1712 x 20 B) by sid & 127 at start-up (buckets
        # 0x62a84970, nodes {record, next} at 0x62a84b70), before the card's records go in. v0.41 renames three
        # (1957 -> ▲ 50, 572 -> ◀ 52, 1967 -> 571): after the load each must be found under its new sid.
        VAL, NV, VH, VN = 0x6061912c, 1712, 0x62a84970, 0x62a84b70
        sid = lambda im, k: struct.unpack_from('<H', im, VAL - BASE + 20 * k)[0]
        moved = [k for k in range(NV) if sid(img, k) & 127 != sid(v41, k) & 127]
        card(d / 'c0.omsd', full_files(f41))
        rc, _, lines, mem = boot(d, 1, d / 'c0.omsd', f's1 {WAITS}', extra=[(VH, 512 + 8 * NV)])
        e = [] if rc == 0 else [f'exit {rc} (boot1.log)']
        if not lines or len(lines) != 1 or not one(lines[0], f'settings re-filed {len(moved)})'):
            e.append(f'SDLOAD.TXT: {lines}')
        h = mem[sum(n for _, n in ranges):]
        if len(h) != 512 + 8 * NV:
            return e + [f'hash not dumped ({len(h)} bytes)']
        w = lambda a: struct.unpack_from('<I', h, a - VH)[0]
        rec_sid = lambda r: struct.unpack_from('<H', v41, r - BASE)[0]
        found, wrong = set(), []
        for b in range(128):
            n, steps = w(VH + 4 * b), 0
            while n and steps < NV + 1:
                if not VN <= n < VN + 8 * NV:
                    wrong.append(f'bucket {b}: node {n:#x}')
                    break
                s_ = rec_sid(w(n))
                found.add(s_) if s_ & 127 == b else wrong.append(f'sid {s_} filed under bucket {b}')
                n, steps = w(n + 4), steps + 1
        e += wrong[:4]
        lost = sorted({sid(v41, k) for k in moved} - found)
        if lost:
            e.append(f'not found under their sids: {lost}')
        return e

    @test('no-debug-txt-no-sd-log')
    def _(d):                                   # owner, 2026-12-12: SDLOAD.TXT only with DEBUG.TXT on the card
        card(d / 'c0.omsd', {'CORE.BIN': core, 'CADUCEUS.BIN': f41, 'SDFULL.BIN': full})
        rc, _, lines, mem = boot(d, 1, d / 'c0.omsd', f's1 {WAITS}')
        e = [] if rc == 0 else [f'exit {rc} (boot1.log)']
        if lines is not None:
            e.append(f'SDLOAD.TXT written without DEBUG.TXT: {lines}')
        return e + compare(mem, True, True, vars_ok=True)
    if bj.get('loader_ok_skip', True):         # (build.json before 2026-12-12: the OK-skip loader)
        refused('ok-held-skips-the-card', full_files(f41), None, False, f'ok:down s1 wait ok:up {WAITS}')
    else:
        @test('ok-held-still-loads')           # owner, 2026-12-12: no OK way out (the card out is)
        def _(d):
            card(d / 'c0.omsd', full_files(f41))
            rc, _, lines, mem = boot(d, 1, d / 'c0.omsd', f'ok:down s1 wait ok:up {WAITS}')
            e = [] if rc == 0 else [f'exit {rc} (boot1.log)']
            if not lines or len(lines) != 1 or 'hooks in (locked ' not in lines[0]:
                e.append(f'SDLOAD.TXT: {lines}')
            return e + compare(mem, True, True, vars_ok=True)

    names = a.only or list(tests)
    fails = 0
    root = Path(tempfile.mkdtemp(prefix='sd41-', dir=b))
    for n in names:
        d = root / n
        d.mkdir()
        errs = tests[n](d)
        print(f"{'FAIL' if errs else 'pass'} {n}" + (': ' + '; '.join(errs) if errs else ''), flush=True)
        fails += bool(errs)
    print(f'{len(names) - fails} pass, {fails} FAIL ({root})')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
