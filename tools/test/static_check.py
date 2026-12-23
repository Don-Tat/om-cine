#!/usr/bin/env python3
"""Fast static checks on a firmware build, run before every pull request (research/TESTING.md, "Static build checks").

    python3 tools/test/static_check.py BUILD_DIR [--stock PATH] [--all-releases] [--write-hooks]

BUILD_DIR is a firmware/build.py --out folder (main.bin, p.elf). --stock is the official OLY_E_147_1100_0000_0000.BIN
(or its decoded main block). Default: $OM3_STOCK, then $OM3_WORK/stock (default ~/om3-work). Exit 0 when every check passes.
--write-hooks rewrites tools/test/hooks.json from BUILD_DIR. Do that only after reviewing each difference.

Importers use CHECKS: name -> fn(build: Path, stock: Path) -> list of failure strings (empty = pass).
A check that cannot run soundly raises Skip.
"""
import argparse, ast, bisect, functools, hashlib, json, math, os, pathlib, re, struct, subprocess, sys, tempfile, time

REPO = pathlib.Path(__file__).resolve().parents[2]
HOOKS_FILE = REPO / 'tools/test/hooks.json'
ASPECT_FILE = REPO / 'tools/test/aspect_reads.tsv'
BUILD_PY = REPO / 'firmware/build.py'
EDITOR_S = REPO / 'firmware/src/editor.s'
PATCH_PY = REPO / 'firmware/patch.py'
RELEASES = REPO / 'releases'
WORK = pathlib.Path(os.environ.get('OM3_WORK') or pathlib.Path.home() / 'om3-work')
VENV_PYTHON = WORK / 'venv/bin/python'
STOCK_CANDIDATES = (WORK / 'stock/OLY_E_147_1100_0000_0000.BIN',)

MAIN_BASE = 0x60021020
MAIN_SHA = '5e8d376e9111a44ac0352f26030d7c1b17026d42c45f3600cfa02a0e8c5b7d59'
PACKAGE_PATH = 'DCOLYMP/E1479999.BIN'  
HOOK_PREFIX = '.hook_'
EXT_PREFIX = '.ext'
LOADER_END_WORD = 0x60045e9c           
EXT_SPACE_LIMIT = 0x6103f000              # camera-proven end of the extended space
BUILTIN_START = 0x60f79800                # Keep in sync with EXT12[1] in build.py (#124: was 0x60f99800)
CHUNK = 256
SHT_PROGBITS, SHF_ALLOC = 1, 2
SHT_SYMTAB = 2
RELEASE_TIMEOUT_S = 300
MAX_LISTED = 12
REVIEW_HOOK = ('review it against the start-up rule in AGENTS.md (no work of ours while the camera starts), '
               'then update tools/test/hooks.json (static_check.py BUILD_DIR --write-hooks)')
REVIEW_SITE = ('check it is an intended patch site and not a stray write, then update tools/test/hooks.json '
               '(static_check.py BUILD_DIR --write-hooks)')


class Skip(Exception):
    pass


def hx(n):
    return f'0x{n:08x}'


# ---------------------------------------------------------------- inputs

def elf_sections(path):
    if not path.is_file():
        raise Skip(f'{path} is missing')
    d = path.read_bytes()
    shoff, = struct.unpack_from('<I', d, 0x20)
    entsize, num, strndx = struct.unpack_from('<HHH', d, 0x2e)
    secs = [struct.unpack_from('<10I', d, shoff + i * entsize) for i in range(num)]
    names = secs[strndx][4]
    out = {}
    for name, typ, flags, addr, off, size, *_ in secs:
        if typ == SHT_PROGBITS and flags & SHF_ALLOC:
            n = d[names + name:d.index(b'\0', names + name)].decode()
            out[n] = (addr, size, off)
    return out, d


def symbol(path, name):
    """A symbol's address, from the ELF's symbol table."""
    d = path.read_bytes()
    shoff, = struct.unpack_from('<I', d, 0x20)
    entsize, num = struct.unpack_from('<HH', d, 0x2e)
    secs = [struct.unpack_from('<10I', d, shoff + i * entsize) for i in range(num)]
    for _, typ, _, _, off, size, link, *_ in secs:
        if typ != SHT_SYMTAB:
            continue
        for p in range(off, off + size, 16):
            n, value = struct.unpack_from('<II', d, p)
            q = secs[link][4] + n
            if d[q:d.index(b'\0', q)].decode() == name:
                return value
    raise Skip(f'{path} has no symbol {name}')


def patched_sections(build):
    secs, _ = elf_sections(build / 'p.elf')
    return {n: (a, s) for n, (a, s, _) in secs.items() if n.startswith((HOOK_PREFIX, EXT_PREFIX))}


@functools.lru_cache(maxsize=None)
def stock_main(stock):
    raw = pathlib.Path(stock).read_bytes()
    if hashlib.sha256(raw).hexdigest() == MAIN_SHA:
        return raw
    code = ('import sys; sys.path.insert(0, sys.argv[1]); import oe_container; '
            'sys.stdout.buffer.write(oe_container.parse(open(sys.argv[2], "rb").read())[0]["dec"])')
    for py in (sys.executable, str(VENV_PYTHON)):
        r = subprocess.run([py, '-c', code, str(REPO / 'firmware'), str(stock)], capture_output=True)
        if r.returncode == 0 and hashlib.sha256(r.stdout).hexdigest() == MAIN_SHA:
            return r.stdout
    raise Skip(f'cannot decode the main block from {stock} (needs numpy: try {VENV_PYTHON})')


def read_main(build):
    f = build / 'main.bin'
    if not f.is_file():
        raise Skip(f'{f} is missing')
    return f.read_bytes()


def hooks_of(build):
    secs, d = elf_sections(build / 'p.elf')
    m = read_main(build)
    out, problems = {}, []
    for n, (a, size, off) in secs.items():
        if n.startswith(HOOK_PREFIX):
            out[n[1:]] = (a, size)
            if m[a - MAIN_BASE:a - MAIN_BASE + size] != d[off:off + size]:
                problems.append(f'{n[1:]} at {hx(a)} is assembled but not in main.bin')
    return out, problems


def load_baseline():
    return json.loads(HOOKS_FILE.read_text())


# ---------------------------------------------------------------- changed bytes

def changed_runs(m, s):
    if len(m) != len(s):
        raise Skip(f'main.bin is {len(m)} B, the stock main block {len(s)} B')
    pos = []
    for base in range(0, len(m), CHUNK):
        if m[base:base + CHUNK] != s[base:base + CHUNK]:
            pos += [i for i in range(base, min(base + CHUNK, len(m))) if m[i] != s[i]]
    return pos


def group(pos):
    runs = []
    for p in pos:
        if runs and runs[-1][0] + runs[-1][1] == p:
            runs[-1][1] += 1
        else:
            runs.append([p, 1])
    return runs


def uncovered_positions(pos, intervals):
    intervals = sorted(intervals)
    starts = [a for a, _ in intervals]
    out = []
    for p in pos:
        i = bisect.bisect_right(starts, p) - 1
        if i < 0 or p >= intervals[i][1]:
            out.append(p)
    return out


def known_intervals(build, m):
    iv = [(a - MAIN_BASE, a - MAIN_BASE + n) for a, n in patched_sections(build).values()]
    end, = struct.unpack_from('<I', m, LOADER_END_WORD - MAIN_BASE)
    iv.append((LOADER_END_WORD - MAIN_BASE, LOADER_END_WORD - MAIN_BASE + 4))
    if BUILTIN_START < end <= EXT_SPACE_LIMIT:
        iv.append((BUILTIN_START - MAIN_BASE, end - MAIN_BASE))
    return iv


def site_positions(build, stock):
    m, s = read_main(build), stock_main(stock)
    return uncovered_positions(changed_runs(m, s), known_intervals(build, m))


def site_runs(build, stock):
    return [f'{hx(MAIN_BASE + a)}:{n}' for a, n in group(site_positions(build, stock))]


# ---------------------------------------------------------------- checks

def release_order(v):
    num, _, pre = v.lstrip('v').partition('-')        # Keep in sync with vkey in patch.py
    return [int(x) for x in num.split('.')], pre == '', pre


def card_layout_problems(rel, out):
    """What patch.py must leave in its output folder: DCOLYMP and OM3MOD (every .BIN of the release) to copy, a README.txt,
    and the stock firmware in 'Keep on your computer' next to the output folder, never inside it."""
    want = [f'OM3MOD/{f.name}' for f in sorted((RELEASES / rel).glob('*.BIN'))]
    want += ['README.txt'] + [f'../Keep on your computer/{n}' for n in ('README.txt', 'VERSION.txt', 'restore/E1479999.BIN')]
    probs = [f'{rel}: patch.py output has no {w}' for w in want if not (out / w).is_file()]
    probs += [f'{rel}: {d} is inside the card folder' for d in ('restore', 'Keep on your computer') if (out / d).exists()]
    return probs


SD_SUMS_PREFIX = 'sd/'   # SHA256SUMS paths of a release's SD card build, when the folder holds both (from v0.42)


def release_rebuild(build, stock, all_releases=False):
    if hashlib.sha256(pathlib.Path(stock).read_bytes()).hexdigest() == MAIN_SHA:
        raise Skip('--stock must be the official .BIN file, not the decoded block')
    py = sys.executable
    try:
        __import__('numpy')
    except ImportError:
        py = str(VENV_PYTHON)
    rels = sorted((d.name for d in RELEASES.iterdir() if (d / 'patch.json').is_file() and (d / 'SHA256SUMS').is_file()),
                  key=release_order)
    if not rels:
        raise Skip('no release folders')
    fails = []
    newest = rels[-1:] + ([rels[-1] + '-sd'] if rels[-1] + '-sd' in rels else [])   # with its SD card release (to v0.41.1)
    for rel in rels if all_releases else newest:
        sums = {l.split()[1]: l.split()[0] for l in (RELEASES / rel / 'SHA256SUMS').read_text().splitlines()
                if len(l.split()) > 1}
        # Each build the folder holds: (its SHA256SUMS path prefix, SD card build?). A vX-sd folder (to v0.41.1) is the
        # SD card build alone, plain paths; from v0.42 a vX folder with sd.json holds both, the SD build's under sd/.
        if rel.endswith('-sd'):
            builds = [('', True)]
        else:
            builds = [('', False)] + ([(SD_SUMS_PREFIX, True)] if (RELEASES / rel / 'sd.json').is_file() else [])
        for prefix, sd in builds:
            name = rel + (' (SD card build)' if prefix else '')
            want = sums.get(prefix + PACKAGE_PATH)
            if not want:
                fails.append(f'{name}: SHA256SUMS has no {prefix}{PACKAGE_PATH} line')
                continue
            t0 = time.time()
            with tempfile.TemporaryDirectory() as tmp:
                r = subprocess.run([py, str(PATCH_PY), '--release', rel, '--stock', str(stock), '--out',
                                    str(pathlib.Path(tmp) / 'SD card files')] + (['--sd'] if sd else []),
                                   capture_output=True, text=True, timeout=RELEASE_TIMEOUT_S)
                pkg = pathlib.Path(tmp) / 'SD card files' / PACKAGE_PATH
                got = hashlib.sha256(pkg.read_bytes()).hexdigest() if pkg.is_file() else None
                if r.returncode == 0:
                    fails += card_layout_problems(rel, pathlib.Path(tmp) / 'SD card files')
                if r.returncode == 0 and sd:                   # the SD card build: its card code too
                    for n in ('OM3MOD/CORE.BIN', 'OM3MOD/CADUCEUS.BIN', 'OM3MOD/SDFULL.BIN'):
                        f = pathlib.Path(tmp) / 'SD card files' / n
                        h = hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else None
                        if h != sums.get(prefix + n):
                            fails.append(f'{name}: patch.py made {n} {h}, SHA256SUMS says {sums.get(prefix + n)}')
            took = time.time() - t0
            print(f'  {name}: {"match" if got == want else "MISMATCH"} in {took:.1f} s')
            if got != want:
                fails.append(f'{name}: patch.py made {got or "no package (" + (r.stdout + r.stderr).strip()[-200:] + ")"}, '
                             f'SHA256SUMS says {want}')
    return fails


def hook_list(build, stock):
    now, problems = hooks_of(build)
    want = {k: (int(v['addr'], 16), v['len']) for k, v in load_baseline()['hooks'].items()}
    fails = list(problems)
    for k in sorted(now.keys() - want.keys()):
        fails.append(f'added hook {k} at {hx(now[k][0])}, {now[k][1]} B: {REVIEW_HOOK}')
    for k in sorted(want.keys() - now.keys()):
        fails.append(f'removed hook {k} (was {hx(want[k][0])}, {want[k][1]} B): {REVIEW_HOOK}')
    for k in sorted(now.keys() & want.keys()):
        if now[k] != want[k]:
            fails.append(f'changed hook {k}: was {hx(want[k][0])}, {want[k][1]} B, now {hx(now[k][0])}, '
                         f'{now[k][1]} B: {REVIEW_HOOK}')
    return fails


def editor_source():
    """editor.s and the files in firmware/src it includes (rgbcurves.inc, colourmix.inc hold hooks of their own)."""
    text = EDITOR_S.read_text()
    for name in re.findall(r'^\s*\.include\s+"([^"]+)"', text, re.M):
        if (EDITOR_S.parent / name).is_file():
            text += '\n' + (EDITOR_S.parent / name).read_text()
    return text


def hook_sections(build, stock):
    in_s = set(re.findall(r'^\s*\.section\s+\.hook_(\w+)', editor_source(), re.M))
    placed = set()
    for node in ast.walk(ast.parse(BUILD_PY.read_text())):
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'HOOKS' for t in node.targets):
            placed = {k.value[len(HOOK_PREFIX):] for k in node.value.keys if isinstance(k, ast.Constant)}
    if not placed:
        raise Skip('build.py has no HOOKS dict literal')
    return ([f'.section .hook_{n} in editor.s (or a file it includes) has no entry in build.py HOOKS' for n in sorted(in_s - placed)] +
            [f'build.py HOOKS places .hook_{n}, but editor.s (and the files it includes) has no such section' for n in sorted(placed - in_s)])


def changed_bytes(build, stock):
    """Hooks, section tails, the loader word and the built-in files come from the build. The scattered patch sites
    (call displacements, table words, descriptors) have no source in the build dir, so hooks.json holds a reviewed
    snapshot of them instead."""
    pos = site_positions(build, stock)
    want = load_baseline()['patch_sites']
    runs = {r: (int(r.split(':')[0], 16) - MAIN_BASE, int(r.split(':')[1])) for r in want}
    # A patched word can match the stock byte by chance (a pointer into our code that moved), so a reviewed run may
    # shrink. Each changed byte must lie in a reviewed run, and each reviewed run must still change a byte.
    new = [f'{hx(MAIN_BASE + a)}:{n}' for a, n in group(uncovered_positions(pos, [(a, a + n) for a, n in runs.values()]))]
    hit = {r for r, (a, n) in runs.items() if (i := bisect.bisect_left(pos, a)) < len(pos) and pos[i] < a + n}
    gone = sorted(set(want) - hit)
    fails = [f'new changed run {r} (address:length): {REVIEW_SITE}' for r in new[:MAX_LISTED]]
    fails += [f'changed run {r} is gone: {REVIEW_SITE}' for r in gone[:MAX_LISTED]]
    more = len(new) + len(gone) - len(fails)
    return fails + ([f'... and {more} more'] if more > 0 else [])


def loader_end(build, stock):
    m = read_main(build)
    s = stock_main(stock)
    word, = struct.unpack_from('<I', m, LOADER_END_WORD - MAIN_BASE)
    base, = struct.unpack_from('<I', s, LOADER_END_WORD - MAIN_BASE)
    need, why = base, 'the stock end'
    for n, (a, size) in patched_sections(build).items():
        if n.startswith(EXT_PREFIX) and base <= a < EXT_SPACE_LIMIT and a + size > need:
            need, why = a + size, f'the end of {n}'
    pos = [p for p in changed_runs(m, s) if base <= MAIN_BASE + p < EXT_SPACE_LIMIT and not LOADER_END_WORD <= MAIN_BASE + p < LOADER_END_WORD + 4]
    if pos and MAIN_BASE + pos[-1] + 1 > need:
        need, why = MAIN_BASE + pos[-1] + 1, f'the last changed byte, {hx(MAIN_BASE + pos[-1])}'
    fails = []
    if word < need:
        fails.append(f'loader end word is {hx(word)}, below {hx(need)} ({why}): code or data past it is not loaded')
    if word > EXT_SPACE_LIMIT:
        fails.append(f'loader end word {hx(word)} is past the proven limit {hx(EXT_SPACE_LIMIT)}')
    return fails


# ---------------------------------------------------------------- start-up copy (#124)

# The loader copies section 6 before the GUI's section 7 at every switch-on, and the viewfinder stays black that long.
# Camera probes (owner's OM-3, 2026-11-30; stock + only the end word): 0x6103f000 (+982 KiB) a black viewfinder,
# 0x60fdd000 (+590 KiB) about half a second, stock none. Switched off in that black window, the next switch-on at the
# viewfinder can boot-loop (#124). So what section 6 loads is only real content (code, pictures, tables); scratch RAM
# lies above the end word, not loaded (firmware/build.py SCRATCH). This end is where that layout stands: raise it only
# with a camera test of the viewfinder's start, never to make room for a buffer.
START_COPY_END = 0x60fbd000


def start_up_copy(build, stock):
    m = read_main(build)
    s = stock_main(stock)
    word, = struct.unpack_from('<I', m, LOADER_END_WORD - MAIN_BASE)
    base, = struct.unpack_from('<I', s, LOADER_END_WORD - MAIN_BASE)
    if word <= START_COPY_END:
        return []
    return [f'section 6 is loaded to {hx(word)}: {(word - base) // 1024} KiB more than stock to copy before the '
            f'viewfinder starts, {(word - START_COPY_END) // 1024} KiB past {hx(START_COPY_END)}. Every KiB loaded '
            'there delays the viewfinder at switch-on (#124): keep scratch RAM above the end word (build.py SCRATCH), '
            'and raise START_COPY_END only with a camera test of the viewfinder\'s start']


# ---------------------------------------------------------------- section order

# The loader copies the firmware's sections 1..10 one after another while the camera starts (0x60045ed5), and code in
# a section already copied can run before the later ones are in: stock section 1 waits on its own ready check
# 0x60045e39 (bit id - 1 of SEC_READY, set at 0x60046064) before it calls section 9 (0x60062210). Our code entered
# from a hook or patch site in sections 1..5 must not reach code or data in a later section (.ext11..13 are section
# 6) unless it does the same check first (research/NOTES.md, "Crop round 7: the boot loop"; crop round 7 boot-looped
# the camera this way). A gate is `mov (SEC_READY),dN; and BIT,dN; beq/bne` right before the jump or call.
SECTION_ENDS = (0x6031f000, 0x60718800, 0x60820000, 0x60a8f800, 0x60adb800, EXT_SPACE_LIMIT, 0x6164b000, 0x617e4800,
                0x619a9800, 0x61aa4800)
EARLY_SECTIONS = 5
SEC_READY = 0xa32de58c
OBJDUMP_CANDIDATES = (os.environ.get('OBJDUMP'), str(WORK / 'toolchain/build/binutils/objdump'))
# Paths already in the released firmware (main v0.30.x, and border preview 1 on top of it), which start normally on
# the camera: entry -> the later symbols it reaches. Listed so that a new path fails; NOT proven start-up safe by this
# check. Audited 2026-11-17 (research/NOTES.md, "Section order audit"): the shutter hook cannot run before section 6
# (its one caller is in section 6) and goes past section 6 only behind hl_ok (all ten sections copied) or STATE; the
# other hooks run for stills only; the validator words are data. hook_tone, hook_mx and hook_lv (live view's first
# set-up at power-on) are not listed: since fix/section-gates they go through the gates tn_g, mx_g and lv_g.
# Picture pipeline = a still's picture set-up.
LATE_RELEASED = {
    'hook_shutter': {'ic_pend', 'lg_pr', 'hl_ok', 'pr_nmd', 'st_claim', 'sd_load',            # shutter events
                     'fopen', 'fseek', 'ftell', 'fread', 'fclose', 'ub_bun', 'ub_pfl', 'nm_ex',  # sd_load, after hl_ok
                     'gd_load', 'gd_set', 'vl_s', 'ed_isdef', 'pf_open'},                     # after hl_ok / STATE
    'hook_ex': {'ex_hook'},                                   # the per-shot EXIF fill
    'hook_su': {'xs_su'}, 'hook_wl': {'s_wl'}, 'hook_trs': {'tr_sz'}, 'hook_trl': {'tr_ld'},
    'hook_wt': {'s_wt'}, 'hook_sel2': {'s_sel2'}, 'hook_c1e': {'s_c1e'},
    'hook_fx': {'s_cap'},                                     # the picture pipeline (films, grain), stills
    'patch site 0x604b9288': {'g_sf'},                        # grain: the Soft Focus blend's work-list word
    **{f'patch site {a}': {'ar_list'} for a in ('0x6061a33c', '0x6061a378', '0x6061a454', '0x6061a468')},
    **{f'patch site {a}': {'dm_list'} for a in ('0x6061a350', '0x6061a364', '0x6061a38c', '0x6061a580')},
    **{f'patch site {a}': {'dm_plist'} for a in ('0x6061a51c', '0x6061a530', '0x6061a544', '0x6061a56c')},
    # Dial Swap (dialswap.s, build.py dial_swap_menu): the Button Function validator records point at their lists
    # copied into ds_buf with code 3990 added. Data words, like ar_list's above; ds_buf is section 5, copied before
    # section 6 where ar_list (released) already lives. Not camera-tested yet.
    **{f'patch site {a}': {'ds_buf'} for a in (
        '0x6061a2d8', '0x6061a2ec', '0x6061a300', '0x6061a314', '0x6061a328', '0x6061a33c', '0x6061a378', '0x6061a3a0',
        '0x6061a440', '0x6061a454', '0x6061a468', '0x6061a4b8', '0x6061a4cc', '0x6061a4e0', '0x6061a4f4', '0x6061a508',
        '0x6061a594', '0x6061a634')},
    # Lowest S/S on a dial (minss.s, build.py min_shutter_menu): A's four Dial Function validator records (sids 74 / 75 /
    # 1304 / 1305) point at their list copied into ls_buf with 1173 added. Data words, as ds_buf's above (section 5).
    **{f'patch site {a}': {'ls_buf'} for a in ('0x6061e66c', '0x6061e680', '0x6061e694', '0x6061e6a8')},
}
_STOP = {'ret', 'retf', 'rets', 'rti', 'rtm', 'trap'}
_BCC = {'beq', 'bne', 'bgt', 'bge', 'ble', 'blt', 'bhi', 'bcc', 'bls', 'bcs', 'bvc', 'bvs', 'bnc', 'bns'}
_INSN = re.compile(r'^\s*([0-9a-f]+):\t([0-9a-f ]+?)\s*\t(\S+)\s*(.*)$')
_MORE = re.compile(r'^\s*([0-9a-f]+):\t([0-9a-f ]+?)\s*$')         # an instruction's further bytes
_SYM = re.compile(r'^([0-9a-f]{8}) <([^>]+)>:$')


def section_of(a):
    if not MAIN_BASE <= a < SECTION_ENDS[-1]:
        return None
    return next(i + 1 for i, e in enumerate(SECTION_ENDS) if a < e)


def _objdump():
    for c in OBJDUMP_CANDIDATES:
        if c and pathlib.Path(c).is_file():
            return c
    raise Skip('no mn10300 objdump (set $OBJDUMP, or run research/setup.sh)')


class _Code:
    """Our placed code (p.elf's .hook_* / .ext* sections), decoded on demand from any start address."""
    def __init__(self, build):
        self.elf = build / 'p.elf'
        self.secs = sorted((a, a + s, n) for n, (a, s) in patched_sections(build).items())
        self.od, self.insn, self.syms = _objdump(), {}, {}
        for a, e, n in self.secs:
            self._decode(a, e)

    def placed(self, a):
        i = bisect.bisect_right(self.secs, (a, 1 << 40, '')) - 1
        return self.secs[i] if i >= 0 and a < self.secs[i][1] else None

    def _decode(self, a, e):
        out = subprocess.run([self.od, '-d', '-z', f'--start-address={hx(a)}', f'--stop-address={hx(e)}', str(self.elf)],
                             capture_output=True, text=True).stdout
        last = None
        for line in out.splitlines():
            if (m := _SYM.match(line)):
                self.syms[int(m[1], 16)] = m[2]
                last = None
            elif (m := _INSN.match(line)):
                last = int(m[1], 16)
                self.insn[last] = (len(m[2].split()), m[3], m[4])
            elif (m := _MORE.match(line)) and last is not None:
                n, mn, ops = self.insn[last]
                self.insn[last] = (n + len(m[2].split()), mn, ops)

    def at(self, a):
        if a not in self.insn:
            s = self.placed(a)
            self._decode(a, min(a + 0x200, s[1]))
        return self.insn.get(a)

    def name(self, a):
        best = max((s for s in self.syms if s <= a), default=None)
        return f'{hx(a)} ({self.syms[best]}{"+" + hex(a - best) if a != best else ""})' if best is not None else hx(a)


_TARGET = re.compile(r'([0-9a-f]+) <[^>]*>')


def _numbers(ops):
    """The operands' numbers other than a branch target (0x... hex, else decimal), as u32."""
    for tok in re.findall(r'(?<![\w$])-?(?:0x[0-9a-f]+|\d+)(?![\w$])', _TARGET.sub('', ops)):
        yield int(tok, 16 if '0x' in tok else 10) & 0xffffffff


def _gated(code, x):
    """The section a gate right before x proves ready, else 0: `mov (SEC_READY),dN; and MASK,dN; bcc`, x after it.
    A passed gate means one of MASK's bits is set; the camera marks sections ready in order (research/NOTES.md,
    "Section order audit"), so it proves the lowest of them and every section before it."""
    seq, a = [], x
    for _ in range(3):
        prev = next((p for p in range(a - 1, a - 8, -1) if p in code.insn and p + code.insn[p][0] == a), None)
        if prev is None:
            return 0
        seq.insert(0, code.insn[prev])
        a = prev
    (_, m1, o1), (_, m2, o2), (_, m3, _) = seq
    r = re.fullmatch(r'\((?:0x)?([0-9a-f]+)(?: <[^>]*>)?\),(d\d)', o1)
    b = re.fullmatch(r'(\d+),(d\d)', o2)
    if not (m1 == 'mov' and r and int(r[1], 16) == SEC_READY and m2 == 'and' and b and b[2] == r[2] and m3 in _BCC):
        return 0
    mask = int(b[1]) & 0x3ff
    return (mask & -mask).bit_length() if mask else 0


def _walk(code, entry, k):
    """Every later-section address our code reaches from entry (entered from section k): {(from, to): (kind, floor)}.
    floor is the latest section known to be in where the address is reached: k at the entry, then the section of each
    crossing (a gate's section past a gate), so a path that goes on from section 5 into 6 is found too."""
    late, seen, todo = {}, set(), [(entry, k)]
    while todo:
        a, f = todo.pop()
        if (a, f) in seen or not code.placed(a):
            continue
        seen.add((a, f))
        ins = code.at(a)
        if ins is None:
            late[(a, a)] = ('undecodable', f)      # reported as such
            continue
        n, mn, ops = ins
        nxt, tgt = a + n, None
        tm = _TARGET.match(ops)
        if mn in ('call', 'calls', 'jmp', 'bra') or mn in _BCC:
            if ops.startswith('('):          # jmp / calls (aN): not followed (the code block's entries, via xp)
                if mn == 'jmp':
                    continue
            elif tm:
                tgt = int(tm[1], 16)
        for v in _numbers(ops):
            j = section_of(v)
            if code.placed(v) and j and j > f:
                late.setdefault((a, v), ('address', f))
        if tgt is not None:
            j = section_of(tgt)
            if j and j > f:
                g = _gated(code, a)
                if g < j:
                    late.setdefault((a, tgt), (mn, f))
                if code.placed(tgt):
                    todo.append((tgt, max(j, g)))
            elif code.placed(tgt):
                todo.append((tgt, f))
        if mn in _STOP or mn in ('jmp', 'bra'):
            continue
        todo.append((nxt, f))
    return late


def section_order(build, stock):
    """No hook or patch site in sections 1..5 reaches our code or data in a later section, unless behind a SEC_READY
    check or listed in LATE_RELEASED. Follows direct jumps, calls and branches through our code (not jmp / calls
    (aN): the code block's entries, through xp, wait for the half-press load); flags later addresses its operands
    name, and pointers into our later code in the changed bytes of sections 1..5."""
    code = _Code(build)
    m, s = read_main(build), stock_main(stock)
    entries = [(n[1:], a, k) for a, e, n in code.secs
               if n.startswith(HOOK_PREFIX) and (k := section_of(a)) and k <= EARLY_SECTIONS]
    found = []                                                # (entry, later address, what)
    for p0, ln in group(uncovered_positions(changed_runs(m, s), known_intervals(build, m))):
        k = section_of(MAIN_BASE + p0)
        if not k or k > EARLY_SECTIONS:
            continue
        for p in range(max(0, p0 - 6), p0 + ln):
            at = MAIN_BASE + p
            v, = struct.unpack_from('<I', m, p)
            if p + 4 > p0 and code.placed(v) and section_of(v) > k:
                found.append((f'patch site {hx(at)}', k, v, 'holds a pointer to it'))
            d = {0xdc: ('<i', 5), 0xdd: ('<i', 7), 0xcc: ('<h', 3), 0xcd: ('<h', 5)}.get(m[p])
            if d and p + 1 < p0 + ln and p + 1 + struct.calcsize(d[0]) > p0:
                t = (at + struct.unpack_from(d[0], m, p + 1)[0]) & 0xffffffff
                if code.placed(t):
                    entries.append((f'patch site {hx(at)}', t, k))
    for name, a, k in entries:
        for (x, t), (kind, f) in sorted(_walk(code, a, k).items()):
            found.append((name, f, t, f'{kind} at {code.name(x)}'))
    fails = []
    for name, k, t, what in found:
        if what.startswith('undecodable'):
            fails.append(f'{name} (section {k}): {what}, cannot follow it')
            continue
        sym = code.syms.get(max((s for s, n in code.syms.items() if s <= t and not n.startswith('.')), default=-1), '')
        if sym in LATE_RELEASED.get(name, ()):
            continue
        fails.append(f'{name} (past section {k}) reaches {code.name(t)} in section {section_of(t)} ({what}), which is '
                     'loaded later while the camera starts: check SEC_READY first (static_check.py, section order)')
    return fails

INSN_LINE = re.compile(r'^ [a-z][a-z0-9]*(\s|$)')   # an instruction line: one space, then the mnemonic


def comment_swallow(build, stock):
    """An instruction line that starts inside a /* */ comment (a comment opened on the line above and closed after it)
    is not assembled: 2026-11-18 found three (a blt, a bne, a mov) that way. Comment lines here start with ' *' or are
    indented further; a line of one space and a lowercase word inside a comment is flagged."""
    fails = []
    for f in sorted((REPO / 'firmware/src').glob('*.s')):
        inside = False
        for i, line in enumerate(f.read_text().split('\n'), 1):
            if inside and INSN_LINE.match(line):
                fails.append(f'{f.relative_to(REPO)}:{i}: {line.strip()[:60]!r} is inside a comment (not assembled)')
            j = 0
            while True:
                k = line.find('*/' if inside else '/*', j)
                if k < 0:
                    break
                inside, j = not inside, k + 2
    return fails


SET_TWICE = {'LVB', 'LV_RLEN'}       # build.py wants LVB's last value (levelmenu.s); LV_RLEN is used only beside each .set


def set_names(build, stock):
    """A name `.set` to two values in editor.s and the files it includes. The assembler takes it, each use gets the value
    above it, but build.py reads the symbol table, which has only the last one, and hands that to the card's code block:
    2026-12-19, livetone.s's TW_LEN 512 over editor.s's 1648 broke the film reset."""
    values, files = {}, [EDITOR_S]
    for f in files:                         # grows: an included file includes others (level.s: levelmenu.s)
        files += [EDITOR_S.parent / n for n in re.findall(r'^\s*\.include\s+"([^"]+)"', f.read_text(), re.M)
                  if (EDITOR_S.parent / n).is_file()]
    for name, v in re.findall(r'^\s*\.set\s+(\w+)\s*,\s*([^/\n]+)', '\n'.join(f.read_text() for f in files), re.M):
        values.setdefault(name, set()).add(v.strip())
    return [f'{n} is .set to {len(v)} values: {", ".join(sorted(v))}' for n, v in sorted(values.items())
            if len(v) > 1 and n not in SET_TWICE]


COLOUR_AREAS, AREA_BYTES, AREA_CIRCLE = 0x606ba608, 28, 32768      # the stock colour areas: hue start and length first
AREA_OF_SLICE = [0, 6, 1, 7, 2, 8, 3, 9, 4, 10, 5, 11]             # slice (clockwise from Yellow) -> its record
BAR_HUES = 11 * 11 * 3 * 2                                         # hv_s bytes per slice: Hue, Saturation, R G B (s16)
BAR_HUE_OFF = 3                                                    # degrees of the Cb / Cr angle
AREA_STEPS, AREA_GAIN = 0x606d413c, 14                             # per record: -> its Saturation + / - amounts; its gain
TINTS, BAR_TINT_OFF = 12, 3                                        # the tints; degrees of the Cb / Cr angle allowed
SAT_UNIT, BAR_SAT_OFF = 0.00237, 0.03                               # the strength a unit changes (camera photos); allowed


def bar_hues(build, stock):
    """The H / S / L bar shows each colour of the wheel (hv_s at Hue 0, Saturation 0) at the hue where the camera's
    slider acts most: the one start of an area of the other ring inside its own area."""
    secs, d = elf_sections(build / 'p.elf')
    at = symbol(build / 'p.elf', 'hv_s')
    where = [(a, off) for a, size, off in secs.values() if a <= at < a + size]
    if not where:
        return ['hv_s is in no loaded section']
    table = where[0][1] + at - where[0][0]
    m = stock_main(stock)
    area = [struct.unpack_from('<2H', m, COLOUR_AREAS - MAIN_BASE + AREA_BYTES * r) for r in AREA_OF_SLICE]
    fails = []
    for c, (start, length) in enumerate(area):
        peaks = [o for k, (o, _) in enumerate(area) if (k - c) % 2 and (o - start) % AREA_CIRCLE < length]
        r, g, b = struct.unpack_from('<3h', d, table + BAR_HUES * c + 2 * 3 * (5 * 11 + 5))
        shown = math.degrees(math.atan2(.5 * r - .4187 * g - .0813 * b, -.1687 * r - .3313 * g + .5 * b))
        if len(peaks) != 1:
            fails.append(f'slice {c}: {len(peaks)} peaks in the stock table')
        elif abs(off := (shown - peaks[0] * 360 / AREA_CIRCLE + 180) % 360 - 180) > BAR_HUE_OFF:
            fails.append(f'slice {c}: the bar shows a hue {off:+.0f} degrees from where the slider acts most')
    return fails


def bar_saturation(build, stock):
    """The H / S / L bar's colours at Saturation +5 and -5 (hv_s at Hue 0) are as strong, against Saturation 0, as the
    stock firmware's amounts for that colour make them."""
    secs, d = elf_sections(build / 'p.elf')
    at = symbol(build / 'p.elf', 'hv_s')
    where = [(a, off) for a, size, off in secs.values() if a <= at < a + size]
    if not where:
        return ['hv_s is in no loaded section']
    table = where[0][1] + at - where[0][0]
    m = stock_main(stock)

    def strength(c, s):
        r, g, b = struct.unpack_from('<3h', d, table + BAR_HUES * c + 2 * 3 * (5 * 11 + s + 5))
        return math.hypot(.5 * r - .4187 * g - .0813 * b, -.1687 * r - .3313 * g + .5 * b)

    fails = []
    for c, r in enumerate(AREA_OF_SLICE):
        steps, = struct.unpack_from('<I', m, AREA_STEPS - MAIN_BASE + 4 * r)
        gain, = struct.unpack_from('<H', m, COLOUR_AREAS - MAIN_BASE + AREA_BYTES * r + AREA_GAIN)
        for s, amount in zip((5, -5), struct.unpack_from('<2H', m, steps - MAIN_BASE)):
            want = max(0, 1 + (s // 5) * (amount * gain >> 8) * SAT_UNIT)   # no colour is less than grey
            shown = strength(c, s) / strength(c, 0)
            if abs(shown - want) > BAR_SAT_OFF:
                fails.append(f'slice {c}: at Saturation {s:+} the bar shows {shown:.2f} of the colour, the camera {want:.2f}')
    return fails


def bar_tints(build, stock):
    """The Split toning bar shows each tint (hv_tint) at the hue the firmware's curve bend gives a grey (st_k)."""
    secs, d = elf_sections(build / 'p.elf')

    def read(name, fmt):
        at = symbol(build / 'p.elf', name)
        where = [off + at - a for a, size, off in secs.values() if a <= at < a + size]
        return list(struct.iter_unpack(fmt, d[where[0]:where[0] + TINTS * struct.calcsize(fmt)]))

    angle = lambda r, g, b: math.degrees(math.atan2(.5 * r - .4187 * g - .0813 * b, -.1687 * r - .3313 * g + .5 * b))
    fails = []
    for c, (k, (_, b, g, r)) in enumerate(zip(read('st_k', '<3b'), read('hv_tint', '<4B'))):
        if abs(off := (angle(r, g, b) - angle(*k) + 180) % 360 - 180) > BAR_TINT_OFF:
            fails.append(f'tint {c}: the bar shows a hue {off:+.0f} degrees from the tint in the photo')
    return fails


# ---------------------------------------------------------------- arrow lists (#213)

VALIDATOR = 0x6061912c                    # 1712 records {u16 sid, u16 128, u32 list, u32 0, u16 bytes, u16 2}
ARROW_SIDS = (50, 51, 52, 53)
NOT_ON_ARROWS = (682, 3428, 44)           # Keystone Comp., Flicker Scan (an arrow cannot end them), REC (does nothing)
KEPT_ON = {47: 'Fn', 570: 'Delete'}       # their lists keep all three
ARROW_KEPT = (3200, 9, 6, 475, 1356, 266)   # Off, WB, ISO, AE BKT, Focus Stacking, Multiple Exposure


def arrow_lists(build, stock):
    m = read_main(build)
    lists = {}
    for i in range(1712):
        sid, _, ptr, _, size, _ = struct.unpack_from('<HHIIHH', m, VALIDATOR - MAIN_BASE + 20 * i)
        if sid in ARROW_SIDS or sid in KEPT_ON:
            lists[sid] = struct.unpack_from(f'<{size // 2}H', m, ptr - MAIN_BASE)
    fails = []
    for sid in (*ARROW_SIDS, *KEPT_ON):
        if sid not in lists:
            fails.append(f'no validator record for sid {sid}')
    for sid in ARROW_SIDS:
        for c in lists.get(sid, ()):
            if c in NOT_ON_ARROWS:
                fails.append(f'arrow sid {sid} offers {c}, which does not work on an arrow')
        for c in ARROW_KEPT:
            if sid in lists and c not in lists[sid]:
                fails.append(f'arrow sid {sid} lost {c}')
    for sid, name in KEPT_ON.items():
        for c in NOT_ON_ARROWS:
            if sid in lists and c not in lists[sid]:
                fails.append(f'{name} (sid {sid}) lost {c}')
    return fails


ASPECT_STATES = ('safe', 'handled', 'fix', 'check')
ASPECT_OPS = ([bytes([0x2c + r]) for r in range(4)] + [bytes([0x24 + r]) for r in range(4)]     # mov imm16,dN / aN
              + [bytes([0xfa, op + r]) for op in (0xc0, 0xc8, 0xd0, 0xd8) for r in range(4)])         # add / cmp imm16
ASPECT_OPS32 = [bytes([0xfc, 0xcc + r]) for r in range(4)]                                      # mov imm32,dN


def aspect_places(m):
    """{address: number} of each instruction pattern in m that carries Image Aspect's setting or key."""
    out = {}
    for n in (269, 12417):
        for pat in [op + struct.pack('<H', n) for op in ASPECT_OPS] + [op + struct.pack('<I', n) for op in ASPECT_OPS32]:
            i = m.find(pat)
            while i >= 0:
                out[MAIN_BASE + i] = n
                i = m.find(pat, i + 1)
    return out


def aspect_reads(build, stock):
    """#220: every place in the stock firmware that names Image Aspect is in aspect_reads.tsv with a state and a reason."""
    places, listed, fails = aspect_places(stock_main(stock)), {}, []
    for k, line in enumerate(ASPECT_FILE.read_text().splitlines(), 1):
        if line.startswith('#'):
            continue
        f = line.split('\t')
        if len(f) != 4 or f[2] not in ASPECT_STATES or not f[3].strip():
            fails.append(f'{ASPECT_FILE.name}:{k}: not "address, number, {" / ".join(ASPECT_STATES)}, reason"')
            continue
        a = int(f[0], 16)
        if a in listed:
            fails.append(f'{ASPECT_FILE.name}:{k}: {hx(a)} is listed twice')
        listed[a] = int(f[1])
    fails += [f'{hx(a)} names Image Aspect ({n}) and is not in {ASPECT_FILE.name}: read what it does with 5, 6 and 7, '
              'then add it' for a, n in sorted(places.items()) if a not in listed]
    fails += [f'{hx(a)} in {ASPECT_FILE.name} is no place that names {n}' for a, n in sorted(listed.items())
              if places.get(a) != n]
    return fails


CHECKS = {'release-rebuild': release_rebuild, 'hook-list': hook_list, 'hook-sections': hook_sections,
          'changed-bytes': changed_bytes, 'loader-end': loader_end, 'start-up-copy': start_up_copy,
          'section-order': section_order, 'comment-swallow': comment_swallow, 'set-names': set_names, 'bar-hues': bar_hues,
          'bar-saturation': bar_saturation, 'bar-tints': bar_tints,
          'arrow-lists': arrow_lists, 'aspect-reads': aspect_reads}


# ---------------------------------------------------------------- command line

def find_stock(arg):
    for c in (arg, os.environ.get('OM3_STOCK'), *STOCK_CANDIDATES):
        if c and pathlib.Path(c).is_file():
            return pathlib.Path(c)
    sys.exit('no stock firmware found: pass --stock PATH or set OM3_STOCK')


def write_hooks(build, stock):
    hooks, problems = hooks_of(build)
    if problems:
        sys.exit('\n'.join(problems))
    data = {'hooks': {k: {'addr': hx(a), 'len': n} for k, (a, n) in sorted(hooks.items())},
            'patch_sites': site_runs(build, stock)}
    HOOKS_FILE.write_text(json.dumps(data, indent=1) + '\n')
    print(f'wrote {HOOKS_FILE}: {len(hooks)} hooks, {len(data["patch_sites"])} patch sites')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('build', type=pathlib.Path)
    ap.add_argument('--stock')
    ap.add_argument('--all-releases', action='store_true', help='rebuild every release, not only the newest')
    ap.add_argument('--write-hooks', action='store_true', help='rewrite hooks.json from BUILD_DIR')
    a = ap.parse_args()
    stock = find_stock(a.stock)
    if a.write_hooks:
        return write_hooks(a.build, stock)
    bad = 0
    for name, fn in CHECKS.items():
        t0 = time.time()
        try:
            fails = fn(a.build, stock, a.all_releases) if name == 'release-rebuild' else fn(a.build, stock)
        except Skip as e:
            print(f'skip  {name}: {e}')
            continue
        print(f'{"FAIL" if fails else "pass"}  {name} ({time.time() - t0:.1f} s)')
        for f in fails:
            print(f'      {f}')
        bad += bool(fails)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
