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


def check_rate(events, codec, rate):
    # The booted caller and isolated setup agree through byte 13.
    # The last two bytes differ, so retain both traces for inspection.
    recording = [e for e in events if e['phase']=='record']
    requests = [e for e in recording if e['site']=='rateRequest']
    lookups = [e for e in recording if e['site']=='rateLookup']
    if (not requests or sum(e['hits'] for e in requests)!=sum(e['hits'] for e in lookups)
            or any(e['value']!=2 for e in lookups)
            or any(e['caller']!='604763f9' or len(e['fields'])!=16
                   or e['fields'][:14]!=rate['input'][:14] for e in requests)
            or rate['input'][11]!=codec or 44 not in rate['readOffsets']
            or rate['bps']!=(75_000_000 if codec else 100_000_000)
            or {e['d3'] for e in recording if e['site']=='rateSum'}!={rate['bps']}):
        raise ValueError('Movie rate trace mismatch')


def compare(root, native=None):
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
            if native is not None:
                key = f'{codec}/898/{mode}'
                group, = (r for r in native['replay'] if r['group']==key)
                if (group['fields']!=state['observations'][2]['movieFields']
                        or [r['state'] for r in group['results']]!=[4,6]):
                    raise ValueError('Mismatched replay')
                events = json.loads((folder/'modes.json').read_text())
                for result in group['results']:
                    check_rate(events,codec,result['rate'])
            print(name, plan, 'mode byte', mode+1, 'codec byte', codec)


if __name__=='__main__':
    compare(Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()) if len(sys.argv)>2 else None)
