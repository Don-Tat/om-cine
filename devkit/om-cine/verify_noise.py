"""Check the ungraded REC Noise Filter matrix and compare display responses."""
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
            if ([o['stage'] for o in observations]!=['configured','selected','started','lastFrame','standby']
                    or any(o.get('movieFields')!=dict(bank=1,selector=8,format=8,mode=30)
                           for o in observations)):
                raise ValueError('Unexpected movie packet properties')
            selection = observations[1]
            profile = selection['profile'].copy()
            if (not report['probe'] or report['menu']['number']!=1 or report['count']!=30
                    or state['hostGrade'] or state['noiseTrial']!=slot
                    or selection['values']!=[codec,0,9,901,54] or profile.pop('noiseFilter')!=slot):
                raise ValueError('Unexpected noise trial')
            frames = report['log'][1:-1]
            controls = state['mainHash'],profile,[r['input'] for r in frames],report['card']['codec']
            if baseline is not None and baseline!=controls:
                raise ValueError('Unmatched builds, profiles or host inputs')
            baseline = controls
            check_events(json.loads((directory/'modes.json').read_text()),expected)
            centers.append([r['center'] for r in frames])
        print(name,'changed centers',sum(a!=b for a,b in zip(*centers)),'of 30')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    compare(parser.parse_args().root)
