"""Login orchestration without touching a real account or contacting providers."""
import contextlib
from contextlib import ExitStack
import importlib.machinery
import importlib.util
import io
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import agent_control as control

ROOT = Path(__file__).resolve().parents[2]
ASSET = Path(__file__).resolve().parent.parent / 'ai-box-login'
if not ASSET.is_file():
    ASSET = ROOT / 'installer/debian-freq-ai-setup/assets/ai-box-login'
loader = importlib.machinery.SourceFileLoader('login_workflow', str(ASSET))
spec = importlib.util.spec_from_loader(loader.name, loader)
login = importlib.util.module_from_spec(spec)
loader.exec_module(login)


class LoginTests(unittest.TestCase):
    def main_context(self, argv):
        stack = ExitStack()
        stack.enter_context(patch.object(sys, 'argv', ['ai-box', *argv]))
        stack.enter_context(patch.object(login.os, 'geteuid', return_value=0))
        stack.enter_context(patch.dict(os.environ, {'SUDO_USER': 'operator'}))
        stack.enter_context(patch.object(control, 'settings', side_effect=lambda p: {'FREQ_MASTER_USER': 'operator'} if str(p).endswith('site.conf') else {'FREQ_COMS_TMUX_DIR': '/fixture'}))
        stack.enter_context(patch.object(control, 'agents', return_value=['example']))
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
        return stack

    def test_status_json_exposes_only_safe_snapshot_and_never_logs_in(self):
        rows = [{'agent': 'example', 'runtime': 'codex', 'login': 'signed_in', 'session': 'running'}]
        with self.main_context(['status', '--json']), patch.object(login, 'snapshot', return_value=rows), patch.object(login, 'login_one') as challenge:
            self.assertEqual(login.main(), 0)
            challenge.assert_not_called()

    def test_all_signed_in_skips_every_challenge(self):
        rows = [{'agent': 'example', 'runtime': 'codex', 'login': 'signed_in', 'session': 'running'}]
        with self.main_context(['login']), patch.object(login.os, 'open', return_value=100), patch.object(login.fcntl, 'flock'), patch.object(login, 'snapshot', return_value=rows), patch.object(login, 'login_one') as challenge:
            self.assertEqual(login.main(), 0)
            challenge.assert_not_called()

    def test_nonoperator_is_refused_before_any_agent_inspection(self):
        with self.main_context(['status']), patch.dict(os.environ, {'SUDO_USER': 'peer'}), patch.object(login, 'snapshot') as snapshot:
            with self.assertRaises(SystemExit) as error:
                login.main()
            self.assertEqual(error.exception.code, 2)
            snapshot.assert_not_called()

    def test_agent_name_is_registry_checked_before_any_process(self):
        with self.main_context(['status', 'example;id']), patch.object(login, 'snapshot') as snapshot:
            with self.assertRaises(SystemExit):
                login.main()
            snapshot.assert_not_called()

    def test_existing_maintenance_lock_refuses_before_authentication(self):
        with self.main_context(['login']), patch.object(login.os, 'open', return_value=100), patch.object(login.fcntl, 'flock', side_effect=BlockingIOError), patch.object(login, 'snapshot') as snapshot:
            self.assertEqual(login.main(), 1)
            snapshot.assert_not_called()

    def test_native_output_is_reduced_to_safe_states(self):
        for result, expected in (((0, 'Logged in using ChatGPT\nPRIVATE-TOKEN'), 'signed_in'),
                                 ((1, 'Not logged in'), 'login_required'),
                                 ((1, 'PRIVATE-ERROR'), 'unknown')):
            output = io.StringIO()
            with contextlib.redirect_stdout(output), patch.object(control, 'run', return_value=result):
                self.assertEqual(login.native_auth('example'), expected)
            self.assertEqual(output.getvalue(), '')

    def test_noninteractive_login_does_not_start_a_native_challenge(self):
        row = {'agent': 'example', 'runtime': 'codex', 'session': 'stopped'}
        with patch.object(sys.stdin, 'isatty', return_value=False), patch.object(login.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(login.login_one(row, '/fixture'))
            run.assert_not_called()

    def test_existing_pending_challenge_is_reused_without_another_login(self):
        row = {'agent': 'example', 'runtime': 'codex', 'session': 'running'}
        with patch.object(sys.stdin, 'isatty', return_value=True), patch.object(sys.stdout, 'isatty', return_value=True), patch.object(control, 'run', return_value=(0, 'example|login|0|0\n')), patch.object(login, 'native_auth', return_value='signed_in'), patch.object(login.subprocess, 'run', return_value=SimpleNamespace(returncode=0)) as run:
            self.assertTrue(login.login_one(row, '/fixture'))
            self.assertIn('attach-session', run.call_args.args[0])
            self.assertIn('example:login', run.call_args.args[0])
            self.assertNotIn('codex login', ' '.join(run.call_args.args[0]))

    def test_refresh_runs_as_the_named_user_without_exporting_credentials(self):
        row = {'agent': 'example', 'runtime': 'codex', 'session': 'login_warning'}
        with patch.object(sys.stdin, 'isatty', return_value=True), patch.object(sys.stdout, 'isatty', return_value=True), patch.object(control, 'run', return_value=(1, '')), patch.object(login, 'native_auth', return_value='signed_in'), patch.object(login.subprocess, 'run', return_value=SimpleNamespace(returncode=0)) as run:
            self.assertTrue(login.login_one(row, '/fixture'))
            self.assertEqual(run.call_args.args[0], ['/usr/sbin/runuser', '-u', 'example', '--', '/bin/bash', '-lc', 'exec codex login --device-auth'])

    def test_unsupported_runtime_is_not_replaced_with_codex(self):
        with patch.object(login.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(login.login_one({'agent': 'example', 'runtime': 'claude'}, '/fixture'))
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
