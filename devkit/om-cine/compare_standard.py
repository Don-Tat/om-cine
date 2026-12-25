"""Compare ungraded standard and COLOR controls across camera codec settings."""
from collections import Counter
import json
from pathlib import Path

from verify_live import verify


def compare(root, prefix):
    source = mode = build = None
    for codec, standard, color in [(0,'standard-avc','pipe-avc'), (1,'standard-hevc','pipe1')]:
        standard = standard.replace('standard',prefix)
        centers = []
        for name in (standard, color):
            path = root / ('run-' + name)
            verify(path, strict=True)
            report = json.loads((path/'trace.json').read_text())
            state = json.loads((path/'pipeline.json').read_text())
            if not state.get('mainHash') or build is not None and state['mainHash'] != build:
                raise ValueError('Missing or mismatched firmware build')
            build = state['mainHash']
            selected = state['observations'][1]['values']
            if (not report['probe'] or state['hostGrade'] or selected[0] != codec
                    or report['count'] != 30 or report['card']['codec'] != 'hevc'):
                raise ValueError(f'Unexpected control in {name}')
            if name == standard:
                if bool(state.get('picker')) != (prefix == 'picker'):
                    raise ValueError('Unexpected picker path')
                if not state.get('standard') or mode is not None and selected[-1] != mode:
                    raise ValueError('Standard picture modes differ')
                mode = selected[-1]
            elif report['menu']['number'] != 1:
                raise ValueError('Expected COLOR film 1')
            frames = report['log'][1:-1]
            hashes = [f['input'] for f in frames]
            if source is not None and hashes != source:
                raise ValueError('Source frames differ')
            source = hashes
            centers.append([f['center'] for f in frames])
            hits = Counter()
            rates = set()
            for row in json.loads((path/'modes.json').read_text()):
                if row['phase'] == 'record':
                    if row['site'] == 'rateSum':
                        rates.add(row['d3'])
                    hits[row['site'],row['caller'],row.get('index'),row.get('lumaDigest')] += row['hits']
            if rates != {75_000_000 if codec else 100_000_000}:
                raise ValueError('Unexpected REC rate estimates')
            print(name, selected, 'REC sites (site, caller, geometry index, luma digest)', dict(hits))
        print(standard, 'changed centers vs COLOR', sum(a != b for a,b in zip(*centers)), '/ 30')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--picker', action='store_true')
    args = parser.parse_args()
    compare(args.root, 'picker' if args.picker else 'standard')
