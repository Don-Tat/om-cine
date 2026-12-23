"""A/B replay for the pinned E147 emulator only. No camera package is created."""
import argparse
import os
from pathlib import Path
import json
import subprocess
import tempfile

from check import verify
from probe import BASE, TABLE, inspect


def candidate(image):
    inspect('baseline', image)
    original = image.read_bytes()
    trial = bytearray(original)
    offset = TABLE - BASE
    for pos in range(offset, offset + 24, 4):
        trial[pos+2:pos+4] = trial[pos:pos+2]
    if sum(a != b for a, b in zip(original, trial)) != 4:
        raise ValueError('Expected exactly four changed bytes')
    return trial


def validate(rows, trial, reboot):
    hevc = [1, 0 if trial else 254, 9]
    expected = [hevc] if reboot else [[0, 0, 9], hevc, [0, 0, 9], hevc]
    if rows != expected:
        raise ValueError(f'Expected {expected}, observed {rows}')


def run(args):
    verify(args.emu/'src/lab/nav.mjs', 'a3ec086ea0408f39467d6f16954667b14a522e30ffd80ea9b2e7cf6843548590')
    verify(args.emu/'src/lab/play.mjs', '4b9223f144edff3277742e21699c9a2e83da9167698286f7ac1ad3fba288df2b')
    verify(args.driver, '322e0aecb289acdb78ce7e26ffd6943eb555c0bb1f2dd08bc1b38fed09654d1e')
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        image = work/'main.bin'
        inspect('baseline', args.image)
        image.write_bytes(candidate(args.image) if args.trial else args.image.read_bytes())
        driver = work/'session.mjs'
        marker = "  else if (t === 'ncall')"
        hook = """  else if (t === 'cine') {
    const values = () => [2131,1361,1288].map(id => s.get(id));
    const rows = [values()];
    if (!process.env.REBOOT) {
      for (const codec of [1,0,1]) {
        s.set(2131,codec);
        s.idle_slice(lab.lab_time() + 600e6);
        rows.push(values());
      }
    }
    fs.writeFileSync(process.env.REPORT,JSON.stringify(rows));
  }
"""
        source = args.driver.read_text()
        driver.write_text(source.replace(marker, hook + marker))
        env = dict(PATH=os.environ['PATH'], OM_EMU_MODEL='E147', PSET0='1',
                   OM_WORKER_ENTRY='60f890d0', NV_FILE=str(work/'nv.bin'))
        for i in range(2):
            report = work/f'{i}.json'
            env.update(REPORT=str(report), REBOOT='yes' if i else '')
            card = args.card if i == 0 else work/'0.omsd'
            cmd = ['node', driver, args.emu, image, card, work/'boot.json',
                   work/f'{i}.omsd', 'wait wait wait s1 wait wait cine poweroff']
            subprocess.run(cmd, env=env, cwd=work, stdout=subprocess.DEVNULL,
                           check=True, timeout=360)
            rows = json.loads(report.read_text())
            validate(rows, args.trial, i)
            print(rows, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('driver', 'emu', 'image', 'card'):
        parser.add_argument(name, type=lambda path: Path(path).resolve(strict=True))
    parser.add_argument('--trial', action='store_true')
    run(parser.parse_args())
