"""Check a live.mjs E147 capture, including decoded display frames."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from fractions import Fraction


def validate(report):
    first, *frames, last = report['log']
    rec = report['recording']
    count = report['count']
    if not 2 <= count <= 900 or len(frames) != count:
        raise ValueError('Unexpected sample count')
    if first['label'] != 'before' or last['label'] != 'after':
        raise ValueError('Missing before/after captures')
    if not first['ns'] < rec['t0'] < rec['stopped'] < last['ns']:
        raise ValueError('Recording outside before/after captures')
    restart = report.get('restarted')
    if restart and not rec['stopped'] <= restart['t0'] <= last['ns']:
        raise ValueError('Invalid restart timestamp')
    prev = first['ns']
    for i, row in enumerate(frames):
        if row['index'] != i or row['label'] != f'frame{i}':
            raise ValueError(f'Skipped or repeated input at {i}')
        if not rec['t0'] <= row['ns'] < rec['stopped'] or row['ns'] <= prev:
            raise ValueError(f'Invalid sample time at {i}')
        prev = row['ns']
    if report.get('menu'):
        menu = report['menu']
        index = menu['number'] - 1
        if not 0 <= index < 20 or menu['value'] != 100 + index or menu['events'][-1] != menu['value']:
            raise ValueError('Invalid film selection')
        for stage in ('confirmed', 'atStart', 'atEnd'):
            if menu[stage][index // 5] != index % 5 + 1:
                raise ValueError('Film slot changed during capture')
        if report.get('dialControl') == 'stop-only' and menu.get('afterStop') != menu['atEnd']:
            raise ValueError('Film slots changed at stop')
        grade = frames[0]['film'] if report.get('probe') else menu['name']
        if report.get('probe') and grade not in (None, 'firmware-model'):
            raise ValueError('Unexpected probe grade')
        if not menu['name'] or any(row['film'] != grade for row in frames):
            raise ValueError('Frame grade differs from selection')
    counter = report['counter']
    if len(counter) != count+2 or (count >= 30 and len(set(counter[1:-1])) < 2):
        raise ValueError('Missing or frozen counter region')
    return count


def verify_checkpoints(report, clean):
    entries = report['card']['checkpoints']
    if not entries or entries[-1]['frame'] is not None or entries[-1]['bytes'] != len(clean):
        raise ValueError('Missing final checkpoint')
    prev = 0
    frames = 0
    for checkpoint in entries:
        size = checkpoint['bytes']
        if not prev < size <= len(clean):
            raise ValueError('Checkpoint size did not increase')
        prefix = clean[:size]
        if hashlib.sha256(prefix).hexdigest() != checkpoint['sha256']:
            raise ValueError('Checkpoint differs from completed movie')
        prev = size
        i = checkpoint['frame']
        if i is None:
            if checkpoint is not entries[-1] or checkpoint['ns'] < report['recording']['stopped']:
                raise ValueError('Unexpected finalization time')
            continue
        if not 0 <= i < report['count'] or checkpoint['ns'] != report['log'][i+1]['ns']:
            raise ValueError('Checkpoint outside capture')
        n = int(subprocess.check_output([
            'ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v:0',
            '-show_entries', 'stream=nb_read_frames', '-of', 'csv=p=0', 'pipe:0'
        ], input=prefix))
        if not frames < n <= i + 1:
            raise ValueError('Unexpected checkpoint frame count')
        frames = n
    print(f'{len(entries)-1} in-recording checkpoints verified, last held {frames} frames')


def require_clean_stop(report):
    if 'restarted' not in report or 'commands' not in report:
        raise ValueError('Missing stop evidence. Repeat the recording with the current live.mjs')
    if report['restarted'] is not None or report['commands'] != [30, 31]:
        raise ValueError(f"Expected one REC start and stop, saw {report['commands']}")
    if report['log'][-1]['ns'] - report['recording']['stopped'] < 2_000_000_000:
        raise ValueError('Less than two seconds observed after stop')
    if report.get('dialControl') == 'standard-equal':
        skips = [event for event in report.get('dialEvents', []) if event['stage'] == 'skip897']
        if any((event['position'], event['d0'], event['d2']) != (2, 898, 898) for event in skips):
            raise ValueError('Standard equality guard skipped a different family or position')
        if not any(report['recording']['stopped'] <= event['ns'] <= report['log'][-1]['ns']
                   for event in skips):
            raise ValueError('Standard equality guard was not reached during stop')


def verify_wide(pipeline, frames):
    source = pipeline['source']
    required = dict(codec_name='hevc', profile='Main 10', pix_fmt='yuv420p10le',
                    width=3840, height=2160, color_space='bt2020nc', color_transfer='bt2020-10',
                    color_primaries='bt2020', color_range='pc', avg_frame_rate='24000/1001')
    grouped = pipeline.get('groupBefore') == [1,254,9]
    if not pipeline['hostGrade'] or grouped == pipeline['retainRange'] or any(
            source.get(k) != v for k,v in required.items()):
        raise ValueError('Expected graded Main 10 source')
    verify_loop(pipeline, frames)


def verify_loop(pipeline, frames):
    period = pipeline['available']
    if type(period) is not int or not 2 <= period <= len(frames):
        raise ValueError('Invalid source length')
    if period < len(frames) and not pipeline['loop']:
        raise ValueError('Unannounced source loop')
    if any(row['input'] != frames[i % period]['input'] for i,row in enumerate(frames)):
        raise ValueError('Rendered input changed on replay')


def verify_pipeline(report, pipeline):
    rows = pipeline['observations']
    if [r['stage'] for r in rows] != ['configured','selected','started','lastFrame','standby']:
        raise ValueError('Missing pipeline stages')
    a,b,c,d,e = [r['ns'] for r in rows]
    frames = report['log'][1:-1]
    rec = report['recording']
    if not a < b < rec['t0'] <= c <= frames[0]['ns'] < frames[-1]['ns'] <= d < rec['stopped'] <= e:
        raise ValueError('Invalid pipeline times')
    if pipeline.get('wide'):
        verify_wide(pipeline, frames)
    elif pipeline.get('loop'):
        verify_loop(pipeline, frames)
    grouped = 'groupBefore' in pipeline
    if grouped and (pipeline['retainRange'] or pipeline['groupBefore'] != [1,254,9]):
        raise ValueError('Expected unchanged HEVC range before group selection')
    codec = int(grouped or pipeline['retainRange'])
    menu_codec = 'codecMenu' in pipeline
    if menu_codec:
        hevc = [1, 0 if codec else 254, 9]
        expected = [[0,0,9], hevc, [0,0,9]] + ([hevc] if codec else [])
        if grouped or pipeline['codecMenu'] != expected:
            raise ValueError('Video Codec menu round trip failed')
        if pipeline.get('rangePatch') == 'standard' and (
                pipeline.get('pictureModeMenu') != [[1,255,9], [1,254,9], [1,0,9]]):
            raise ValueError('HEVC Picture Mode menu round trip failed')
    if grouped or menu_codec:
        for row in rows:
            header = row['movieFields']['header']
            if len(header)!=56 or header[14]!=0 or header[44]!=codec:
                raise ValueError('Standard range or movie codec lost')
    if pipeline.get('standard'):
        expected = [codec,0,9]
        mode = rows[1]['values'][-1]
        picker = pipeline.get('picker')
        if picker and (picker['initial'] != rows[0]['values'][-1] or picker['initial'] == mode
                       or 'PICTUREMODE' not in picker['state'] or picker['step'] not in ('left','right')):
            raise ValueError('Standard picker did not change the selection')
        if (report.get('menu') or report.get('control') != 'caduceus-card' or pipeline['hostGrade']
                or rows[0]['values'][:4] != expected+[901] or type(mode) is not int
                or not 0 <= mode < 8 or any(row['values'] != expected+[898,mode]
                    or 'profile' in row for row in rows[1:])):
            raise ValueError('Standard mode or codec not retained')
    else:
        slot = 54 + (report['menu']['number'] - 1)//5
        expected = [codec,0,9,901]
        profile = rows[1]['profile']
        if rows[0]['values'][:4] != expected or not profile or any(
                row['values'] != expected+[slot] or row['profile'] != profile for row in rows[1:]):
            raise ValueError('Codec, range or profile changed')
    if pipeline.get('colorRecordProbe'):
        snapshots = [row['colorRecords'] for row in rows[1:]]
        if any(snapshot != snapshots[0] for snapshot in snapshots[1:]):
            raise ValueError('Film color records changed between selection and standby')
        for record_axis, profile_axis, direction in [('hue','hue',-1), ('light','light',1)]:
            steps = rows[1]['profile'][profile_axis]
            values = snapshots[0][record_axis]
            if len(steps) != 12 or len(values) != 12 or any(
                    ((value > 0)-(value < 0)) != ((step > 0)-(step < 0))*direction
                    for step,value in zip(steps,values)):
                raise ValueError(f'Film color records disagree with {profile_axis} settings')
    grade = 'firmware-model' if pipeline['hostGrade'] else None
    if any(f['film'] != grade or not f['input'] or not f['center'] for f in frames):
        raise ValueError('Missing frame evidence or incorrect host grade')


def verify(directory, strict=False):
    report = json.loads((directory/'trace.json').read_text())
    count = validate(report)
    pipeline = {}
    if report.get('probe'):
        pipeline = json.loads((directory/'pipeline.json').read_text())
        verify_pipeline(report, pipeline)
    files = ['before.png', 'display.mp4', 'after.png']
    if report.get('menu') and report['menu'].get('state') not in ('saved-art','saved-color'):
        files.append('picker.png')
    if 'card' in report:
        clean = (directory/'clean.mp4').read_bytes()
        if hashlib.sha256(clean).hexdigest() != report['card']['sha256']:
            raise ValueError('Clean stream differs from original card readback')
        if not (directory/'movie.omsd').is_file():
            raise ValueError('Missing virtual card')
        if 'checkpoints' in report['card']:
            verify_checkpoints(report, clean)
        files.append('clean.mp4')
    for name in files:
        stream, = json.loads(subprocess.check_output([
            'ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v',
            '-show_entries', 'stream=width,height,nb_read_frames,avg_frame_rate,codec_name,profile,pix_fmt,color_range,color_space,color_transfer,color_primaries',
            '-of', 'json', str(directory/name)]))['streams']
        video = name.endswith('mp4')
        expected = (640, 360) if name == 'clean.mp4' else (900, 600)
        if (stream['width'], stream['height']) != expected:
            raise ValueError(f'Unexpected dimensions in {name}')
        if int(stream['nb_read_frames']) != (count if video else 1):
            raise ValueError(f'Unexpected decoded count in {name}')
        if name == 'clean.mp4':
            codec = report['card'].get('codec', 'h264')
            if pipeline.get('wide') and (codec != 'hevc' or stream.get('color_range') != 'tv'
                    or any(stream.get(k) != 'bt709' for k in ('color_space','color_transfer','color_primaries'))):
                raise ValueError('Expected limited-range BT.709 wide preview')
            if stream['codec_name'] != codec:
                raise ValueError('Unexpected encoder')
            if codec == 'hevc' and (stream['profile'], stream['pix_fmt']) != ('Main 10', 'yuv420p10le'):
                raise ValueError('Expected HEVC Main 10')
        if video and Fraction(stream['avg_frame_rate']) != 15:
            raise ValueError('Unexpected display playback rate')
    print(f'{directory} verified {count} ordered samples and both screen captures')
    if strict:
        require_clean_stop(report)
    elif report.get('restarted'):
        warning = 'New REC interval after stop. Standby unverified.'
        print('WARNING', warning)
    elif 'commands' in report and report['commands'] != [30, 31]:
        print('WARNING Unexpected TAKE_FUNC sequence', report['commands'])


def verify_cycles(report, cycles):
    require_clean_stop(report)
    if len(cycles) != 2:
        raise ValueError('Expected two follow-up recordings')
    previous = report['log'][-1]['ns']
    fixture = cycles[0].get('fixture')
    mapped = fixture in ('mapped', 'art-color')
    alternate = 3 if fixture == 'art-color' else 0
    for cycle, turns in zip(cycles, [[alternate], [1]] if mapped else [[], [0, 1]]):
        if cycle['turns'] != turns or cycle['commands'] != [30, 31] or cycle['restarted']:
            raise ValueError('Unexpected repeat commands or dial sequence')
        if not (previous < cycle['t0'] < cycle['stopped'] <= cycle['observed'] - 2_000_000_000):
            raise ValueError('Repeat interval overlaps or lacks stop observation')
        position = turns[-1] if turns else 1
        requested = {0:988, 1:901, 3:899}[position]
        if mapped:
            film = 1 if position == 1 else 6
            resolved = [e for e in cycle['events'] if e['stage'] == 'mapped' and e['ns'] < cycle['t0']]
            if (cycle.get('fixture') != fixture or cycle.get('filmValue') != 99 + film
                    or not resolved or resolved[-1]['choice'] != 10 + film
                    or resolved[-1]['family'] != 901 or resolved[-1]['position'] != position):
                raise ValueError('Custom dial assignment did not resolve to the expected film')
        elif cycle['slots'] != report['menu']['afterStop']:
            raise ValueError('Film slots changed between takes')
        writes = [e for e in cycle['events'] if e['stage'] == 'set897']
        # REC startup can reapply COLOR after the physical turn back to COLOR.
        families = [e['d2'] for e in writes]
        expected = [{0:988, 1:901, 3:899}[value] for value in turns]
        allowed = [expected, expected + [requested]] if turns else [[]]
        if any(not previous < e['ns'] < cycle['t0'] for e in writes) or families not in allowed:
            raise ValueError('Unexpected dial writes')
        skips = [e for e in cycle['events'] if e['stage'] == 'skip897']
        if not skips or any(not cycle['stopped'] <= e['ns'] <= cycle['observed']
                            or e['d0'] != 901 or e['d2'] != requested or e['position'] != position for e in skips):
            raise ValueError('Missing or misplaced COLOR stop guard')
        previous = cycle['observed']


def verify_movie(directory, card, count):
    path = directory/'clean.mp4'
    clean = path.read_bytes()
    if hashlib.sha256(clean).hexdigest() != card['sha256'] or len(clean) != card['bytes']:
        raise ValueError('Movie differs from virtual card readback')
    stream, = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v',
        '-show_entries', 'stream=codec_name,profile,pix_fmt,width,height,avg_frame_rate,nb_read_frames,start_time,duration',
        '-of', 'json', str(path)]))['streams']
    if (stream['codec_name'] != card['codec'] or int(stream['nb_read_frames']) != count
            or (stream['width'], stream['height']) != (640, 360)
            or Fraction(stream['avg_frame_rate']) != 15 or float(stream['start_time']) != 0
            or abs(float(stream['duration']) - count/15) > 0.00001):
        raise ValueError('Unexpected independent movie metadata')
    if card['codec'] == 'hevc' and (stream['profile'], stream['pix_fmt']) != ('Main 10', 'yuv420p10le'):
        raise ValueError('Expected HEVC Main 10')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(path),'-f','null','-'], check=True)
    return clean


def verify_clips(directory, report, cycles):
    count = report['count']
    verify_movie(directory, report['card'], count)
    if report['menu']['name'] != 'Portra 400':
        raise ValueError('Unexpected initial film')
    cards = [report['card']]
    for number, cycle in enumerate(cycles, 2):
        clip = cycle.get('clip')
        if not clip or len(clip['samples']) != count:
            raise ValueError('Missing encoded take')
        rows = clip['samples']
        film = 'Ektar 100' if number == 2 else 'Portra 400'
        prev = cycle['t0']
        for i, row in enumerate(rows):
            if (row['source'] != (number-1)*count+i or row['film'] != film
                    or not prev < row['ns'] < cycle['stopped']):
                raise ValueError('Invalid source, grade or timing')
            prev = row['ns']
        card = clip['card']
        cards.append(card)
        folder = directory/f'take{number}'
        if not (folder/'movie.omsd').is_file() or len(card['checkpoints']) < 2:
            raise ValueError('Missing repeat snapshot or checkpoints')
        clean = verify_movie(folder, card, count)
        verify_checkpoints(dict(card=card, count=count, log=[{}]+rows, recording=cycle), clean)
    if any(c['path'] != f'DCIM/100OMCIN/OC{i:06}.MP4' or c['codec'] != cards[0]['codec']
           for i,c in enumerate(cards,1)):
        raise ValueError('Unexpected card path or codec')
    print(f'Three independently decoded movies, {count} frames each')


def require_minute(report):
    require_clean_stop(report)
    rec = report['recording']
    if report['count'] != 900 or rec['stopped']-rec['t0'] < 60_000_000_000:
        raise ValueError('Expected one uninterrupted minute of REC and 900 frames')
    if report.get('menu', {}).get('state') != 'SS_MENU_LV/ID_ST_DIRECT_PICTUREMODE_ART':
        raise ValueError('Missing native Movie picker evidence')


def verify_soak(directory):
    report = json.loads((directory/'soak.json').read_text())
    seconds = report.get('seconds', 60)
    if type(seconds) is not int or not 2 <= seconds <= 3600:
        raise ValueError('Unexpected soak duration')
    count = seconds * 15
    report.update(count=count, log=[{}]+[dict(ns=round(i*1e9/15)) for i in range(count)],
                  recording={'stopped': seconds*1_000_000_000})
    if len(report['card']['checkpoints']) < 2:
        raise ValueError('No checkpoint during soak')
    verify_checkpoints(report, verify_movie(directory, report['card'], count))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--soak', action='store_true')
    mode.add_argument('--repeat', action='store_true')
    mode.add_argument('--minute', action='store_true')
    mode.add_argument('--clips', action='store_true')
    parser.add_argument('--strict-stop', action='store_true')
    args = parser.parse_args()
    if args.soak:
        verify_soak(args.directory)
    else:
        verify(args.directory, args.strict_stop or args.repeat or args.clips)
        if args.minute:
            report = json.loads((args.directory/'trace.json').read_text())
            require_minute(report)
            verify_movie(args.directory,report['card'],900)
        if args.repeat or args.clips:
            report = json.loads((args.directory/'trace.json').read_text())
            cycles = json.loads((args.directory/'cycles.json').read_text())
            verify_cycles(report, cycles)
            if args.clips:
                verify_clips(args.directory, report, cycles)
            print('Two further REC cycles verified, including dial turns')
