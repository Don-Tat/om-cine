#!/usr/bin/env python3
"""Emulator tests for the SD-card loader (firmware/sdcard: loader.s, probe.s, build_sd.py).

usage: OM3_EMU=.../om-emu/emu python3 tools/test/sdload_test.py BUILD_DIR [--only NAME ...]

BUILD_DIR is build_sd.py's output. om-emu does not run the camera's fast start-up end (FastEndCb), so the tests boot
main-emu.bin: the same loader on the shutter handler's call (a half-press makes the task). They check the loader's
state in sl_info (expect:mem), the card file the probe body writes (OM3MOD/SDPROBE.TXT) and which files were opened.
One more test boots main.bin, the camera's image, to show it starts and runs as stock in om-emu with CORE.BIN on the
card (the hook is never reached there). Start-up timing, the hook on the camera, caches: camera only.
"""
import argparse, json, os, struct, subprocess, sys, tempfile
from pathlib import Path
REPO = Path(__file__).resolve().parents[1].parent
DRIVER = REPO / 'tools/emulator/session_ed1.mjs'
ST = dict(okheld=3, nofile=4, badhdr=5, badabi=6, badlen=7, short=9, badsum=10, back=12)


def node(*a, env=None):
    return subprocess.run(['node', *map(str, a)], env=env, capture_output=True, text=True, timeout=600)


def card(emu, path, core):
    for args in (('new', path), ('mkdir', path, 'OM3MOD')):
        node(f'{emu}/bin/card.mjs', *args).check_returncode()
    if core is not None:
        f = path.with_suffix('.core')
        f.write_bytes(core)
        node(f'{emu}/bin/card.mjs', 'put', path, f, 'OM3MOD/CORE.BIN').check_returncode()


def boot(emu, image, d, i, cin, tokens, watch, task):
    env = {**os.environ, 'OM_EMU_MODEL': 'E147', 'OM_WORKER_ENTRY': task, 'WATCH': ','.join(watch), 'WSTR': '1',
           'WBOOT': '1', 'WTID': '1', 'NV_FILE': str(d / 'nv.bin')}
    out = d / f'card{i}.omsd'
    r = node(DRIVER, emu, image, cin, d / f'boot{i}.json', out, tokens, env=env)
    (d / f'boot{i}.log').write_text(r.stdout + r.stderr)
    hits = json.loads((d / f'boot{i}.json').read_text())['hits'] if (d / f'boot{i}.json').exists() else []
    g = node(f'{emu}/bin/card.mjs', 'get', out, 'OM3MOD/SDPROBE.TXT', d / f'probe{i}.txt')
    lines = (d / f'probe{i}.txt').read_text().splitlines() if g.returncode == 0 else None
    return r.returncode, out, hits, lines


def word(v):
    return struct.pack('<I', v).hex()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('build')
    ap.add_argument('--only', nargs='*')
    a = ap.parse_args()
    emu = os.environ.get('OM3_EMU') or sys.exit('OM3_EMU: the om-emu emu folder')
    b = Path(a.build).resolve()
    bj = json.loads((b / 'build.json').read_text())
    se = {k: int(v, 16) for k, v in bj['loader_emu'].items()}
    sc = {k: int(v, 16) for k, v in bj['loader'].items()}
    core = (b / 'CORE.BIN').read_bytes()
    info = se['sl_info']
    task = f"{se['sl_task']:x}"
    FOPEN = '608d4d22'
    W = [f"{se['sl_fe']:x}", FOPEN]
    WAITS = ' '.join(['wait'] * 11)

    def st(n):
        return f'expect:mem:{info + 4:x}={word(n)}'

    def bad(off, val):                          # CORE.BIN with the word at off replaced
        c = bytearray(core)
        struct.pack_into('<I', c, off, val)
        return bytes(c)

    flipped = bytearray(core)
    flipped[40] ^= 1                            # one bit of the body
    opened = lambda hits, name: [h for h in hits if h['pc'] == FOPEN and h.get('s', '').endswith(name)]

    tests = {}

    def test(name):
        def f(fn):
            tests[name] = fn
            return fn
        return f

    @test('runs-the-card-body')
    def _(d):
        card(emu, d / 'c0.omsd', core)
        rc, c1, hits, lines = boot(emu, b / 'main-emu.bin', d, 1, d / 'c0.omsd',
                                   f"s1 wait wait {st(ST['back'])} expect:mem:{info + 52:x}={b'PRB1'.hex()}", W, task)
        e = [] if rc == 0 else [f'boot 1: exit {rc} (boot1.log)']
        if not lines or len(lines) != 1 or not lines[0].startswith('Caduceus SD loader probe 1, start 1: hooks 1'):
            e.append(f'SDPROBE.TXT: {lines}')
        o = opened(hits, 'CORE.BIN')
        if len(o) != 1 or o[0]['tid'] == hits[0]['tid']:
            e.append('CORE.BIN not opened by a task of its own')
        rc, _, _, lines = boot(emu, b / 'main-emu.bin', d, 2, c1, 's1 wait wait', W, task)
        if rc or not lines or len(lines) != 2 or ', start 2:' not in lines[1]:
            e.append(f'second start: exit {rc}, {lines}')
        return e

    def refused(name, data, state, tokens='s1 wait wait'):
        @test(name)
        def _(d):
            card(emu, d / 'c0.omsd', data)
            rc, _, hits, lines = boot(emu, b / 'main-emu.bin', d, 1, d / 'c0.omsd', f'{tokens} {st(state)}', W, task)
            e = [] if rc == 0 else [f'exit {rc} (boot1.log)']
            if lines is not None or opened(hits, 'SDPROBE.TXT'):
                e.append('the body ran')
            return e

    refused('no-file-ten-tries', None, ST['nofile'], f's1 {WAITS} expect:mem:{info + 32:x}={word(10)}')
    refused('damaged-body-refused', bytes(flipped), ST['badsum'])
    refused('bad-magic-refused', bad(0, 0x43334d50), ST['badhdr'])
    refused('other-abi-refused', bad(4, 0x00200002), ST['badabi'])
    refused('other-firmware-refused', bad(20, 0x01481100), ST['badabi'])
    refused('too-long-refused', bad(8, 16388), ST['badlen'])
    refused('short-file-refused', core[:-4], ST['short'])
    if bj.get('loader_ok_skip', True):         # (build.json before 2026-12-12: the OK-skip loader)
        refused('ok-held-skips-the-card', core, ST['okheld'], f'ok:down s1 wait {st(ST["okheld"])} ok:up wait')
    else:
        @test('ok-held-still-reads-the-card')  # owner, 2026-12-12: no OK way out (the card out is)
        def _(d):
            card(emu, d / 'c0.omsd', core)
            rc, _, hits, lines = boot(emu, b / 'main-emu.bin', d, 1, d / 'c0.omsd',
                                      f"ok:down s1 wait ok:up wait {st(ST['back'])}", W, task)
            e = [] if rc == 0 else [f'exit {rc} (boot1.log)']
            if not lines or len(lines) != 1:
                e.append(f'the body did not run with OK held: {lines}')
            return e

    @test('one-task-per-power-on')
    def _(d):
        card(emu, d / 'c0.omsd', core)
        rc, _, hits, lines = boot(emu, b / 'main-emu.bin', d, 1, d / 'c0.omsd',
                                  f"s1 wait s1 wait s1 wait expect:mem:{info + 8:x}={word(6)}", W, task)   # a half-press: 2 shutter events
        e = [] if rc == 0 else [f'exit {rc}']
        if len(opened(hits, 'CORE.BIN')) != 1 or not lines or len(lines) != 1:
            e.append(f'CORE.BIN opened {len(opened(hits, "CORE.BIN"))} times, lines {lines}')
        return e

    @test('camera-image-runs-as-stock-in-om-emu')
    def _(d):
        card(emu, d / 'c0.omsd', core)
        rc, _, hits, lines = boot(emu, b / 'main.bin', d, 1, d / 'c0.omsd',
                                  f"s1 wait menu wait menu wait s1 wait expect:mem:{sc['sl_info'] + 4:x}={word(0)}",
                                  [f"{sc['sl_fe']:x}", FOPEN], f"{sc['sl_task']:x}")
        e = [] if rc == 0 else [f'exit {rc}']
        if lines is not None or [h for h in hits if h['pc'] != FOPEN] or opened(hits, 'CORE.BIN'):
            e.append('the loader ran in om-emu (it has no FastEndCb)')
        return e

    names = a.only or list(tests)
    fails = 0
    root = Path(tempfile.mkdtemp(prefix='sdload-', dir=b))
    for n in names:
        d = root / n
        d.mkdir()
        errs = tests[n](d)
        print(f"{'FAIL' if errs else 'pass'} {n}" + (': ' + '; '.join(errs) if errs else ''))
        fails += bool(errs)
    print(f'{len(names) - fails} pass, {fails} FAIL ({root})')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
