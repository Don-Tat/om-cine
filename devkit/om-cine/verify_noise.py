"""Check paired REC detail settings and compare their requests and displays."""
import argparse
import json
from pathlib import Path
from verify_live import verify


def check_events(events, expected):
    recording = [e for e in events if e['phase']=='record']
    for site, key, value in [('profileProperty','property',0x9719),
                             ('noiseStore','value',expected),
                             ('noiseRange','fields',[expected,-2,1]),
                             ('noiseDispatch','fields',[expected,-2,1]),
                             ('noiseReturn','result',0)]:
        hits = [e for e in recording if e['site']==site]
        if len(hits)!=1 or hits[0]['hits']!=1 or hits[0][key]!=value:
            raise ValueError(f'Unexpected {site} trace')
        if site=='noiseDispatch' and (hits[0]['destination'],hits[0]['command'])!=(0x2001,16):
            raise ValueError('Unexpected noise destination or command')
        if site=='noiseReturn' and hits[0]['caller']!='60700ff7':
            raise ValueError('Unexpected noise return path')
        if site=='noiseReturn' and hits[0].get('requests')!=[
                dict(task='TAKE_FUNC',name='MOV_COMMAND',queue=0x2001,command=16,
                     sync=True,via='TAKE_FUNC_IMDFUNC',answer='status 0')]:
            raise ValueError('Missing matching simulated MOV_COMMAND acknowledgement')
        if site=='profileProperty' and hits[0]['caller']!='603c803f':
            raise ValueError('Unexpected getter caller')


def check_header(observation, codec):
    props = observation['movieFields'].copy()
    header = bytes(props.pop('header'))
    if (props != dict(bank=1,selector=8,format=8,mode=30) or len(header)!=56
            or header[0]!=8 or header[4]!=8 or header[6:10]!=bytes([30,0,0,0])
            or header[44:46]!=bytes([codec,1])):
        raise ValueError('Unexpected movie packet properties')
    return header


def compare(root):
    baseline = None
    for codec, name in enumerate(('avc','hevc')):
        centers = []
        for level, slot, expected in [('off',3,-2),('high',4,1)]:
            directory = root/f'run-noise-{name}-{level}'
            verify(directory,strict=True)
            state = json.loads((directory/'pipeline.json').read_text())
            report = json.loads((directory/'trace.json').read_text())
            observations = state['observations']
            if [o['stage'] for o in observations]!=['configured','selected','started','lastFrame','standby']:
                raise ValueError('Unexpected movie packet properties')
            headers = [check_header(o,codec) for o in observations]
            selection = observations[1]
            profile = selection['profile'].copy()
            if (not report['probe'] or report['menu']['number']!=1 or report['count']!=30
                    or state['hostGrade'] or state['noiseTrial']!=slot
                    or selection['values']!=[codec,0,9,901,54] or profile.pop('noiseFilter')!=slot):
                raise ValueError('Unexpected noise trial')
            frames = report['log'][1:-1]
            controls = [h[:44]+h[45:] for h in headers],state['mainHash'],profile,[r['input'] for r in frames],report['card']['codec']
            if baseline is not None and baseline!=controls:
                raise ValueError('Unmatched builds, profiles or host inputs')
            baseline = controls
            check_events(json.loads((directory/'modes.json').read_text()),expected)
            centers.append([r['center'] for r in frames])
        print(name,'changed centers',sum(a!=b for a,b in zip(*centers)),'of 30')


def compare_sharpness(root):
    for codec, name in enumerate(('avc','hevc')):
        baseline = None
        for level, sharpness in [('off',-5),('high',2)]:
            directory = root/f'sharpness-{codec}-{level}'
            verify(directory,strict=True)
            state = json.loads((directory/'pipeline.json').read_text())
            report = json.loads((directory/'trace.json').read_text())
            _, selected, started, last, standby = state['observations']
            profiles = [row['profile'].copy() for row in (selected,started,last,standby)]
            if (not report['probe'] or report['menu']['number']!=1 or report['count']!=30
                    or state['hostGrade'] or state['sharpnessTrial']!=sharpness
                    or selected['values']!=[codec,0,9,901,54]
                    or any(profile.pop('sharpness')!=sharpness for profile in profiles)):
                raise ValueError('Unexpected Sharpness trial')
            requests = json.loads((directory/'movie-requests.json').read_text())
            header = check_header(started,codec)
            movie = started['movieRequest']
            if (len(movie['source'])!=64 or len(movie['packet'])!=168 or bytes(movie['packet'][:56])!=header
                    or [row['command'] for row in requests if row['phase'] in ('record','stop')]!=[16,26,17,23]):
                raise ValueError('Unexpected movie start or stop request')
            events = json.loads((directory/'modes.json').read_text())
            sharpness_sites = ('captureSharpness','developSharpness','sharpnessGain',
                               'developmentGate','developmentDispatch')
            if any(event['site'] in sharpness_sites or event.get('property')==0x8119 for event in events):
                raise ValueError('Trace reached a native Sharpness site')
            frames = report['log'][1:-1]
            control = (state['mainHash'],profiles,[check_header(row,codec) for row in state['observations']],
                       movie,requests,[(row['input'],row['center']) for row in frames])
            if baseline is not None and baseline!=control:
                raise ValueError('Sharpness pair differs in the request or display')
            baseline = control
        print(name,'Sharp Off and +2 retained through standby, identical start payloads and 30 centers')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('--sharpness',action='store_true')
    args = parser.parse_args()
    (compare_sharpness if args.sharpness else compare)(args.root)
