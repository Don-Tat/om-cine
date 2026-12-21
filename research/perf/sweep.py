#!/usr/bin/env python3
"""Live view's output over many random looks: BUILD against a build whose full rebuilds are right (#216).

    python3 research/perf/sweep.py BUILD OLD_BUILD [--cases 10000] [--shards 6] [--seed 1] [--out DIR]

BUILD runs long sequences of live view passes (the camera's development function 0x605196b4 in om-emu) over eight
outputs that keep their tables: a setting, the COLOR, the camera's curve or the mode changes, or nothing does, and the
camera asks for a rebuild (C+60 = 8) only sometimes, plus stills on two outputs of their own. OLD_BUILD develops each
pass's look alone: an empty output, a full rebuild. The two outputs (4344 bytes each) must be the same. Every value of
every setting alone comes first, then the random looks.
"""
import argparse, concurrent.futures as cf, json, os, pathlib, random, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / 'tools' / 'test'))
import emu_test as t  # noqa: E402

REBUILD, MAX_INSNS = 8, 5000000
LUT_PTR, LUT_OWN = 3828, 3832                              # O's luminance table in use, and its own buffer
O_LEN, O_STEP, LIVE_OUTS, STILL_OUTS = 4344, 0x3000, 8, 2
SLOT = 64
CURVES = [None, 0x6066c4dc, 0x6067922c, 0x6066dbac]        # the camera's: its own choice, or one by a record in R+1568
LUT = 0x6068cd08                                           # its luminance table
MODES = {'live': '3000', 'still': '0010'}


def blank():
    return {'slots': [bytearray(SLOT) for _ in range(4)], 'curves': [bytearray(t.CV_SLOTS // 4) for _ in range(4)],
            'color': 1, 'curve': 0, 'video': False}


def settings():
    """(name, where, offset, values): where 's' a COLOR's slot, 'c' its curves and mix."""
    out = [(f'hue{i}', 's', i, range(-7, 8)) for i in range(12)] + [(f'lum{i}', 's', 12 + i, range(-7, 8)) for i in range(12)]
    out += [('balance', 's', 33, range(-5, 6)), ('blacks', 's', 47, range(-7, 8)), ('whites', 's', 48, range(-7, 8))]
    out += [('sh-color', 's', 55, range(12)), ('sh-strength', 's', 56, range(-5, 6)),
            ('hl-color', 's', 57, range(12)), ('hl-strength', 's', 58, range(-5, 6))]
    out += [(f'curve{i}', 'c', i, range(-7, 8)) for i in range(18)] + [(f'mix{i}', 'c', 18 + i, range(-5, 6)) for i in range(6)]
    return out


def put(state, k, setting, v):
    _, where, at, _ = setting
    state['slots' if where == 's' else 'curves'][k][at] = v & 255
    state['slots'][k][31] = 2


def passes(n, rng, singles):
    """(state, output, still, rebuild asked) per pass; state is the whole look, a copy."""
    st, all_set, seen = blank(), settings(), {}
    copy = lambda: {**st, 'slots': [bytes(s) for s in st['slots']], 'curves': [bytes(c) for c in st['curves']]}
    for setting, v in singles:
        st = blank()
        put(st, 0, setting, v)
        if setting[0] in ('sh-color', 'hl-color'):
            st['slots'][0][setting[2] + 1] = 4
        if setting[0] == 'balance':
            st['slots'][0][55:59] = bytes([8, 5, 1, 5])
        o = rng.randrange(LIVE_OUTS)
        ask = seen.get(o) != (0, False)
        seen[o] = (0, False)
        yield copy(), o, False, ask
    st = blank()
    for _ in range(n):
        what = rng.random()
        k = st['color'] - 1 if rng.random() < .8 and st['color'] < 5 else rng.randrange(4)
        if what < .35:
            for _ in range(rng.choice((1, 1, 2, 6))):
                s = rng.choice(all_set)
                put(st, k, s, rng.choice(s[3]))
        elif what < .42:
            st['slots'][k], st['curves'][k] = bytearray(SLOT), bytearray(t.CV_SLOTS // 4)
        elif what < .47:                                   # one curve on R, G and B
            one = bytes(rng.randrange(-7, 8) & 255 for _ in range(6))
            st['curves'][k][:18] = one * 3
        elif what < .52:
            for s in all_set:
                put(st, k, s, rng.choice(s[3]))
        elif what < .62:
            st['color'] = rng.randrange(1, 6)              # 5: one of the camera's own picture modes
        elif what < .66:
            st['curve'] = rng.randrange(len(CURVES))
        elif what < .70:
            st['video'] = not st['video']
        still = rng.random() < .05
        o = LIVE_OUTS + rng.randrange(STILL_OUTS) if still else rng.randrange(LIVE_OUTS) if rng.random() < .6 else 0
        # the camera asks on its own when its curve or the mode changed; now and then also without one
        ask = still or seen.get(o) != (st['curve'], st['video']) or rng.random() < .15
        seen[o] = (st['curve'], st['video'])
        yield copy(), o, still, ask


def spec(sym, seq, fresh):
    live0 = sym['cv_ram'] + t.CV_LIVE
    outs = ['B+0x1000'] + [f'B-{O_STEP * i:#x}' for i in range(1, LIVE_OUTS + STILL_OUTS)]
    caches = ['B+0x3000'] + [f'{o}+0x1200' for o in outs[1:]]
    clear = [[a, '00' * n] for o, c in zip(outs, caches) for a, n in ((o, 0x1200), (c, 0x1800))]
    job = [['B', 'dd'], ['B+1', f'={t.DEV_FN:#x}-B'], ['B+5', 'f030'], ['B+0x200', '00' * 0xa00],
           ['B+0x204', '=B+0x400'], ['B+0x230', '=11'], ['B+0x408', '00000b00'], ['B+0x400+1660', '40143018' * 2],
           [f'{sym["rc_in"]:#x}', '=B+0x300']]
    out, last = [], {}
    for i, (st, o, still, ask) in enumerate(seq):
        # another camera curve is another picture mode's job: its output starts empty
        new = fresh or last.get(o) != st['curve']
        last[o] = st['curve']
        mem = (clear if i == 0 else [[outs[o], '00' * 0x1200], [caches[o], '00' * 0x1800]] if new else []) + job
        mem = mem + [['P+32', b''.join(st['slots']).hex()], [hex(live0), b''.join(st['curves']).hex()],
                     [hex(t.COLOR_NOW), f'{st["color"]:02x}'], ['B+0x40e', MODES['still' if still else 'live']],
                     ['B+0x300+24', f'{t.VIDEO_MODE if st["video"] else t.PHOTO_MODE:02x}'],
                     ['B+0x20c', f'={outs[o]}'], ['B+0x400+1524', f'={caches[o]}'],
                     ['B+0x23c', f'={REBUILD if fresh or ask else 0}']]
        if CURVES[st['curve']]:
            mem += [['B+0x340', f'={CURVES[st["curve"]]}'], ['B+0x348', f'={LUT}'], ['B+0x400+1568', '=B+0x340']]
        out.append({'name': str(i), 'pc': 'B', 'regs': {'a0': 'B+0x200'}, 'max': MAX_INSNS, 'stop': ['B+7'], 'fast': True,
                    'mem': mem, 'read': [[outs[o], O_LEN]]})
    out.append({'name': 'reset', 'pc': 'B', 'stop': ['B'], 'max': 1,
                'mem': [['P+32', '00' * 4 * SLOT], [hex(live0), '00' * t.CV_SLOTS], [hex(t.COLOR_NOW), '01']]})
    return out


def in_use(o):
    """O without its own luminance buffer when that is not the table in use (an earlier look's is left there)."""
    return o if int.from_bytes(o[LUT_PTR:LUT_OWN], 'little') >= 0xa0000000 else o[:LUT_OWN]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('build', type=pathlib.Path)
    ap.add_argument('old', type=pathlib.Path)
    ap.add_argument('--cases', type=int, default=10000)
    ap.add_argument('--shards', type=int, default=6)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--out', type=pathlib.Path)
    a = ap.parse_args()
    emu = os.environ.get('OM3_EMU') or sys.exit('OM3_EMU is not set: . $OM3_WORK/env.sh')
    top = (a.out or pathlib.Path(tempfile.mkdtemp(prefix='emu-sweep-'))).resolve()
    singles = [(s, v) for s in settings() for v in s[3]]
    seqs = [list(passes(a.cases // a.shards, random.Random(a.seed * 1000 + i), singles[i::a.shards])) for i in range(a.shards)]

    def run(job):
        which, i = job
        build = (a.old if which == 'old' else a.build).resolve()
        d = top / f'{which}-{i}'
        d.mkdir(parents=True, exist_ok=True)
        t.make_card(emu, build, t.newest_looks(), d / 'card0.omsd')
        return t.run_ncall(emu, build, d, d / 'card0.omsd', 's1 ncall',
                           spec(t.elf_symbols(build / 'p.elf'), seqs[i], which == 'old'), timeout=1800)

    jobs = [(w, i) for i in range(a.shards) for w in ('old', 'new')]
    with cf.ThreadPoolExecutor(2 * a.shards) as pool:
        res = dict(zip(jobs, pool.map(run, jobs)))
    total, looks, bad = 0, set(), []
    for i, seq in enumerate(seqs):
        old, new = res['old', i], res['new', i]
        for r in (old, new):
            if isinstance(r, str):
                sys.exit(f'shard {i}: {r} ({top})')
        for n in range(len(seq)):
            x, y = old[str(n)], new[str(n)]
            total += 1
            looks.add(x['mem'][0])
            if x['steps'] or y['steps']:
                bad.append((i, n, 'did not return'))
                continue
            p, q = in_use(bytes.fromhex(x['mem'][0])), in_use(bytes.fromhex(y['mem'][0]))
            if p != q:
                at = [k for k in range(min(len(p), len(q))) if p[k] != q[k]]
                bad.append((i, n, f'{len(at)} bytes of O differ, first +{at[0]} last +{at[-1]}; {seq[n][1:]}'))
    print(f'{total} passes ({len(singles)} single values), {len(looks)} different outputs, {len(bad)} wrong')
    for b in bad[:20]:
        print('  shard %d pass %d: %s' % b)
    sys.exit(bool(bad))


if __name__ == '__main__':
    main()
