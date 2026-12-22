import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from test_update_discord import setup

TOKEN = 'fixture-staged-discord-token-not-a-real-credential'
APP = '777777777777777'


class EnrollmentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.config = self.root / 'config'
        (self.config / 'agents').mkdir(parents=True)
        self.units = self.root / 'units'
        self.units.mkdir()
        (self.units / 'freq-discord@.service').touch()
        (self.root / 'discord-venv/bin').mkdir(parents=True)
        (self.root / 'discord-venv/bin/python').touch()
        self.reference = dict(user_id=111111111111111, guild_id=222222222222222,
                              channel_id=333333333333333, application_id=666666666666666,
                              coms_root='/fixture/coms', outbox='/fixture/outbox', dev_msg='/fixture/bin/dev-msg')
        (self.config / 'agents/reference.json').write_text(json.dumps(self.reference))
        self.staged = self.config / 'example-token.pending'
        self.staged.write_text(TOKEN + '\n')
        self.staged.chmod(0o600)
        self.api = {
            'users/@me': dict(id=APP, bot=True, username='Example (AI-box)'),
            'oauth2/applications/@me': dict(id=APP, name='Example', owner={'id': '111111111111111'}, flags=1 << 19),
            'channels/333333333333333': dict(guild_id='222222222222222', permission_overwrites=[
                dict(id='222222222222222', type=0, deny='117824', allow='0'),
                dict(id=APP, type=1, deny='0', allow='117824')]),
            'guilds/222222222222222/members/' + APP: dict(roles=[]),
            'guilds/222222222222222/roles': [dict(id='222222222222222', permissions='0')],
        }
        self.patches = [patch.object(setup, 'CONFIG', self.config), patch.object(setup, 'ROOT', self.root),
                        patch.object(setup, 'UNIT_ROOT', self.units)]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def exercise(self, control=False, fail_cutover=False):
        writes, calls = [], []
        def atomic(path, data, mode, gid=0):
            writes.append((path, data, mode, gid))
            path.write_text(data)
            path.chmod(mode)
        def run(*args):
            calls.append(args)
            if fail_cutover and args[-1] == '--hold-existing':
                raise RuntimeError('fixture cutover failure')
        with patch.object(setup, 'secure_directory'), \
             patch.object(setup, 'read_private', side_effect=lambda path, token=False: path.read_text()), \
             patch.object(setup, 'discord_get', side_effect=lambda route, token: self.api[route]), \
             patch.object(setup, 'atomic', side_effect=atomic), \
             patch.object(setup, 'run', side_effect=run), \
             patch.object(setup.grp, 'getgrnam') as group, contextlib.redirect_stdout(io.StringIO()) as output:
            group.return_value.gr_gid = 123
            setup._apply_staged('example', 'reference', control)
        return writes, calls, output.getvalue()

    def test_qualified_member_override_enrolls_only_new_agent_without_secret_arguments(self):
        writes, calls, output = self.exercise()
        config = json.loads((self.config / 'agents/example.json').read_text())
        self.assertEqual(config['application_id'], int(APP))
        self.assertEqual(config['channel_id'], self.reference['channel_id'])
        self.assertFalse(config['control_only'])
        self.assertFalse(config['group_router'])
        self.assertFalse(config['fleet_controls'])
        self.assertTrue(config['cutover_enrolled'])
        self.assertLess(next(i for i, call in enumerate(calls) if call[-1] == '--hold-existing'),
                        calls.index(('systemctl', 'enable', '--now', 'freq-discord@example.service')))
        self.assertFalse(self.staged.exists())
        self.assertEqual((self.config / 'agents/example.token').stat().st_mode & 0o777, 0o600)
        self.assertEqual((self.config / 'agents/example.json').stat().st_mode & 0o777, 0o640)
        self.assertNotIn(TOKEN, output)
        self.assertNotIn(TOKEN, str(calls))
        self.assertEqual(json.loads((self.config / 'agents/reference.json').read_text()), self.reference)

    def test_control_profile_has_no_agent_outbox_enrollment_or_linux_account_operation(self):
        writes, calls, output = self.exercise(control=True)
        config = json.loads((self.config / 'agents/example.json').read_text())
        self.assertTrue(config['control_only'] and config['group_router'] and config['fleet_controls'])
        self.assertFalse(any(call[-1] == '--hold-existing' or call[0] in ('useradd', 'usermod') for call in calls))
        self.assertTrue(all('freq-discord.service' not in call for call in calls))

    def test_wrong_owner_intent_missing_member_permission_and_duplicate_app_fail_before_writes(self):
        cases = ('owner', 'intent', 'permissions', 'duplicate')
        original = json.loads(json.dumps(self.api))
        for case in cases:
            with self.subTest(case=case):
                self.api = json.loads(json.dumps(original))
                (self.config / 'agents/reference.json').write_text(json.dumps(self.reference))
                if case == 'owner':
                    self.api['oauth2/applications/@me']['owner']['id'] = '999999999999999'
                elif case == 'intent':
                    self.api['oauth2/applications/@me']['flags'] = 0
                elif case == 'permissions':
                    self.api['channels/333333333333333']['permission_overwrites'].pop()
                else:
                    ref = dict(self.reference, application_id=int(APP))
                    (self.config / 'agents/reference.json').write_text(json.dumps(ref))
                with self.assertRaises(RuntimeError):
                    self.exercise()
                self.assertFalse((self.config / 'agents/example.json').exists())
                self.assertFalse((self.config / 'agents/example.token').exists())
                self.assertTrue(self.staged.exists())

    def test_explicit_expected_app_handles_different_profile_name_without_relaxing_identity(self):
        with patch.object(setup, 'read_private', side_effect=lambda path, token=False: path.read_text()), \
             patch.object(setup, 'discord_get', side_effect=lambda route, token: self.api[route]):
            self.assertEqual(setup.qualify_staged('separate-control', self.reference, TOKEN, APP), int(APP))
            with self.assertRaisesRegex(RuntimeError, 'expected application'):
                setup.qualify_staged('separate-control', self.reference, TOKEN, '888888888888888')

    def test_second_coordinator_refused_before_new_profile_writes(self):
        ref = dict(self.reference, control_only=True, group_router=True, fleet_controls=True)
        (self.config / 'agents/reference.json').write_text(json.dumps(ref))
        with self.assertRaisesRegex(RuntimeError, 'already exists'):
            self.exercise(control=True)
        self.assertFalse((self.config / 'agents/example.json').exists())
        self.assertTrue(self.staged.exists())

    def test_failed_cutover_keeps_staged_recovery_and_never_enables(self):
        with self.assertRaisesRegex(RuntimeError, 'cutover failure'):
            self.exercise(fail_cutover=True)
        self.assertTrue(self.staged.exists())
        self.assertFalse(json.loads((self.config / 'agents/example.json').read_text())['cutover_enrolled'])

    def test_stage_refuses_nonterminal_and_existing_input_without_prompt_or_network(self):
        self.staged.unlink()
        with patch.object(setup, 'secure_directory'), patch.object(setup.sys.stdin, 'isatty', return_value=False), \
             patch.object(setup.getpass, 'getpass') as prompt, patch.object(setup, 'discord_get') as network:
            with self.assertRaisesRegex(RuntimeError, 'operator terminal'):
                setup.stage_token('example')
            prompt.assert_not_called()
            network.assert_not_called()
        self.staged.write_text('retained fixture')
        with patch.object(setup, 'secure_directory'), patch.object(setup.getpass, 'getpass') as prompt:
            with self.assertRaisesRegex(RuntimeError, 'already staged'):
                setup.stage_token('example')
            prompt.assert_not_called()
        self.assertEqual(self.staged.read_text(), 'retained fixture')

    def test_stage_saves_hidden_input_privately_without_starting(self):
        self.staged.unlink()
        with patch.object(setup, 'secure_directory'), patch.object(setup.sys.stdin, 'isatty', return_value=True), \
             patch.object(setup.getpass, 'getpass', return_value=TOKEN), patch.object(setup, 'run') as run, \
             contextlib.redirect_stdout(io.StringIO()) as output:
            setup.stage_token('example')
        self.assertEqual(self.staged.read_text(), TOKEN + '\n')
        self.assertEqual(self.staged.stat().st_mode & 0o777, 0o600)
        self.assertNotIn(TOKEN, output.getvalue())
        run.assert_not_called()

    def test_private_reader_rejects_wrong_owner_and_symlink(self):
        if os.getuid() != 0:
            with patch.object(setup, 'secure_directory'):
                with self.assertRaisesRegex(RuntimeError, 'metadata'):
                    setup.read_private(self.staged, token=True)
        link = self.config / 'link'
        link.symlink_to(self.staged)
        with patch.object(setup, 'secure_directory'):
            with self.assertRaises(OSError):
                setup.read_private(link, token=True)


if __name__ == '__main__':
    unittest.main()
