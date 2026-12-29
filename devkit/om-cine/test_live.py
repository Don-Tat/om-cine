import unittest

from verify_live import validate


class LiveTests(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(index=i, label=f'frame{i}', ns=i+2) for i in range(30)]
        self.trace = dict(count=30, counter=['idle']+['a']*15+['b']*15+['idle'],
                          recording=dict(t0=1, stopped=32),
                          log=[dict(label='before', ns=0), *self.rows, dict(label='after', ns=33)])

    def test_order(self):
        self.assertEqual(validate(self.trace), 30)
        self.rows[19]['index'] = 20
        with self.assertRaisesRegex(ValueError, 'Skipped'):
            validate(self.trace)

    def test_stop_boundary(self):
        self.rows[-1]['ns'] = 32
        with self.assertRaisesRegex(ValueError, 'time'):
            validate(self.trace)

    def test_frozen_counter(self):
        self.trace['counter'][1:-1] = ['a']*30
        with self.assertRaisesRegex(ValueError, 'frozen'):
            validate(self.trace)

    def test_reject_damaged_checkpoint(self):
        from verify_live import verify_checkpoints
        self.trace['card'] = {'checkpoints': [
            dict(frame=10, ns=12, bytes=1, sha256='bad'),
            dict(frame=None, ns=33, bytes=2, sha256='bad')
        ]}
        with self.assertRaisesRegex(ValueError, 'differs'):
            verify_checkpoints(self.trace, b'ab')

    def test_menu_grade_consistency(self):
        self.trace['menu'] = dict(number=6, name='Ektar 100', value=105, events=[100,105],
                                  confirmed=[0,1,0,0], atStart=[0,1,0,0], atEnd=[0,1,0,0])
        for row in self.rows:
            row['film'] = 'Ektar 100'
        self.assertEqual(validate(self.trace), 30)
        self.trace['dialControl'] = 'stop-only'
        with self.assertRaisesRegex(ValueError, 'slots changed'):
            validate(self.trace)
        self.trace['menu']['afterStop'] = [0,1,0,0]
        self.assertEqual(validate(self.trace), 30)
        self.rows[-1]['film'] = 'Gold 200'
        with self.assertRaisesRegex(ValueError, 'grade'):
            validate(self.trace)
        self.trace['menu']['atEnd'][1] = 0
        with self.assertRaisesRegex(ValueError, 'slot'):
            validate(self.trace)

    def test_restart_is_separate_from_first_take(self):
        self.trace['restarted'] = {'t0': 32.5, 'stopped': None}
        self.assertEqual(validate(self.trace), 30)
        self.trace['restarted']['t0'] = 29
        with self.assertRaisesRegex(ValueError, 'restart'):
            validate(self.trace)

    def test_strict_stop_requires_command_history_and_observation(self):
        from verify_live import require_clean_stop
        with self.assertRaisesRegex(ValueError, 'Missing'):
            require_clean_stop(self.trace)
        self.trace.update(restarted=None, commands=[30, 31])
        with self.assertRaisesRegex(ValueError, 'two seconds'):
            require_clean_stop(self.trace)
        self.trace['log'][-1]['ns'] = 2_000_000_032
        require_clean_stop(self.trace)
        for commands in ([30], [30, 31, 30], [30, 31, 30, 31]):
            self.trace['commands'] = commands
            with self.assertRaisesRegex(ValueError, 'Expected'):
                require_clean_stop(self.trace)
        self.trace.update(commands=[30, 31], restarted={'t0': 33})
        with self.assertRaisesRegex(ValueError, 'Expected'):
            require_clean_stop(self.trace)

    def test_standard_equality_checks_family_and_stop(self):
        from verify_live import require_clean_stop
        self.trace.update(dialControl='standard-equal', restarted=None, commands=[30, 31])
        self.trace['log'][-1]['ns'] = 2_000_000_032
        event = dict(stage='skip897', ns=32, position=2, d0=898, d2=898)
        self.trace['dialEvents'] = [event]
        require_clean_stop(self.trace)
        for changes in (dict(d0=901), dict(d2=901), dict(position=1)):
            self.trace['dialEvents'] = [{**event, **changes}]
            with self.assertRaisesRegex(ValueError, 'different family or position'):
                require_clean_stop(self.trace)
        self.trace['dialEvents'] = [{**event, 'ns': 31}]
        with self.assertRaisesRegex(ValueError, 'reached during stop'):
            require_clean_stop(self.trace)

    def test_repeat_requires_both_stops_and_dial_writes(self):
        from verify_live import verify_cycles
        sec = 10**9
        slots = [1, 0, 0, 0]
        self.trace.update(commands=[30, 31], restarted=None, menu=dict(afterStop=slots))
        self.trace['log'][-1]['ns'] = 3 * sec
        cycles = []
        for start, turns in [(4, []), (12, [0, 1])]:
            events = [dict(stage='set897', d2=v, ns=start*sec-1) for v in ([988, 901] if turns else [])]
            events.append(dict(stage='skip897', ns=(start+4)*sec, d0=901, d2=901, position=1))
            cycles.append(dict(turns=turns, commands=[30, 31], restarted=False,
                               t0=start*sec, stopped=(start+4)*sec, observed=(start+6)*sec,
                               slots=slots, events=events))
        verify_cycles(self.trace, cycles)
        for changes in [dict(commands=[30, 31, 30]), dict(restarted=True), dict(slots=[0]*4),
                        dict(t0=2*sec), dict(events=cycles[1]['events'][1:]),
                        dict(events=cycles[1]['events'][:-1])]:
            with self.assertRaises(ValueError):
                verify_cycles(self.trace, [cycles[0], {**cycles[1], **changes}])

    def test_mapped_repeat_checks_resolved_film_and_active_selection(self):
        from verify_live import verify_cycles
        sec = 10**9
        self.trace.update(commands=[30, 31], restarted=None)
        self.trace['log'][-1]['ns'] = 3 * sec
        cycles = []
        for position, family, film in [(0, 988, 6), (1, 901, 1)]:
            t = (4 + 8*position)*sec
            events = [dict(stage='set897', d2=family, ns=t-2),
                      dict(stage='mapped', position=position, family=901, choice=film+10, ns=t-1),
                      dict(stage='skip897', position=position, d0=901, d2=family, ns=t+4*sec)]
            cycles.append(dict(turns=[position], fixture='mapped', filmValue=99+film,
                               t0=t, stopped=t+4*sec, observed=t+6*sec, commands=[30, 31],
                               restarted=False, events=events))
        verify_cycles(self.trace, cycles)
        with self.assertRaisesRegex(ValueError, 'assignment'):
            verify_cycles(self.trace, [cycles[0], {**cycles[1], 'filmValue':105}])
        cycles[0]['events'][1]['choice'] = 0
        with self.assertRaisesRegex(ValueError, 'assignment'):
            verify_cycles(self.trace, cycles)

    def test_minute_needs_continuous_rec_and_native_picker(self):
        from verify_live import require_minute
        sec = 10**9
        self.trace.update(count=900,commands=[30,31],restarted=None,
                          recording=dict(t0=sec,stopped=61*sec),
                          menu=dict(state='SS_MENU_LV/ID_ST_DIRECT_PICTUREMODE_ART'))
        self.trace['log'][-1]['ns'] = 64*sec
        require_minute(self.trace)
        for change in [dict(count=899),dict(menu={}),dict(commands=[30,31,30]),
                       dict(recording=dict(t0=sec,stopped=61*sec-1))]:
            with self.assertRaises(ValueError):
                require_minute({**self.trace,**change})


class StandardTests(unittest.TestCase):
    def test_retention(self):
        from verify_live import verify_pipeline
        frames = [dict(ns=i, film=None, input='a', center='b') for i in (5, 6)]
        report = dict(control='caduceus-card', recording=dict(t0=3, stopped=8),
                      log=[{}, *frames, {}])
        for codec in (0, 1):
            rows = [dict(stage=stage, ns=t, values=[codec,0,9,898,1]) for stage,t in
                    zip(['configured','selected','started','lastFrame','standby'], [1,2,4,7,9])]
            rows[0]['values'][3] = 901
            state = dict(standard=True, retainRange=bool(codec), hostGrade=False, observations=rows)
            verify_pipeline(report, state)
            if codec:
                group = dict(state, retainRange=False, groupBefore=[1,254,9])
                for row in rows:
                    row['movieFields'] = dict(header=[0]*44+[1]+[0]*11)
                verify_pipeline(report, group)
                menu = dict(state, rangePatch='standard',
                            codecMenu=[[0,0,9],[1,0,9],[0,0,9],[1,0,9]],
                            pictureModeMenu=[[1,255,9],[1,254,9],[1,0,9]])
                verify_pipeline(report, menu)
                with self.assertRaises(ValueError):
                    verify_pipeline(report, dict(menu, pictureModeMenu=[[1,254,9],[1,0,9]]))
                for i in (14,44):
                    rows[2]['movieFields']['header'][i] ^= 1
                    with self.assertRaises(ValueError):
                        verify_pipeline(report, group)
                    with self.assertRaises(ValueError):
                        verify_pipeline(report, menu)
                    rows[2]['movieFields']['header'][i] ^= 1
                with self.assertRaises(ValueError):
                    verify_pipeline(report,dict(group,retainRange=True))
            for index, bad in enumerate([1-codec,254,10,901,2]):
                rows[-1]['values'][index] = bad
                with self.assertRaises(ValueError):
                    verify_pipeline(report, state)
                rows[-1]['values'] = rows[1]['values'].copy()


class CaptureChecks(unittest.TestCase):
    def test_rate_matches_native_request(self):
        from verify_headers import check_rate
        fields = [0]*16
        fields[11] = 1
        rate = dict(input=fields,bps=75_000_000,readOffsets=[44])
        rows = [dict(phase='record',site='rateRequest',caller='604763f9',fields=fields.copy(),hits=1),
                dict(phase='record',site='rateLookup',value=2,hits=1),
                dict(phase='record',site='rateSum',d3=75_000_000,hits=1)]
        check_rate(rows,1,rate)
        rows[0]['fields'][11] = 0
        with self.assertRaises(ValueError):
            check_rate(rows,1,rate)
        rows[0]['fields'][11] = 1
        rows[1]['value'] = 65535
        with self.assertRaises(ValueError):
            check_rate(rows,1,rate)

    def test_movie_header_keeps_mode_and_codec(self):
        from verify_headers import check_pair
        header = bytearray(56)
        header[0] = header[4] = 8
        header[6] = 30
        header[10] = 3
        header[44] = header[45] = 1
        fields = dict(bank=1,selector=8,format=8,mode=30,header=header)
        rows = [dict(stage=stage,values=[1,0,9,898,2],movieFields=fields)
                for stage in ['configured','selected','started','lastFrame','standby']]
        self.assertEqual(len(check_pair(rows,1,2)),4)
        for offset in (10,44):
            header[offset] ^= 1
            with self.assertRaises(ValueError):
                check_pair(rows,1,2)
            header[offset] ^= 1

    def test_noise_store_is_required(self):
        from verify_noise import check_events
        events = [dict(phase='record',hits=1,site='profileProperty',property=0x9719,caller='603c803f'),
                  dict(phase='record',hits=1,site='noiseStore',value=-2),
                  dict(phase='record',hits=1,site='noiseRange',fields=[-2,-2,1]),
                  dict(phase='record',hits=1,site='noiseDispatch',fields=[-2,-2,1],destination=0x2001,command=16),
                  dict(phase='record',hits=1,site='noiseReturn',caller='60700ff7',result=0,
                       requests=[dict(task='TAKE_FUNC',name='MOV_COMMAND',queue=0x2001,command=16,
                                      sync=True,via='TAKE_FUNC_IMDFUNC',answer='status 0')])]
        check_events(events,-2)
        for index, changes in [(-1,dict(requests=[])),(-1,dict(result=1)),(-1,dict(caller='0')),
                               (-2,dict(command=15)),(-2,dict(destination=1)),(-2,dict(fields=[1,-2,1]))]:
            altered = events.copy()
            altered[index] = dict(events[index],**changes)
            with self.assertRaises(ValueError):
                check_events(altered,-2)
        events[2]['fields'][0] = 1
        with self.assertRaisesRegex(ValueError,'noiseRange'):
            check_events(events,-2)

    def test_wide_input_replay(self):
        from verify_live import verify_wide
        source = dict(codec_name='hevc',profile='Main 10',pix_fmt='yuv420p10le',
                      width=3840,height=2160,color_space='bt2020nc',color_transfer='bt2020-10',
                      color_primaries='bt2020',color_range='pc',avg_frame_rate='24000/1001')
        state = dict(source=source,hostGrade=True,retainRange=True,available=2,loop=True)
        frames = [dict(input=v) for v in ['a','b','a']]
        verify_wide(state,frames)
        grouped = dict(state,retainRange=False,groupBefore=[1,254,9])
        verify_wide(grouped,frames)
        for invalid in (dict(grouped,retainRange=True),dict(state,retainRange=False)):
            with self.assertRaisesRegex(ValueError,'Main 10'):
                verify_wide(invalid,frames)
        with self.assertRaisesRegex(ValueError,'loop'):
            verify_wide(dict(state,loop=False),frames)
        with self.assertRaisesRegex(ValueError,'replay'):
            verify_wide(state,frames+[dict(input='a')])
        source['pix_fmt'] = 'yuv420p'
        with self.assertRaisesRegex(ValueError,'Main 10'):
            verify_wide(state,frames)
