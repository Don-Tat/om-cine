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

    def boot(d, i, cin, tokens, extra=(), more_env=None, watch=None):
        env = {**os.environ, 'OM_EMU_MODEL': 'E147', 'OM_WORKER_ENTRY': workers, 'CFLUSH_ANY': '1', 'NV_FILE': str(d / 'nv.bin'),
               'DUMPMEM': ','.join(f'{x:x}:{n:x}' for x, n in list(ranges) + list(extra)), 'DUMPOUT': str(d / f'mem{i}.bin'),
               **(more_env or {})}
        if watch:
            env['WATCH'] = ','.join(f'{a:x}' for a in watch)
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

    if 'cr_sdr' in vsyms:
        @test('crop-saved-set-again-after-the-load')
        def _(d):
            # crop built-in (#204): XPan picked and saved; the next start runs without our code until the load (the
            # crops' start-up tables flashed: no AF init error), then crop.s cr_sdr, told by cr_sdl (set by
            # CADUCEUS.BIN's word table only) that it came from the card, sets Image Aspect again once (the base,
            # then XPan; its decision 3 at Image Aspect 6), and the AF module holds the base (16:9, 3)
            card(d / 'c0.omsd', full_files(f41))
            pick = 'ok down down right right' + ' main+1 wait' * 6       # (emu_test.py PICK_ASPECT(6))
            rc, c1, lines, _ = boot(d, 1, d / 'c0.omsd', f's1 {WAITS} {pick} s1 wait wait expect:mem:629209c2=06 poweroff')
            e = [] if rc == 0 else [f'start 1 (XPan picked): exit {rc} (boot1.log)']
            sdn, sdw, sda, sdl, afn = (f"{vsyms[k]:x}" for k in ('cr_sdn', 'cr_sdw', 'cr_sda', 'cr_sdl', 'cr_afn'))
            rc, _, lines, _ = boot(d, 2, c1, f'wait wait expect:mem:629209c2=06 s1 {WAITS} '
                                   f'menu wait wait menu wait wait expect:mem:{sdl}=01000000 expect:mem:{sdn}=01000000 '
                                   f'expect:mem:{sdw}=03 expect:mem:{sda}=06 expect:mem:a33f2cb0=03 '
                                   f'expect:mem:629209c2=06 s1 wait wait expect:mem:{sdn}=01000000 poweroff')
            if rc:
                e.append(f'start 2 (XPan saved): exit {rc} (boot2.log)')
            log = (d / 'boot2.log').read_text(errors='replace')
            if 'AF_N' in log or '0xf804001' in log:
                e.append('start 2: the AF init error (boot2.log)')
            return e

    if 'cr_sdr' in vsyms:
        def no_code(name, files, waits=f'{WAITS} {WAITS}'):
            @test(name)
            def _(d):
                # crop built-in review (#204, owner 2026-12-19): XPan saved, then a start whose card code puts no
                # hooks in (loader.s sl_crx): the stock firmware does not know the crops, so Image Aspect goes to 4:3
                card(d / 'c0.omsd', full_files(f41))
                pick = 'ok down down right right' + ' main+1 wait' * 6
                rc, c1, _, _ = boot(d, 1, d / 'c0.omsd', f's1 {WAITS} {pick} s1 wait wait expect:mem:629209c2=06 poweroff')
                e = [] if rc == 0 else [f'start 1 (XPan picked): exit {rc} (boot1.log)']
                c2 = d / 'c2.omsd'
                card(c2, files)
                rc, _, lines, _ = boot(d, 2, c2, f'wait wait expect:mem:629209c2=06 s1 {waits} '
                                       f'expect:mem:629209c2=01 poweroff')
                if rc:
                    e.append(f'start 2: exit {rc}, Image Aspect not 4:3 (boot2.log)')
                return e
        # (a load without SDFULL.BIN keeps its task as a memory test and never comes back to the loader: not covered;
        # the guides say to set a stock ratio before taking SDFULL.BIN off)
        no_code('crop-saved-no-caduceus-bin-goes-to-4-3', {'CORE.BIN': core, 'DEBUG.TXT': debug})
        no_code('crop-saved-no-card-files-goes-to-4-3', {'DEBUG.TXT': debug}, ' '.join(['wait'] * 60))

    if bj.get('crop_start_code'):
        @test('crop-start-live-view-ratio-before-and-after-the-load')
        def _(d):
            # 2026-12-20 (camera, cb13 SD: live view stretched at a start with XPan saved): the stock start lays live
            # view out before the card code is in. The flashed image's three w : h switches give XPan 65 : 24 and
            # 21:9 21 : 9 for ids 6 / 7 already (crop.py SD_START_CODE: the stock cases' immediates, no code of ours),
            # the other ids as the stock; after the load the same answers come from the card code's stubs, and the
            # cases hold the stock bytes again. Called directly: the switch of each, id in d0 (1:1 is 6 : 6 in the stock).
            card(d / 'c0.omsd', full_files(f41))
            want = {1: (4, 3), 2: (3, 2), 3: (16, 9), 4: (6, 6), 5: (5, 4), 6: (65, 24), 7: (21, 9), 8: (7, 5), 9: (3, 4)}
            fns = (('ratioToConvertSize', 0x60c0d30b, 0x60c0d362, {'a1': 'B'}, 'B'),
                   ('getOutputAspect', 0x60c14b3f, 0x60c14b97, {}, 'SP+12'),
                   ('histogram', 0x60bf2cd2, 0x60bf2d2d, {}, 'SP+24'))
            spec = [dict(name=f'{fn} {i}', pc=pc, stop=[stop], regs={'d0': i, **regs}, mem=[[rd, 'ee' * 8]], read=[[rd, 8]],
                         max=200) for fn, pc, stop, regs, rd in fns for i in want]
            (d / 'ncall.json').write_text(json.dumps(spec))
            code = [(int(x, 16), nb) for x, nb in bj['crop_start_code']]
            before = ' '.join(f'expect:mem:{x:x}={nb}' for x, nb in code)
            after = ' '.join(f'expect:mem:{x:x}={v41[x - BASE:x - BASE + len(nb) // 2].hex()}' for x, nb in code)
            rc, _, lines, mem = boot(d, 1, d / 'c0.omsd', f'wait wait {before} ncall s1 {WAITS} {after} ncall poweroff',
                                     more_env={'NCALL': str(d / 'ncall.json'), 'NOUT': str(d / 'nout.txt'), 'NAPPEND': '1'})
            e = [] if rc == 0 else [f'exit {rc}: the cases\' bytes before / after the load (boot1.log)']
            if not lines or 'hooks in' not in lines[0]:
                e.append(f'SDLOAD.TXT: {lines}')
            recs2 = [json.loads(l) for l in (d / 'nout.txt').read_text().splitlines()] if (d / 'nout.txt').exists() else []
            if len(recs2) != 2:
                return e + [f'{len(recs2)} direct-call records, not 2 (boot1.log)']
            for when, rec in zip(('before the load', 'after the load'), recs2):
                for o_ in rec['out']:
                    fn, i = o_['name'].split()
                    got = struct.unpack('<II', bytes.fromhex(o_['mem'][0])) if not o_['mem'][0].startswith('ERR') else None
                    if got != want[int(i)]:
                        e.append(f'{when}: {fn} id {i} gave {got}, not {want[int(i)]}')
            return e + compare(mem, True, True, vars_ok=True)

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

    @test('hooks-wait-for-a-page-being-drawn')
    def _(d):                                   # #216: OK pressed right after power-on restarted the camera (camera)
        # The GUI task stops in the middle of a page's drawing (its stack 1612 bytes deep, 704 in its main loop): OK
        # 190 ms after the half-press's release has it there when the hooks are due.
        card(d / 'c0.omsd', full_files(f41))
        rc, _, lines, mem = boot(d, 1, d / 'c0.omsd',
                                 'wait kd:s1 ms:150 ku:s1 ms:190 kd:ok ms:30 ku:ok ms:3500 wait')
        e = [] if rc == 0 else [f'exit {rc} (boot1.log)']
        if not lines or len(lines) != 1 or not one(lines[0], 'ms for the GUI (stack ', 'hooks in (locked '):
            e.append(f'SDLOAD.TXT: {lines}')
        return e + [x for x in compare(mem, True, True, vars_ok=True) if x.startswith('record') and
                    not x.startswith(('record 0x6031e920', 'record 0x60a8f100'))]

    def early(d, tokens, extra=(), watch=None):
        # Boot 1 puts the films in the camera's memory. Boot 2 releases the half-press and presses OK before the hooks go in.
        looks = REPO / 'releases/v0.41-beta/LOOKS.BIN'
        card(d / 'c0.omsd', {**full_files(f41), 'LOOKS.BIN': looks.read_bytes(),
                             **{n: (v / n).read_bytes() for n in ('GUIDES.BIN', 'LABELS.BIN', 'TONES.BIN')}})
        rc, c1, _, _ = boot(d, 1, d / 'c0.omsd', 's1 wait wait wait wait s1 wait wait s1 wait wait poweroff')
        rc2, _, _, mem = boot(d, 2, c1, 'wait kd:s1 ms:150 ku:s1 ms:2 kd:ok ms:30 ku:ok ' + tokens, extra=extra, watch=watch)
        hits = json.loads((d / 'boot2.json').read_text())['hits'] if (d / 'boot2.json').exists() else []
        return [] if rc == rc2 == 0 else [f'exit {rc}, {rc2}'], mem, hits

    @test('a-menu-open-before-the-hooks-is-opened-again')
    def _(d):                                   # #216, camera 2026-12-19: the camera's own Picture Mode until a half-press
        # Picture Mode opened before the hooks go in is opened again after them, which loads the films (STATE not 0) with
        # no key pressed. The camera sends no event by itself (om-emu does): the loader posts OK's release (the
        # dispatcher's call, 0x610f6014). The page's objects are made new: the guide picture's (class 0x6135993c, id 967)
        # in our place, x 163 (build.py). No other panel shows in between: the only one asked for
        # (ShowPanelEx, 0x61296e8e) is Picture Mode's, 500 (camera, build 19: the control panel, 467, flashed).
        # It stays open past the camera's own 8 s (build.py PM_IDLE_SITES).
        STATE, HEAP = 0x62b4dd16, (0x62b80000, 0x100000)
        e, mem, hits = early(d, 'ms:20 kd:ok ms:30 ku:ok ms:1000 ms:9000 expect:gui:ID_ST_DIRECT_PICTUREMODE_ART',
                             extra=[HEAP, (STATE, 2)], watch=(0x610f6014, 0x61296e8e))
        late = [h for h in hits if h['step'].startswith('ms:1000')]
        ups = [h for h in late if h['pc'] == '610f6014' and h['d0'] == 0x900d]
        panels = [h['d0'] for h in late if h['pc'] == '61296e8e']
        if len(ups) != 1:
            e.append(f'{len(ups)} wake-up events after the hooks, not 1')
        if panels != [500]:
            e.append(f'panels shown after the hooks: {panels}, not Picture Mode (500) once')
        if mem[-2:] in (b'', b'\0\0'):
            e.append("the films are not loaded: still the camera's own page")
        heap = mem[-2 - HEAP[1]:-2]
        xs = [struct.unpack_from('<H', heap, i + 8)[0] for i in range(0, len(heap) - 16, 4)
              if heap[i:i + 4] == b'\x3c\x99\x35\x61' and struct.unpack_from('<H', heap, i + 6)[0] == 967]
        if 163 not in xs:                      # x 360 may still be in freed memory: the old panel's
            e.append(f"the guide picture's objects at x {xs}: the camera's own screen was kept")
        return e

    @test('a-control-panel-open-before-the-hooks-has-our-colors')
    def _(d):                                   # #216, camera 2026-12-19: the Mix wheel with no blue and no tints
        # The camera sends the curve pages' palette (0x614a5fe0) when the control panel opens, before our colors are in
        # it: the first curve page sends entries 29..36 itself (GPISetPalette, 0x610f717b).
        e, _, hits = early(d, 'ms:800 kd:ok ms:30 ku:ok wait down wait', watch=(0x610f717b,))
        if not any(h['d0'] == 29 and h['d1'] == 8 and int(h['a1'], 16) == 0x614a5fe0 + 4 * 29 for h in hits):
            e.append(f"our colors were not sent: {[(h['d0'], h['d1']) for h in hits]}")
        return e

    @test('a-full-sd-log-starts-again')
    def _(d):                                   # #216: the camera's "w" does not cut a file: every start was "start 1"
        card(d / 'c0.omsd', {**full_files(f41), 'SDLOAD.TXT': (b'C' + b'x' * 98 + b'\n') * 63})
        rc, c1, l1, _ = boot(d, 1, d / 'c0.omsd', f's1 {WAITS}')
        rc2, _, l2, _ = boot(d, 2, c1, f's1 {WAITS}')
        l1, l2 = ([x for x in l or [] if x] for l in (l1, l2))
        e = [] if rc == rc2 == 0 else [f'exit {rc}, {rc2}']
        if len(l1) != 1 or 'start 1:' not in l1[0] or len(l2) != 2 or 'start 2:' not in l2[1]:
            e.append(f'SDLOAD.TXT: {l1} then {l2}')
        return e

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
