#!/usr/bin/env python3
"""Make the OM-3 colour editor SD-card update file from OM's official OM-3 firmware 1.1.

The repository holds no OM Digital Solutions firmware. You supply the official file (or let this script ask OM's
own update server for it with --download); the script checks it byte for byte, applies a release's prebuilt patch
(releases/vX/patch.json: only the bytes this project changes, all of them its own code and hooks), re-encodes the
update package and checks the result against the expected checksum. Pure Python 3.8+, no extra packages.
Without --release it makes the newest version, and when run from a terminal it offers the older ones.

Output, in --out (default "SD card files" in the project folder), all for the SD card:
  DCOLYMP/E1479999.BIN   the modified firmware
  OM3MOD/*.BIN           every card file the release ships (FILMS.BIN and CODE.BIN from v0.41;
                         LOOKS.BIN, CURVES.BIN, ISOLOCK.BIN before;
                         up to v0.28 also GUIDES.BIN, LABELS.BIN, TONES.BIN): keep them with their firmware
  README.txt             the install steps
and next to it, in "Keep on your computer", never for the card:
  restore/E1479999.BIN   the official firmware under the SD-update name, to go back to stock
  VERSION.txt            which version this is
  README.txt             what these are and how to go back to stock
Copy DCOLYMP and OM3MOD to the top of the SD card: that is the whole install.

--sd (when the release folder has sd.json: from v0.42 each release holds both builds, and without --sd the wizard
asks which; v0.41.1-sd, a folder of its own, makes only this): the SD card build instead. The firmware is the
official one plus a small loader only (firmware/sdcard/loader.s); Caduceus itself comes from the card at each
switch-on (OM3MOD/CORE.BIN, OM3MOD/CADUCEUS.BIN, both made here from the official file and the release's patch, and
OM3MOD/SDFULL.BIN). It starts about a second and a half after switch-on. Without the card the camera runs as stock.

With no --stock, it looks for the official file next to this script, in the project folder and in Downloads, and
otherwise asks OM's update server for it (the download is checked byte for byte like a local file).

usage: patch.py [--stock OLY_E_147_1100_0000_0000.BIN | --download] [--release v0.17] [--sd] [--out DIR]
"""
import argparse, hashlib, json, shutil, struct, sys, time
from pathlib import Path
from array import array

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STOCK_NAME = 'OLY_E_147_1100_0000_0000.BIN'           # the name OM's update server gives the 1.1 file
STOCK_NAMES = (STOCK_NAME, 'OLY_E_147_1100_0000_0000_3.BIN')   # the same file under the name earlier downloads used
KEEP_DIR = 'Keep on your computer'
CARD_README = '''Caduceus for OM-3: put the update on the camera

1. Copy the two folders DCOLYMP and OM3MOD to the top of the SD card, next to DCIM.
2. Put the card in the camera (battery fully charged, camera off).
3. Hold the OK button and switch the camera on. A steady light means it is installing (up to 5 minutes): wait.
   A blinking light means it is finished.
4. Switch the camera off, put the card back in your computer and delete DCOLYMP/E1479999.BIN from it.
5. Switch the camera on and half-press the shutter once. Your films load then.

The camera's original firmware is in the folder "Keep on your computer", next to this one. Use it to go back to stock.
Full guide: https://androidfanman.github.io/caduceus-om3/pages/install/
'''
CARD_README_SD = '''Caduceus for OM-3, SD card build: put it on the camera

1. Copy the two folders DCOLYMP and OM3MOD to the top of the SD card, next to DCIM.
2. Put the card in the camera (battery fully charged, camera off).
3. Hold the OK button and switch the camera on. This puts the small SD loader in the camera. A steady light means
   it is installing: wait. A blinking light means it is finished.
4. Switch the camera off, put the card back in your computer and delete DCOLYMP/E1479999.BIN from it.
5. Switch the camera on. Caduceus starts from the card about a second and a half after switch-on: half-press the
   shutter once and your films load. (If you hold the shutter button while switching on, it starts when you let go.)

Speed for safety: only a small loader is flashed. Caduceus itself is in OM3MOD (CORE.BIN, CADUCEUS.BIN, SDFULL.BIN)
and is read at every switch-on. Without the card the camera runs as stock, and a crop (5:4, XPan, 21:9) set then goes
to 4:3 (or take OM3MOD/SDFULL.BIN off the card: Caduceus is then only loaded and checked, not switched on; set
Image Aspect to 4:3 first if a crop is set).
Leave these files on the card. OM3MOD/SDLOAD.TXT is the loader's own log.

The camera's original firmware is in the folder "Keep on your computer", next to this one. Use it to go back to stock.
Full guide: https://androidfanman.github.io/caduceus-om3/pages/install/
'''
KEEP_README = '''Caduceus for OM-3: keep this folder on your computer. Do not copy it to the SD card.

restore/E1479999.BIN  the camera's own firmware (OM-3 firmware 1.1), unchanged.
VERSION.txt           which version of Caduceus you made.

To go back to the camera's own firmware:
1. If Image Aspect is 5:4, XPan or 21:9, set it to 4:3. Do the same in each custom mode that uses one.
2. Copy restore/E1479999.BIN into the DCOLYMP folder on the SD card (make the folder at the top of the card if it
   is not there). Replace the file that is there.
3. Battery fully charged, camera off: hold OK and switch the camera on. Wait until the light blinks.
4. Delete DCOLYMP/E1479999.BIN from the card afterwards.
If the ratio label is blank afterwards, pick a ratio in Shooting Menu 1 > Image Aspect.

Full guide: https://androidfanman.github.io/caduceus-om3/pages/install/#going-back-to-the-cameras-own-firmware
'''
PERM = [1, 3, 0, 2, 6, 4, 7, 5, 11, 10, 9, 8, 13, 14, 12, 15]          # decoded[i] = encoded[PERM[i]] ^ 0xff per 16 B
INV = [PERM.index(i) for i in range(16)]
FLIP = bytes(255 - i for i in range(256))


class Refuse(Exception):
    pass


def shuffle(data, perm):
    out = bytearray(len(data))
    for i, p in enumerate(perm):
        out[i::16] = data[p::16]
    return bytes(out).translate(FLIP)


def decode(enc):
    return shuffle(enc, PERM)


def encode(dec):
    return shuffle(bytes(dec), INV)


def wordsum(b):
    a = array('I'); a.frombytes(bytes(b))
    if sys.byteorder == 'big': a.byteswap()
    return sum(a) & 0xFFFFFFFF


def parse(data):
    comps, pos = [], 0
    while pos < len(data):
        hdr = data[pos:pos + 32]
        if len(hdr) < 32 or hdr[:2] != b'OE':
            raise Refuse(f'not an OM firmware package (bad header at {pos:#x})')
        length = struct.unpack_from('<I', hdr, 12)[0]
        if length % 16 or pos + 64 + length > len(data):
            raise Refuse(f'bad component length at {pos:#x}')
        enc = data[pos + 32:pos + 32 + length]
        trl = data[pos + 32 + length:pos + 64 + length]
        if trl[:28] != hdr[:28]:
            raise Refuse(f'header/trailer mismatch at {pos:#x}')
        comps.append(dict(hdr=hdr, enc=enc, trl=trl))
        pos += 64 + length
    return comps


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fetch_stock(size):
    """Ask OM's update server for the OM-3 firmware, as OM Workspace does. Adapted from Caduceus (cakelesscoder/
    caduceus-ep7, Apache-2.0) fetch_stock(); the OM-3 model code is E147."""
    import urllib.request, xml.etree.ElementTree as ET
    t = time.strftime('%Y%m%d%H%M%S', time.gmtime())
    req = ("<?xml version='1.0' encoding='utf-8'?><firmware_demand><revision>0001</revision>"
           "<mac_address>00-00-00-00-00-00</mac_address><time>" + t + "</time><language>ENU</language>"
           "<application>FWUT</application><type>0000</type><version>00005000</version><os>WIN</os>"
           "<country_code>0001</country_code><hardwares><firmup_mode>0</firmup_mode><hardware_info>"
           "<hard_code>OLYE147000000000</hard_code><firmware_version>00001000</firmware_version>"
           "<serial_no>000000000</serial_no></hardware_info></hardwares></firmware_demand>")
    hdrs = {'User-Agent': 'Olympus', 'Content-Type': 'text/xml; Charset=UTF-8'}
    print('Asking OM Digital Solutions for the OM-3 firmware ...')
    try:
        with urllib.request.urlopen(urllib.request.Request('https://fw01.om-digitalsolutions.net/ww_inform/fcache.do',
                                                           req.encode(), hdrs), timeout=60) as r:
            info = ET.fromstring(r.read()).find('.//firmware_info')
        name = info.findtext('file_name') if info is not None else None
        if name not in STOCK_NAMES:
            raise Refuse(f'OM server offered {name!r}, not {STOCK_NAME} (OM may have released newer firmware, which this '
                         'patch does not support). Download the 1.1 file another way and use --stock FILE.')
        url = info.findtext('url')
        print(f'Downloading {STOCK_NAME} from {url.split("/")[2]}')
        buf = bytearray()
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Olympus'}), timeout=120) as r:
            while True:
                chunk = r.read(1 << 20)
                if not chunk: break
                buf += chunk
                print(f'\r  {len(buf) >> 20} / {size >> 20} MiB', end='', flush=True)
        print()
        return bytes(buf)
    except (OSError, ET.ParseError) as e:
        raise Refuse(f'download failed: {e}. Download {STOCK_NAME} another way and use --stock FILE.')


def find_stock():
    for d in (HERE, ROOT, Path.cwd(), Path.home() / 'Downloads'):
        for n in STOCK_NAMES:
            p = d / n
            if p.is_file():
                return p
    return None


def white_frames(comp, spec):
    """The Frame Art Effect layers made white (frames.py: white outside the stock window, our own JPEG bytes). Only the
    16-byte groups of the changed layers are decoded and re-encoded; the trailer checksum is moved by their sum."""
    sys.path.insert(0, str(HERE))              # Python's embeddable build leaves the script's folder off sys.path
    import frames
    base = int(spec['base'], 16)
    enc, trl = bytearray(comp['enc']), bytearray(comp['trl'])
    def region(o, n):
        lo, hi = o & ~15, (o + n + 15) & ~15
        if hi > len(enc):
            raise Refuse('the frame pictures are not where expected')
        return lo, bytearray(decode(bytes(enc[lo:hi])))
    dlo, d = region(0x400, 16 * 32)
    delta = 0
    for k, w, h, x0, x1, y0, y1 in spec['layers']:
        a, n = struct.unpack_from('<II', d, 0x400 + 16 * k - dlo)
        o = a - base
        lo, reg = region(o, n)
        hd = frames.header(w, h)
        if bytes(reg[o + 0x20 - lo:o + 0x20 - lo + len(hd)]) != hd or any(reg[o - lo:o + 0x20 - lo]):
            raise Refuse(f'frame picture {k} is not the expected one')
        new = frames.layer(w, h, (x0, x1, y0, y1))
        if len(new) > n - 0x20:
            raise Refuse(f'frame picture {k}: no room')
        old = bytes(reg)
        reg[o + 0x20 - lo:o + n - lo] = new + bytes(n - 0x20 - len(new))
        delta += wordsum(reg) - wordsum(old)
        enc[lo:lo + len(reg)] = encode(reg)
    struct.pack_into('<I', trl, 28, (struct.unpack_from('<I', trl, 28)[0] - delta) & 0xFFFFFFFF)
    return comp['hdr'] + bytes(enc) + bytes(trl)


def apply(raw, patch):
    if len(raw) != patch['stock_size'] or sha(raw) != patch['stock_sha256']:
        raise Refuse(f'this is not the official {patch["stock_file"]} (size or SHA-256 differs). '
                     'Only OM-3 firmware 1.1 is supported.')
    comps = parse(raw)
    main = bytearray(decode(comps[0]['enc']))
    if sha(main) != patch['main_sha256_before']:
        raise Refuse('the decoded firmware is not the expected one')
    base = int(patch['main_base'], 16)
    for addr, new in patch['runs']:
        o, b = int(addr, 16) - base, bytes.fromhex(new)
        main[o:o + len(b)] = b
    if sha(main) != patch['main_sha256_after']:
        raise Refuse('internal: patched firmware differs from the expected result')
    hdr, trl = comps[0]['hdr'], bytearray(comps[0]['trl'])
    struct.pack_into('<I', trl, 28, 0)
    struct.pack_into('<I', trl, 28, (-(wordsum(hdr) + wordsum(main) + wordsum(trl))) & 0xFFFFFFFF)
    parts = [hdr + encode(main) + bytes(trl)] + [c['hdr'] + c['enc'] + c['trl'] for c in comps[1:]]
    if 'frames' in patch:                          # v0.20: white Frame layers in the resource component
        k = patch['frames']['component']
        parts[k] = white_frames(comps[k], patch['frames'])
    pkg = b''.join(parts)
    if len(pkg) != len(raw) or sha(pkg) != patch['result_sha256']:
        raise Refuse('internal: the update package does not match the expected SHA-256')
    if decode(parse(pkg)[0]['enc']) != bytes(main):
        raise Refuse('internal: re-encoding check failed')
    return pkg


def sdc_full_text():
    sys.path.insert(0, str(HERE / 'sdcard'))
    import sdcard as sdc
    return sdc.SDFULL_TEXT


def apply_sd(raw, patch, sd):
    """The SD card build (sd.json): the official firmware + the loader, CORE.BIN and CADUCEUS.BIN, each checked
    against the release's sha256 -> (package, CORE.BIN, CADUCEUS.BIN)"""
    sys.path.insert(0, str(HERE / 'sdcard'))
    import sdcard as sdc
    if len(raw) != patch['stock_size'] or sha(raw) != patch['stock_sha256']:
        raise Refuse(f'this is not the official {patch["stock_file"]} (size or SHA-256 differs). '
                     'Only OM-3 firmware 1.1 is supported.')
    comps = parse(raw)
    stock = decode(comps[0]['enc'])
    if sha(stock) != patch['main_sha256_before']:
        raise Refuse('the decoded firmware is not the expected one')
    base = int(patch['main_base'], 16)
    rel = bytearray(stock)
    for addr, new in patch['runs']:
        o, b = int(addr, 16) - base, bytes.fromhex(new)
        rel[o:o + len(b)] = b
    if sha(rel) != patch['main_sha256_after']:
        raise Refuse('internal: patched firmware differs from the expected result')
    cam = sdc.loader_main(stock, sd['loader_runs'])
    if sha(cam) != sd['loader_main_sha256']:
        raise Refuse('internal: the loader firmware differs from the expected result')
    hdr, trl = comps[0]['hdr'], bytearray(comps[0]['trl'])
    struct.pack_into('<I', trl, 28, 0)
    struct.pack_into('<I', trl, 28, (-(wordsum(hdr) + wordsum(cam) + wordsum(trl))) & 0xFFFFFFFF)
    pkg = hdr + encode(cam) + bytes(trl) + b''.join(c['hdr'] + c['enc'] + c['trl'] for c in comps[1:])
    if len(pkg) != len(raw) or sha(pkg) != sd['loader_result_sha256']:
        raise Refuse('internal: the update package does not match the expected SHA-256')
    if decode(parse(pkg)[0]['enc']) != bytes(cam):
        raise Refuse('internal: re-encoding check failed')
    core = sdc.fill_core(bytes.fromhex(sd['core_template']), stock, sd['core_ids_at'], sd['core_ids'])
    if sha(core) != sd['core_sha256']:
        raise Refuse('internal: CORE.BIN does not match the expected SHA-256')
    print('Making CADUCEUS.BIN (Caduceus for the card) ...')
    cad, _ = sdc.caduceus(stock, rel, cam, sd['caduceus_label'].encode('ascii'), fmt=sd.get('caduceus_format', 1),
                          marks=[(int(a, 16), int(w, 16)) for a, w in sd.get('caduceus_marks', [])])
    if sha(cad) != sd['caduceus_sha256']:
        raise Refuse('internal: CADUCEUS.BIN does not match the expected SHA-256')
    return pkg, core, cad


RECENT_RELEASES = 5
CARD_FOLDERS = ('DCOLYMP', 'OM3MOD')
LOOKS_FILE = Path('OM3MOD') / 'LOOKS.BIN'
FILMS_FILE = Path('OM3MOD') / 'FILMS.BIN'          # v0.41: the films' card files in one (card/mkfilms.py)
OWN_PARTS = ('LOOKS.BIN', 'NAMES.BIN', 'FILMISO.BIN')   # the user's own films, their names and ISOs
OLD_CODE = Path('OM3MOD') / 'ISOLOCK.BIN'           # Film ISO's card code up to v0.41-beta9; CODE.BIN from v0.41


def films_parts(data):
    """The parts of a FILMS.BIN ('OMFS' | u16 1 | u16 n | n x {name[12], u32 offset, u32 size} | parts), or None."""
    if len(data) < 8 or data[:4] != b'OMFS' or struct.unpack_from('<HH', data, 4)[0] != 1:
        return None
    n = struct.unpack_from('<H', data, 6)[0]
    if not 1 <= n <= 16 or len(data) < 8 + 20 * n:
        return None
    parts = {}
    for i in range(n):
        name, off, size = struct.unpack_from('<12sII', data, 8 + 20 * i)
        if off + size > len(data):
            return None
        parts[name.rstrip(b'\0').decode('ascii', 'replace')] = data[off:off + size]
    return parts


def films_bin(parts):
    """A FILMS.BIN holding parts (name -> bytes), as card/mkfilms.py makes it."""
    head = 8 + 20 * len(parts)
    body, table, off = b'', b'', head
    for name, data in parts.items():
        table += struct.pack('<12sII', name.encode('ascii'), off, len(data))
        pad = (-len(data)) % 4
        body += data + bytes(pad)
        off += len(data) + pad
    return b'OMFS' + struct.pack('<HH', 1, len(parts)) + table + body


def card_films(card):
    """The card's own films, as the camera reads them: each of OWN_PARTS from the card's FILMS.BIN, else its own file."""
    own = {}
    if (card / FILMS_FILE).is_file():
        own = {k: v for k, v in (films_parts((card / FILMS_FILE).read_bytes()) or {}).items() if k in OWN_PARTS}
    for n in OWN_PARTS:
        f = card / 'OM3MOD' / n
        if n not in own and f.is_file():
            own[n] = f.read_bytes()
    return own


def card_candidates():
    """SD cards that are plugged in: a drive or mount holding a DCIM folder, looked for at the usual places only."""
    if sys.platform == 'win32':
        roots = [Path(f'{c}:\\') for c in 'DEFGHIJKLMNOPQRSTUVWXYZ']
    elif sys.platform == 'darwin':
        roots = list(Path('/Volumes').glob('*'))
    else:
        user = Path.home().name
        roots = [m for pat in (f'/media/{user}/*', f'/run/media/{user}/*', '/media/*', '/mnt/*') for m in Path('/').glob(pat[1:])]
    found = []
    for r in roots:
        try:
            if (r / 'DCIM').is_dir() and r not in found:
                found.append(r)
        except OSError:
            pass
    return found


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def copy_to_card(out, card, skip=()):
    """Copy DCOLYMP and OM3MOD from the SD card files folder onto the card (DCIM is never touched; files whose path
    relative to out is in skip are left alone), then read every copied file back and compare its sha256. Returns the
    files that did not match."""
    bad = []
    for folder in CARD_FOLDERS:
        for src in sorted((out / folder).rglob('*')):
            if not src.is_file() or src.relative_to(out) in skip:
                continue
            dst = card / src.relative_to(out)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            if sha256_file(dst) != sha256_file(src):
                bad.append(dst)
    return bad


def tidy_card(card):
    """After FILMS.BIN went on the card: take off the separate files it now holds (the camera reads its parts first)
    and Film ISO's old code file ISOLOCK.BIN (CODE.BIN replaces it)."""
    held = films_parts((card / FILMS_FILE).read_bytes()) or {}
    gone = [card / 'OM3MOD' / n for n in held if (card / 'OM3MOD' / n).is_file()]
    if (card / OLD_CODE).is_file():
        gone.append(card / OLD_CODE)
    for f in gone:
        f.unlink()
    if gone:
        print('  Removed from OM3MOD (now in FILMS.BIN, or replaced by CODE.BIN): ' + ', '.join(f.name for f in gone))


def ask(question, default=''):
    try:
        return input(question).strip() or default
    except EOFError:
        return default


def offer_card(out, card_arg):
    """The wizard's last step. Opt-in: nothing is written to a card unless the user types y (or gives --card)."""
    if card_arg:
        card = Path(card_arg).expanduser()
    elif sys.stdin.isatty():
        if ask('\nCopy the files to the SD card now? Put the card in the computer first. [y/N]: ').lower() not in ('y', 'yes'):
            return
        cards = card_candidates()
        if not cards:
            card = ask('No SD card found (a drive with a DCIM folder). Type its path, or press Enter to copy by hand: ')
            if not card:
                return
            card = Path(card.strip().strip('"\'')).expanduser()
        elif len(cards) == 1:
            card = cards[0]
        else:
            for i, c in enumerate(cards, 1):
                print(f'  {i}) {c}')
            n = ask(f'Which one? [1-{len(cards)}]: ')
            if not n.isdigit() or not 1 <= int(n) <= len(cards):
                print('Skipped: copy the folders by hand.')
                return
            card = cards[int(n) - 1]
    else:
        return
    if not (card / 'DCIM').is_dir():
        print(f'Skipped: {card} has no DCIM folder, so it does not look like the camera\'s card. Copy the folders by hand.')
        return
    skip, films = (), None
    if (out / FILMS_FILE).is_file():
        own = card_films(card)
        if 'LOOKS.BIN' in own:
            if not sys.stdin.isatty() or ask('The card already has your films. Replace them with this version\'s films? [y/N]: ').lower() not in ('y', 'yes'):
                rel = films_parts((out / FILMS_FILE).read_bytes()) or {}
                films = films_bin({**own, **{k: v for k, v in rel.items() if k not in OWN_PARTS}})
                skip = (FILMS_FILE,)
                print('  Kept the card\'s own films (in FILMS.BIN, with this version\'s curves).')
    elif (out / LOOKS_FILE).is_file() and (card / LOOKS_FILE).is_file():
        if not sys.stdin.isatty():
            skip = (LOOKS_FILE,)
        elif ask('The card already has OM3MOD/LOOKS.BIN (your films). Replace it with this version\'s films? [y/N]: ').lower() not in ('y', 'yes'):
            skip = (LOOKS_FILE,)
        if skip:
            print('  Kept the card\'s own LOOKS.BIN.')
    try:
        bad = copy_to_card(out, card, skip)
        if films is not None:
            (card / FILMS_FILE).write_bytes(films)
            if hashlib.sha256((card / FILMS_FILE).read_bytes()).digest() != hashlib.sha256(films).digest():
                bad.append(card / FILMS_FILE)
        if (out / FILMS_FILE).is_file() and not bad:
            tidy_card(card)
    except OSError as e:
        print(f'Could not copy to {card}: {e}\n  Copy the folders by hand.')
        return
    if bad:
        print('Some files did not copy correctly: ' + ', '.join(str(b) for b in bad) + '\n  Try again, or copy the folders by hand.')
    else:
        print(f'Copied DCOLYMP and OM3MOD to {card} and checked every file. Eject the card properly before taking it out.')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--stock', help=f'the official {STOCK_NAME}')
    ap.add_argument('--download', action='store_true', help="ask OM's update server for the official file")
    def vkey(v):                                   # v0.28-alpha: a test version sorts before its release v0.28
        num, _, pre = v.lstrip('v').partition('-')
        return [int(x) for x in num.split('.')], pre == '', pre
    rels = sorted((d.name for d in (ROOT / 'releases').iterdir() if (d / 'patch.json').is_file()), key=vkey)
    ap.add_argument('--release', choices=rels, help='version to make (default: the newest, ' + rels[-1] + ')')
    ap.add_argument('--out', default=str(ROOT / 'SD card files'))
    ap.add_argument('--card', help='an SD card (its top folder): copy DCOLYMP and OM3MOD onto it after building')
    ap.add_argument('--sd', action='store_true', help='the SD card build (a release with sd.json): only a small loader is flashed')
    a = ap.parse_args()
    rel = a.release
    if not rel:
        rel = rels[-1]
        if len(rels) > 1 and sys.stdin.isatty():
            recent = list(reversed(rels))[:RECENT_RELEASES]
            print('Caduceus for OM-3: which version?')
            for i, v in enumerate(recent, 1):
                print(f'  {i}) {v}' + ('  (newest)' if i == 1 else ''))
            ans = ask('Press Enter for the newest, or type a number (an older version: type its name): ')
            if ans.isdigit() and 1 <= int(ans) <= len(recent):
                rel = recent[int(ans) - 1]
            elif ans:
                ans = ans if ans.startswith('v') else 'v' + ans
                if ans not in rels:
                    print(f'Stopped: there is no release {ans} (choose from {", ".join(recent)}, or an older one from releases/).')
                    return 1
                rel = ans
    rdir = ROOT / 'releases' / rel
    patch = json.loads((rdir / 'patch.json').read_text())
    sd = json.loads((rdir / 'sd.json').read_text()) if (rdir / 'sd.json').is_file() else None
    if rel.endswith('-sd'):                        # an SD card release (releases/vX-sd: sd.json + the release's
        a.sd = True                                # patch.json): the SD card build only, no question
    if a.sd and not sd:
        print(f'Stopped: {rel} has no SD card build (choose a release that has one, for example v0.41.1-sd).')
        return 1
    if sd and not a.sd and sys.stdin.isatty():
        print('Which build?')
        print('  1) Firmware build: everything in the camera, starts at once  (the usual one)')
        print('  2) SD card build: only a small loader in the camera, Caduceus from the card; starts about 1.5 s after')
        print('     switch-on, and without the card the camera runs as stock')
        a.sd = ask('Press Enter for 1, or type 2: ') == '2'
    sd = sd if a.sd else None
    print(f'{patch["name"]} ({patch["version"]})' + (', SD card build' if sd else ''))
    try:
        if a.stock:
            raw = Path(a.stock).read_bytes()
        elif a.download:
            raw = fetch_stock(patch['stock_size'])
        else:
            p = find_stock()
            if p:
                print(f'Using {p}')
                raw = p.read_bytes()
            else:
                print(f'{STOCK_NAME} is not next to this script or in Downloads, so asking OM for it.')
                try:
                    raw = fetch_stock(patch['stock_size'])
                except Refuse as e:
                    raise Refuse(f'{e}\nPut {STOCK_NAME} (OM-3 firmware 1.1) next to this script or in Downloads '
                                 'and run it again.')
                try:                                   # keep a copy so the next run doesn't download again
                    (ROOT / STOCK_NAME).write_bytes(raw)
                except OSError:
                    pass
        if sd:
            pkg, core, cad = apply_sd(raw, patch, sd)
        else:
            pkg = apply(raw, patch)
    except Refuse as e:
        print('Stopped:', e)
        return 1
    out = Path(a.out)
    cards = sorted(f.name for f in rdir.glob('*.BIN'))
    keep = out.parent / KEEP_DIR
    for d in (out / 'DCOLYMP', keep / 'restore') + ((out / 'OM3MOD',) if cards else ()):
        d.mkdir(parents=True, exist_ok=True)
    (out / 'DCOLYMP' / 'E1479999.BIN').write_bytes(pkg)
    (keep / 'restore' / 'E1479999.BIN').write_bytes(raw)
    for name in cards:
        shutil.copyfile(rdir / name, out / 'OM3MOD' / name)
    if sd:
        (out / 'OM3MOD').mkdir(parents=True, exist_ok=True)
        (out / 'OM3MOD' / 'CORE.BIN').write_bytes(core)
        (out / 'OM3MOD' / 'CADUCEUS.BIN').write_bytes(cad)
        (out / 'OM3MOD' / 'SDFULL.BIN').write_bytes(sdc_full_text())
    (out / 'README.txt').write_text(CARD_README_SD if sd else CARD_README)
    (keep / 'README.txt').write_text(KEEP_README)
    (keep / 'VERSION.txt').write_text(f'{patch["name"]} {patch["version"]}' + (' (SD card build)' if sd else '') + '\n')
    print(f'Done ({patch["version"]}): {out}')
    print('  Copy the folders DCOLYMP and OM3MOD to the top of the SD card, next to DCIM.')
    print('  Then hold OK while turning the camera on. There is nothing else to download.')
    print(f'  Not for the card: {keep}')
    print('  Keep that folder on your computer. It holds the official firmware, to go back to stock.')
    offer_card(out, a.card)
    return 0


if __name__ == '__main__':
    sys.exit(main())
