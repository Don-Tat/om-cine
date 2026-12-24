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
