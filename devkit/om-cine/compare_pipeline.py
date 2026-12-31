"""Compare the four matched HEVC experiments after strict capture verification."""
import json
from pathlib import Path
import sys
from verify_live import verify


def compare(root):
    runs = []
    for plan, number, model in [('pipe1',1,False), ('pipe6',6,False),
                                ('model1',1,True), ('model6',6,True)]:
        directory = root / ('run-' + plan)
        verify(directory, strict=True)
        report = json.loads((directory/'trace.json').read_text())
        state = json.loads((directory/'pipeline.json').read_text())
        if not (report['probe'] and state['retainRange'] and state['hostGrade'] is model
                and report['menu']['number'] == number and report['count'] == 30):
            raise ValueError(f'Unexpected experiment in {directory}')
        runs.append((state['observations'][1]['profile'], report['log'][1:-1]))
    profiles = [p for p, _ in runs]
    if profiles[:2] != profiles[2:] or profiles[0] == profiles[1]:
        raise ValueError('Expected two distinct, repeatable firmware profiles')
    for i in (0, 2):
        pairs = list(zip(runs[i][1], runs[i+1][1]))
        changes = {k: sum(a[k] != b[k] for a,b in pairs) for k in ('input','center','hash')}
        print('model' if i else 'ungraded', changes)
        if not i and changes['input']:
            raise ValueError('Unmatched control footage')
        if i and (not changes['input'] or not changes['center']):
            raise ValueError('No visible model response on this footage')


if __name__ == '__main__':
    compare(Path(sys.argv[1]))
