#!/usr/bin/env python3
"""What the film and profile settings cost in live view: the camera's development function 0x605196b4 in om-emu.

    python3 research/perf/emu_perf.py BUILD_DIR [--out DIR] [--json FILE] [--profile PASS ...]

BUILD_DIR is a firmware/build.py --out folder. Each setting runs four passes on one fake live-view job (the one
run_livelook in tools/test/emu_test.py uses): `first` (a new output, all tables built), `same` and `same2` (nothing changed), and
`rebuild` (the camera asks for the tone tables, C+60 = 8). Columns: instructions, those in our own sections, loads and
stores of uncached memory outside the stack, FLUSH / LOCK calls, and the
deepest stack in bytes. `tables` says whether the pass changed the tone
tables: `same`, `same2` and `rebuild` must keep them.
--profile lists the instructions per function of the named passes (all/same), ours by symbol, the stock's as one line.
The counts are instructions, not time, and the image processor's work is not in them.
"""
import argparse, bisect, json, os, pathlib, struct, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / 'tools' / 'test'))
import emu_test as t  # noqa: E402

FLUSH = 0x60070e69
REBUILD = 8
MAX_STEPS = 5000000
# COLOR 1's slot (P + 32 + offset) and its curves (LIVE0): setting -> pokes
CURVE = '000002040200'
BLACKS, SPLIT, HUE_LUM = ['P+79', '03fd'], ['P+87', '08050105'], ['P+32', '02' * 24]
SETTINGS = {
    'none': [],
    'hue-luminance': [HUE_LUM, ['P+63', '02']],
    'split-toning': [SPLIT],
    'curve-red': [['LIVE0', CURVE]],
    'curves-equal': [['LIVE0', CURVE * 3]],
    'curves-differ': [['LIVE0', CURVE + '000004020100' + '0000fefc0000']],
    'blacks-whites': [BLACKS],
    'color-mix': [['LIVE0+18', '020302030203']],
    'all': [HUE_LUM, ['P+63', '02'], SPLIT, BLACKS, ['LIVE0', CURVE + '000004020100' + '0000fefc0000' + '020302030203']],
}


def own_sections(elf):
    """[lo, hi) of every code section of ours in p.elf."""
    b = elf.read_bytes()
    shoff, = struct.unpack_from('<I', b, 0x20)
    n, = struct.unpack_from('<H', b, 0x30)
    secs = [struct.unpack_from('<10I', b, shoff + i * 40) for i in range(n)]
    return [[s[3], s[3] + s[5]] for s in secs if s[2] & 2 and s[5]]


def functions(profile, build, sym):
    """(name, instructions) per symbol of ours, most first; the stock's code by 4 KiB page."""
    own, names = own_sections(build / 'p.elf'), sorted((v, k) for k, v in sym.items())
    at, out = [v for v, _ in names], {}
    for pc, n in profile:
        fn = f'stock {pc >> 12:x}000'
        if any(lo <= pc < hi for lo, hi in own):
            fn = names[bisect.bisect_right(at, pc) - 1][1]
        out[fn] = out.get(fn, 0) + n
    return sorted(out.items(), key=lambda x: -x[1])


def spec(build, sym):
    live0, job = t.live_job(sym)
    at = lambda a: a.replace('LIVE0', live0)
    clean = [['P+32', '00' * 64], [live0, bytes(t.CV_SLOTS).hex()]]
    cost = {'own': own_sections(build / 'p.elf'), 'flush': FLUSH, 'lock': sym['LOCK'], 'unlock': sym['UNLOCK']}
    out = []
    for name, pokes in SETTINGS.items():
        for pas, mem, c60 in (('first', job + clean + [[at(a), v] for a, v in pokes], 0),
                              ('same', [], 0), ('same2', [], 0), ('rebuild', [], REBUILD)):
            out.append({'name': f'{name}/{pas}', 'pc': 'B', 'regs': {'a0': 'B+0x200'}, 'max': MAX_STEPS, 'stop': ['B+7'],
                        'mem': mem + [['B+0x23c', struct.pack('<I', c60).hex()]], 'cost': cost,
                        'read': [['B+0x1000+1252', 3 * t.TABLE_BYTES], ['B+0x1000', 0x1000]]})
    out.append({'name': 'reset', 'pc': 'B', 'stop': ['B'], 'max': 1, 'mem': clean})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('build', type=pathlib.Path)
    ap.add_argument('--out', type=pathlib.Path)
    ap.add_argument('--json', type=pathlib.Path)
    ap.add_argument('--profile', nargs='*', default=[])
    a = ap.parse_args()
    emu = os.environ.get('OM3_EMU') or sys.exit('OM3_EMU is not set: . $OM3_WORK/env.sh')
    build = a.build.resolve()
    d = (a.out or pathlib.Path(tempfile.mkdtemp(prefix='emu-perf-'))).resolve()
    d.mkdir(parents=True, exist_ok=True)
    t.make_card(emu, build, t.newest_looks(), d / 'card0.omsd')
    sym = t.elf_symbols(build / 'p.elf')
    cases = spec(build, sym)
    for c in cases:
        if c['name'] in a.profile:
            c['cost'] = {**c['cost'], 'profile': True}
    res = t.run_ncall(emu, build, d, d / 'card0.omsd', 's1 ncall', cases, timeout=1800)
    if isinstance(res, str):
        sys.exit(f'{res}: {d}')
    print(f'{"pass":26}{"instr":>8}{"ours":>8}{"loads":>7}{"stores":>7}{"flush":>6}{"lock":>5}{"stack":>7}  tables')
    table, last = {}, None
    for name, r in res.items():
        if name == 'reset':
            continue
        if r['steps'] >= MAX_STEPS:
            sys.exit(f'{name}: the development function did not return ({d}/out.json)')
        c = r['cost']
        state = 'changed' if r['mem'][0] != last else 'kept'
        last = r['mem'][0]
        table[name] = {'steps': r['steps'], **c, 'tables': state}
        print(f'{name:26}{r["steps"]:8}{c["own"]:8}{c["read"]:7}{c["write"]:7}{c["flush"]:6}{c["lock"]:5}{c["stack"]:7}  {state}')
    for name in a.profile:
        print(f'\n{name}')
        for fn, n in functions(res[name]['profile'], build, sym):
            print(f'{n:8}  {fn}')
    if a.json:
        a.json.write_text(json.dumps(table, indent=1) + '\n')


if __name__ == '__main__':
    main()
