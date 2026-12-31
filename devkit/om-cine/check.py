"""Read-only checks for pinned Git objects and optional E147 inputs."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

LOCK = json.loads(Path(__file__).with_name("UPSTREAM.lock.json").read_text())


def verify(path, expected):
    with path.open('rb') as f:
        digest = hashlib.sha256()
        for block in iter(lambda: f.read(1048576), b''):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise ValueError(f"SHA-256 mismatch for {path}")


def check_source(index, directory):
    source = LOCK['sources'][index]
    for item in LOCK['files']:
        if item['source'] != index:
            continue
        obj = source['commit'] + ':' + item['path']
        sha = subprocess.check_output(['git', '-C', directory, 'rev-parse', '--verify', obj],
                                      text=True).strip()
        if sha != item['git_blob']:
            raise ValueError(f"Unexpected object for {obj}")
        print('OK', obj)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', nargs=2, action='append', metavar=('INDEX', 'REPO'))
    parser.add_argument('--stock', type=Path)
    parser.add_argument('--decoded', type=Path)
    args = parser.parse_args()
    if not (args.source or args.stock or args.decoded):
        parser.error('Supply --source, --stock or --decoded')
    for index, directory in args.source or []:
        if index not in map(str, range(len(LOCK['sources']))):
            parser.error('Invalid source index')
        check_source(int(index), directory)
    for path, key in [(args.stock, 'STOCK_SHA'), (args.decoded, 'MAIN_SHA')]:
        if path:
            verify(path, LOCK['firmware'][key])
            print('OK', key)
