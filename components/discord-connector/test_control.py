import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch, AsyncMock
import agent_control as control
from connector import Connector


class ControlTests(unittest.TestCase):
    def test_rejects_arbitrary_actions_fields_and_agents(self):
        for request in ({'action': 'exec'}, {'action': 'list', 'command': 'id'}):
            with self.assertRaises(ValueError):
                control.handle(request)
        with patch.object(control, 'agents', return_value=['test']), patch.object(control, 'settings', return_value={'FREQ_COMS_TMUX_DIR': '/tmp'}):
            with self.assertRaises(ValueError):
                control.handle({'action': 'start', 'agent': 'test;id'})

    def test_stale_selection_refuses_before_launch(self):
        with patch.object(control, 'agents', return_value=['test']), patch.object(control, 'settings', return_value={'FREQ_COMS_TMUX_DIR': '/tmp'}), patch.object(control, 'status', return_value='running'), patch.object(control, 'run') as run:
            with self.assertRaisesRegex(ValueError, 'refresh'):
                control.handle({'action': 'start', 'agent': 'test'})
            run.assert_not_called()

    def test_listing_has_actual_status(self):
        with patch.object(control, 'agents', return_value=['one', 'two']), patch.object(control, 'settings', return_value={'FREQ_COMS_TMUX_DIR': '/tmp'}), patch.object(control, 'status', side_effect=['running', 'stopped']), patch.object(control, 'inspect_agent', side_effect=['login_required', 'stopped']):
            self.assertEqual(control.handle({'action': 'list'})['agents'], {'one': 'running', 'two': 'stopped'})

    def test_inspect_returns_only_a_fixed_state_and_cannot_launch(self):
        with patch.object(control, 'agents', return_value=['test']), patch.object(control, 'settings', return_value={'FREQ_COMS_TMUX_DIR': '/tmp'}), patch.object(control, 'inspect_agent', return_value='login_required'), patch.object(control, 'run') as run:
            self.assertEqual(control.handle({'action': 'inspect', 'agent': 'test'}), {'ok': True, 'state': 'login_required'})
            run.assert_not_called()

    def test_explicit_login_dialog_and_token_error_are_distinct(self):
        for screen in ('Welcome to Codex\n› 1. Sign in with ChatGPT\n  2. Sign in with an API key',
                       'To sign in, open https://auth.openai.com/device\nEnter this one-time code: FIXTURE-SECRET',
                       'Waiting for authentication…'):
            self.assertEqual(control.classify_screen(screen), 'login_required')
        self.assertEqual(control.classify_screen('■ Your access token could not be refreshed because it expired.\n› '), 'login_warning')
        self.assertEqual(control.classify_screen('› Explain how to sign in with ChatGPT'), 'running')
        self.assertEqual(control.classify_screen('Login recovery is complete.\n› Run ai-box login'), 'running')
        self.assertEqual(control.classify_screen('› 1. Yes, I trust this folder'), 'setup_required')

    def test_unmarked_and_dead_panes_are_not_ready(self):
        with patch.object(control, 'status', return_value='running'), patch.object(control, 'run', side_effect=[(0, '0|0'), (0, 'ordinary shell prompt')]):
            self.assertEqual(control.inspect_agent('test', '/tmp'), 'unavailable')
        with patch.object(control, 'status', return_value='running'), patch.object(control, 'run', return_value=(0, '1|1')) as run:
            self.assertEqual(control.inspect_agent('test', '/tmp'), 'unknown')
            self.assertEqual(run.call_count, 1)


class CommandTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.groups = patch('connector.load_groups', return_value={})
        self.groups.start()
        self.client = Connector(dict(user_id=1, guild_id=2, channel_id=3, coms_root=self.temp.name, outbox=self.temp.name), 'test', Path(self.temp.name))
        self.event = SimpleNamespace(user=SimpleNamespace(id=1, bot=False), guild_id=2, channel_id=3,
                                     response=SimpleNamespace(defer=AsyncMock(), send_message=AsyncMock()),
                                     followup=SimpleNamespace(send=AsyncMock()))

    async def asyncTearDown(self):
        self.groups.stop()
        await self.client.close()
        self.client.db.close()
        self.temp.cleanup()

    async def test_autocomplete_filters_running_and_stopped(self):
        self.client.control = AsyncMock(return_value={'ok': True, 'agents': {'chris': 'running', 'donny': 'stopped', 'broken': 'unknown'}})
        self.assertEqual([c.value for c in await self.client.choices(self.event, '', 'stopped')], ['donny'])
        self.assertEqual([c.value for c in await self.client.choices(self.event, '', 'running')], ['chris'])
        self.assertEqual(await self.client.choices(self.event, 'no-match', 'running'), [])
        self.event.user.id = 99
        self.assertEqual(await self.client.choices(self.event, '', 'running'), [])

    async def test_agent_autocomplete_excludes_named_groups(self):
        self.client.control = AsyncMock(return_value={'ok': True, 'agents': {'team': 'running', 'freq-devs': 'running', 'rick': 'running'}})
        with patch('connector.load_groups', return_value={'freq-devs': ['rick']}):
            self.assertEqual([c.value for c in await self.client.choices(self.event, '', 'running')], ['rick'])

    async def test_commands_are_exact_and_operator_restricted(self):
        _, commands = self.client.define_commands()
        self.assertEqual([command.name for command in commands], ['agents', 'start', 'stop'])
        self.client.control = AsyncMock(return_value={'ok': True, 'message': 'Started donny.'})
        for change in ('user', 'guild_id', 'channel_id'):
            previous = getattr(self.event, change)
            setattr(self.event, change, SimpleNamespace(id=99, bot=False) if change == 'user' else 99)
            await self.client.management(self.event, 'start', 'donny')
            setattr(self.event, change, previous)
        self.client.control.assert_not_awaited()
        await self.client.management(self.event, 'start', 'donny')
        self.client.control.assert_awaited_once_with('start', 'donny')

    async def test_lifecycle_success_is_short_and_symmetric(self):
        for action, expected in [('start', 'Started Clancy'), ('stop', 'Stopped Clancy')]:
            self.client.control = AsyncMock(return_value={'ok': True, 'message': 'MESSAGE-ID: fixture\nStarted Clancy.\nDelivery pane: clancy:agent.0\nRun clancy-connect.'})
            await self.client.management(self.event, action, 'clancy')
            self.assertEqual(self.event.followup.send.call_args.kwargs['embed'].description, expected)

    async def test_typed_group_uses_existing_start_stop_without_being_suggested(self):
        self.client.control = AsyncMock()
        self.client.control_group = AsyncMock(return_value={'ok': True, 'message': 'Stopped Rick'})
        with patch('connector.load_groups', return_value={'freq-devs': ['rick', 'morty']}):
            for group in ['team', 'freq-devs']:
                await self.client.management(self.event, 'stop', group)
        self.client.control.assert_not_awaited()
        self.assertEqual([x.args for x in self.client.control_group.await_args_list], [('stop', 'team'), ('stop', 'freq-devs')])
        self.assertEqual(self.event.followup.send.call_args.kwargs['embed'].description, 'Stopped Rick')

    async def test_failed_lifecycle_does_not_become_success(self):
        self.client.control = AsyncMock(return_value={'ok': False, 'message': 'Outcome uncertain; check /agents'})
        await self.client.management(self.event, 'start', 'clancy')
        response = self.event.followup.send.call_args.kwargs['embed']
        self.assertEqual(response.title, 'Unable to complete')
        self.assertIn('uncertain', response.description)

    async def test_agents_response_is_private(self):
        self.client.control = AsyncMock(return_value={'ok': True, 'agents': {'one': 'running', 'two': 'stopped'}})
        await self.client.management(self.event, 'list')
        response = self.event.followup.send.call_args.kwargs
        self.assertTrue(response['ephemeral'])
        self.assertIn('running', response['embed'].description)
        self.assertIn('stopped', response['embed'].description)
        self.assertIn('✅ **one** — running', response['embed'].description)
        self.assertIn('🚫 **two** — stopped', response['embed'].description)

    async def test_agents_names_the_login_action_needed(self):
        self.client.control = AsyncMock(return_value={'ok': True, 'agents': {'one': 'running'}, 'attention': {'one': 'login_required'}})
        await self.client.management(self.event, 'list')
        self.assertIn('⚠️ **one** — running; login required', self.event.followup.send.call_args.kwargs['embed'].description)

    async def test_delivery_status_cannot_silently_ignore_a_broker_failure(self):
        self.client.control = AsyncMock(return_value={'ok': False, 'message': 'PRIVATE-DETAIL'})
        with self.assertRaisesRegex(Exception, 'status is unavailable'):
            await self.client._agent_attention('one')
        self.client.control = AsyncMock(return_value={'ok': True, 'state': 'login_warning'})
        self.assertEqual(await self.client._agent_attention('one'), 'login_warning')
