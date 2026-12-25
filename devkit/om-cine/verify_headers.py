"""Compare stock movie packer headers across two standard modes and both codecs."""
import json
import sys
from pathlib import Path

from verify_live import verify
from verify_noise import check_header


def check_pair(rows, codec, mode):
    if [row['stage'] for row in rows] != ['configured','selected','started','lastFrame','standby']:
        raise ValueError('Incomplete recording checkpoints')
    headers = []
    for row in rows[1:]:
        header = check_header(row, codec)
        if row['values'] != [codec,0,9,898,mode] or header[10] != mode+1:
            raise ValueError('Standard picture mode mismatch')
        headers.append(header[:10]+header[11:44]+header[45:])
    return headers


def compare(root):
    baseline = None
    for codec, name in enumerate(('avc','hevc')):
        for mode, plan in enumerate(('standard','picker'),1):
            folder = root/f'run-{plan}-{name}'
            verify(folder,strict=True)
            state = json.loads((folder/'pipeline.json').read_text())
            report = json.loads((folder/'trace.json').read_text())
            if (not state['standard'] or state['hostGrade'] or not report['probe']
                    or bool(state.get('picker')) != (mode==2) or report['count'] != 30
                    or state['retainRange'] != bool(codec)):
                raise ValueError('Unexpected standard control')
            controls = (state['mainHash'], [r['input'] for r in report['log'][1:-1]],
                        check_pair(state['observations'],codec,mode))
            if baseline is not None and controls != baseline:
                raise ValueError('Build, input or other header bytes differ')
            baseline = controls
            print(name, plan, 'mode byte', mode+1, 'codec byte', codec)


if __name__=='__main__':
    compare(Path(sys.argv[1]))
