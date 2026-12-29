"""Build the Movie Creative Dial experiment against the pinned emulator image."""
import argparse
import hashlib
import os
import subprocess
import tempfile
from pathlib import Path


BASE = 0x60021020
BASELINE = '1c27255ce434192b3251a7310240fbc7ee71345dfe232befca201be4e9a73884'
SITE = 0x6109355F
SITE_BYTES = bytes.fromhex('a8 c8 02 cd 13 cc e0 28')
CODE = 0x617E4708
EXT8_END = 0x617E47F0
LINK_SCRIPT = f'''
SECTIONS {{
  .dial_site {SITE:#x} : {{ *(.dial_site) }}
  .dial_code {CODE:#x} : {{ *(.dial_code) }}
}}
stock_dial_check = 0x61090175;
stock_after_check = 0x61093567;
stock_same_family = 0x61093576;
movie_switch = 0xa32d9d0d;
cad_position = 0x60f5d688;
cad_families = 0x60f5d5f0;
cad_mode = 0x60f5d559;
'''


def build(main, toolchain):
    image = bytearray(main.read_bytes())
    if hashlib.sha256(image).hexdigest() != BASELINE:
        raise ValueError('Expected the pinned mac-arm64 E147 image')
    site = SITE - BASE
    code = CODE - BASE
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        source = Path(__file__).with_name('dial-reapply.s').resolve()
        (work / 'dial.ld').write_text(LINK_SCRIPT)
        subprocess.run([toolchain / 'gas/as-new', '-o', 'dial.o', source], cwd=work, check=True)
        subprocess.run([toolchain / 'ld/ld-new', '-T', 'dial.ld', '-o', 'dial.elf', 'dial.o'], cwd=work, check=True)
        for section in ('site', 'code'):
            subprocess.run([toolchain / 'binutils/objcopy', '-O', 'binary', '-j', f'.dial_{section}',
                            'dial.elf', f'{section}.bin'], cwd=work, check=True)
        branch = (work / 'site.bin').read_bytes()
        routine = (work / 'code.bin').read_bytes()
    if len(branch) != len(SITE_BYTES) or image[site:site + len(SITE_BYTES)] != SITE_BYTES:
        raise ValueError('Unexpected Creative Dial hook span')
    if not 0 < len(routine) <= EXT8_END - CODE or image[code:code + len(routine)] != b'\xff' * len(routine):
        raise ValueError('Creative Dial routine must fit in the unused ext8 tail')
    image[site:site + len(branch)] = branch
    image[code:code + len(routine)] = routine
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    parser.add_argument('toolchain', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    image = build(args.image, args.toolchain.resolve())
    with tempfile.NamedTemporaryFile(dir=args.output.parent) as output:
        output.write(image)
        output.flush()
        os.link(output.name, args.output)
    print(hashlib.sha256(image).hexdigest())


if __name__ == '__main__':
    main()
