import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import disk_alert as alarm


class DiskAlarmTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name) / 'state'
        self.calls = []
        self.config = {'sender': 'fixture', 'source': 'fixture-disk',
                       'name': 'Fixture', 'notify_operator': True}

    def send(self, *args):
        self.calls.append(args)
        return {'state': 'accepted'}

    def check(self, percent, send=None):
        return alarm.check(self.config, self.directory,
                           lambda mount: {'percent': percent, 'available_bytes': 4096},
                           send or self.send)

    def test_warning_escalation_hysteresis_recovery_and_new_episode(self):
        self.assertIsNone(self.check(74.99)['event'])
        self.assertEqual(self.check(75)['event'], 'warning')
        self.assertIsNone(self.check(79.99)['event'])
        self.assertEqual(self.check(80)['event'], 'critical')
        self.assertIsNone(self.check(76)['event'])
        self.assertIsNone(self.check(70.01)['event'])
        self.assertEqual(self.check(70)['event'], 'recovered')
        self.assertIsNone(self.check(69)['event'])
        self.assertEqual(self.check(75)['event'], 'warning')
        self.assertEqual(len(self.calls), 8)
        keys = [x[2] for x in self.calls[::2]]
        self.assertEqual(len(set(keys)), 4)

    def test_initial_critical_sends_one_event_not_two(self):
        self.assertEqual(self.check(95)['event'], 'critical')
        self.assertIsNone(self.check(96)['event'])
        self.assertEqual([x[1] for x in self.calls], ['agent', 'operator'])

    def test_failed_and_uncertain_delivery_are_not_replayed(self):
        def failed(*args):
            self.calls.append(args)
            return {'state': 'uncertain-timeout-no-auto-retry'}
        self.check(75, failed)
        self.check(77, failed)
        self.assertEqual(len(self.calls), 2)
        state = json.loads((self.directory / 'state.json').read_text())
        self.assertEqual(state['events'][0]['deliveries']['operator']['state'],
                         'uncertain-timeout-no-auto-retry')

    def test_crash_after_durable_attempt_does_not_replay(self):
        def crash(*args):
            raise RuntimeError('simulated process death at boundary')
        with self.assertRaises(RuntimeError):
            self.check(75, crash)
        self.assertIsNone(self.check(76)['event'])
        self.assertEqual(self.calls, [])
        state = json.loads((self.directory / 'state.json').read_text())
        self.assertEqual(state['events'][0]['deliveries']['agent']['state'],
                         'attempted-outcome-unknown-no-auto-retry')

    def test_operator_route_requires_explicit_configuration(self):
        self.config['notify_operator'] = False
        self.check(75)
        self.assertEqual([x[1] for x in self.calls], ['agent'])

    def test_symlink_state_refused_and_target_preserved(self):
        self.directory.mkdir(mode=0o700)
        target = Path(self.temp.name) / 'keep'
        target.write_text('keep')
        (self.directory / 'state.json').symlink_to(target)
        with self.assertRaises(ValueError):
            self.check(90)
        self.assertEqual(target.read_text(), 'keep')
        self.assertEqual(self.calls, [])

    def test_corrupt_state_refuses_without_a_fresh_notification(self):
        self.check(74)
        (self.directory / 'state.json').write_text('broken')
        with self.assertRaises(ValueError):
            self.check(95)
        self.assertEqual(self.calls, [])

    def test_invalid_thresholds_and_measurements_refuse(self):
        self.config['warning_percent'] = 90
        with self.assertRaises(ValueError):
            self.check(75)
        self.config.pop('warning_percent')
        for value in [float('nan'), float('inf'), -1, 101]:
            with self.assertRaises(ValueError):
                self.check(value)
        self.assertEqual(self.calls, [])

    def test_usage_matches_df_available_space_semantics(self):
        v = SimpleNamespace(f_blocks=100, f_bfree=30, f_bavail=20, f_frsize=4096)
        with patch.object(alarm.os, 'statvfs', return_value=v):
            result = alarm.sample('/')
        self.assertAlmostEqual(result['percent'], 7000 / 90)
        self.assertEqual(result['available_bytes'], 20 * 4096)

    def test_notification_routes_and_receipt(self):
        receipt = '00000000-0000-4000-8000-000000000001'
        result = SimpleNamespace(returncode=0, stderr='MESSAGE-ID: ' + receipt)
        with patch.object(alarm.subprocess, 'run', return_value=result) as run:
            observed = alarm.notify('fixture', 'operator', 'stable-event', 'title', 'body', 'source')
            self.assertEqual(observed['message_id'], receipt)
            args = run.call_args.args[0]
            self.assertEqual(args[-5:], ['--idempotency-key', 'stable-event', 'sonny', 'title', 'body'])
            alarm.notify('fixture', 'agent', 'stable-event', 'title', 'body', 'source')
            self.assertEqual(run.call_args.kwargs['input'], 'body')


if __name__ == '__main__':
    unittest.main()
