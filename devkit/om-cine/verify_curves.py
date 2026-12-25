"""Compare active E147 curve slots to their matching release records."""
import argparse
import json
from pathlib import Path
import struct
import zlib

from verify_live import verify


def expected(bank, curves, film):
    if len(bank) != 1632 or bank[:4] != b'OM3P' or not 1 <= film <= 20:
        raise ValueError('Invalid film bank or number')
    if (len(curves) != 432 or curves[:4] != b'OM3K' or
            struct.unpack_from('<HHIH', curves, 4) not in
            [(v,432,zlib.crc32(curves[12:]),20) for v in (1,2)]):
        raise ValueError('Invalid curve bank')
    pos = 32 + (film-1)*64
    entry = 32 + (film-1)*20
    if struct.unpack_from('<I', curves, entry)[0] != zlib.crc32(bank[pos:pos+64]):
        raise ValueError('Curve record belongs to a different film')
    packed = curves[entry+4:entry+12]
    points = [((packed[i//2] >> (4*(i%2)) & 15) ^ 8)-8 for i in range(15)]
    mix = list(struct.unpack_from('<6b', curves, entry+12))
    if any(abs(v)>7 for v in points+mix):
        raise ValueError('Invalid curve or mix value')
    return {c:points[5*i:5*i+5] for i,c in enumerate('rgb')}, mix


def compare(root, release):
    bank = (release/'LOOKS.BIN').read_bytes()
    curves = (release/'CURVES.BIN').read_bytes()
    reference = None
    for name, film, codec in [('model1',1,'hevc'), ('model-avc',1,'h264'), ('model6',6,'hevc')]:
        folder = root / ('run-' + name)
        verify(folder, strict=True)
        report = json.loads((folder/'trace.json').read_text())
        state = json.loads((folder/'pipeline.json').read_text())
        profile = state['observations'][1]['profile']
        if not (report['probe'] and state['hostGrade'] and report['count']==30
                and report['menu']['number']==film and report['card']['codec']==codec
                and state['retainRange'] == (codec=='hevc') and state['mainHash']):
            raise ValueError(f'Unexpected trial in {name}')
        if (profile['rgb'],profile['mix']) != expected(bank,curves,film):
            raise ValueError(f'Live slot differs from release in {name}')
        record = bank[32+64*(film-1):32+64*film]
        signed = lambda offset: struct.unpack_from('b', record, offset)[0]
        shift = dict(a_b=signed(37),g_m=signed(38)) if record[36]&0x81==1 else None
        if (profile['stockSharpness'] != signed(42) or profile['sharpness'] != signed(52)
                or profile['noiseFilter'] != record[49] or profile['wb'] != shift):
            raise ValueError(f'Sharpness, noise or WB differs from release in {name}')
        frames = report['log'][1:-1]
        if reference is None:
            reference = state['mainHash'], profile, frames
            continue
        image, first, original = reference
        if image != state['mainHash'] or (profile==first) != (film==1):
            raise ValueError('Unexpected build or profile difference')
        changed = {k:sum(a[k]!=b[k] for a,b in zip(original,frames)) for k in ('input','center')}
        print(name, 'vs model1', changed)
        if any((v==0) != (film==1) for v in changed.values()):
            raise ValueError('Unexpected rendered response')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('release',type=Path)
    args = parser.parse_args()
    compare(args.root,args.release)
