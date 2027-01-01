"""Build the E147 sensor logging probe from the pinned Caduceus baseline."""
import argparse
import json
import struct
import subprocess
import tempfile
from pathlib import Path

from build_dial_reapply import BASE, BASELINE
from build_movie_standard import BASE_PACKAGE, CARD_HASHES, read_checked, write_verified_package


# Entry stays in section 1. The writer and cache-line-isolated ring occupy
# unused bytes within the camera-proven part of section 6.
REGIONS = {
    'site': (0x601BA35D, bytes.fromhex('f8 10 3c df f0 14')),
    'entry': (0x6031EF44, 0x6031EFF0),
    'ring': (0x60F59580, 0x60F59800),
    'writer': (0x60F78D40, 0x60F79800),
    'alloc': (0x60F8906A, struct.pack('<I', 9216)),
    'writer_site': (0x60F891B9, bytes.fromhex('dd f0 bb 94 ff f0 18')),
}


def patch_image(main, toolchain):
    toolchain = toolchain.resolve()
    script = 'SECTIONS {\n' + ''.join(
        f'  .sensor_{name} {start:#x} : {{ *(.sensor_{name}) }}\n'
        for name, (start, _) in REGIONS.items()) + '}\nstock_fwrite = 0x608d4da9;\n'
    result = bytearray(main)
    audit = []
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        (work / 'probe.ld').write_text(script)
        source = Path(__file__).with_name('sensor-log.s').resolve()
        subprocess.run([toolchain / 'gas/as-new', '-o', 'probe.o', source], cwd=work, check=True)
        subprocess.run([toolchain / 'ld/ld-new', '-T', 'probe.ld', '-o', 'probe.elf', 'probe.o'],
                       cwd=work, check=True)
        for name, (start, limit) in REGIONS.items():
            path = work / f'{name}.bin'
            subprocess.run([toolchain / 'binutils/objcopy', '-O', 'binary', '-j', f'.sensor_{name}',
                            'probe.elf', path], cwd=work, check=True)
            patch = path.read_bytes()
            if isinstance(limit, int):
                if not 0 < len(patch) <= limit - start:
                    raise ValueError(f'{name} exceeds the proven region')
                expected = b'\xff' * len(patch)
            else:
                expected = limit
                if len(patch) != len(expected):
                    raise ValueError(f'{name} changes the hook length')
            offset = start - BASE
            if main[offset:offset + len(patch)] != expected:
                raise ValueError(f'{name} baseline bytes differ at {start:#x}')
            result[offset:offset + len(patch)] = patch
            audit.append(dict(region=name, start=f'{start:#x}', span=len(patch),
                              changed=sum(a != b for a, b in zip(patch, expected))))
    return result, audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('toolchain', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    baseline = args.baseline
    raw = read_checked(baseline / 'E1479999.BIN', BASE_PACKAGE)
    card = {name: read_checked(baseline / name, digest) for name, digest in CARD_HASHES.items()}
    card['DEBUG.TXT'] = (Path(__file__).resolve().parents[2] / 'debug-log/DEBUG.TXT').read_bytes()
    image = read_checked(baseline / 'main.bin', BASELINE)
    patched, audit = patch_image(image, args.toolchain)
    write_verified_package(raw, card, patched, args.out)
    print(json.dumps(audit, indent=2))


if __name__ == '__main__':
    main()
