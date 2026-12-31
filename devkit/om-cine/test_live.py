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
