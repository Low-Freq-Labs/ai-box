import json
import asyncio
import os
from pathlib import Path
import pwd
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from connector import Connector, hold_existing
from freq_discord_core import ConnectorError


class DedicatedTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.sender = pwd.getpwuid(os.getuid()).pw_name
        self.coms = self.root / 'coms'
        (self.coms / self.sender / 'inbox').mkdir(parents=True)
        self.outbox = self.root / 'outbox'
        self.outbox.mkdir()
        self.config = dict(user_id=123, guild_id=456, channel_id=789,
                           coms_root=str(self.coms), outbox=str(self.outbox),
                           agent=self.sender, application_id=1001)
        self.client = Connector(self.config, 'fixture-only', self.root)
        self.client._deliver_agent = AsyncMock()
        self.client._agent_attention = AsyncMock(return_value='running')
        self.client._show_failure = AsyncMock()
        self.roster = patch('freq_discord_bot.discover_roster', return_value=(self.sender, 'other'))
        self.groups = patch('freq_discord_bot.load_groups', return_value={'team': [self.sender, 'other']})
        self.roster.start()
        self.groups.start()
        self.connector_groups = patch('connector.load_groups', return_value={'team': [self.sender, 'other']})
        self.connector_groups.start()

    async def asyncTearDown(self):
        self.roster.stop()
        self.groups.stop()
        self.connector_groups.stop()
        await self.client.close()
        self.client.db.close()
        self.temp.cleanup()

    def event(self, content, ident=111):
        return SimpleNamespace(author=SimpleNamespace(id=123, bot=False),
                               guild=SimpleNamespace(id=456), channel=SimpleNamespace(id=789),
                               id=ident, content=content, attachments=[], reference=None,
                               add_reaction=AsyncMock(), remove_reaction=AsyncMock())

    def envelope(self, stamp='123456', sender=None):
        sender = sender or self.sender
        p = self.outbox / f'2026-09-05_{stamp}_123456789_123_{sender}.json'
        p.write_text(json.dumps(dict(schema=1, sender=sender, title='fixture', message='hello')))
        p.chmod(0o660)
        return p

    async def test_mention_routes_only_bound_agent_and_persists_dedup(self):
        event = self.event('<@1001> hello')
        await self.client.on_message(event)
        self.client._deliver_agent.assert_awaited_once()
        self.assertEqual(self.client._deliver_agent.call_args.args[0], self.sender)
        self.assertIn('hello', self.client._deliver_agent.call_args.args[1])
        await self.client.close()
        self.client.db.close()
        self.client = Connector(self.config, 'fixture-only', self.root)
        self.client._deliver_agent = AsyncMock()
        await self.client.on_message(event)
        self.client._deliver_agent.assert_not_awaited()
        self.assertEqual(self.client.db.execute('SELECT status FROM inbound_receipts').fetchone()[0], 'delivered')

    async def test_ambiguous_pane_failure_stays_held_after_restart(self):
        event = self.event('<@1001> hello')
        self.client._deliver_agent.side_effect = ConnectorError('delivery', 'uncertain')
        await self.client.on_message(event)
        self.assertEqual(self.client.db.execute('SELECT status FROM inbound_receipts').fetchone()[0], 'attempted')
        await self.client.close()
        self.client.db.close()
        self.client = Connector(self.config, 'fixture-only', self.root)
        self.client._deliver_agent = AsyncMock()
        await self.client.on_message(event)
        self.client._deliver_agent.assert_not_awaited()

    async def test_unaddressed_other_agent_group_and_other_bot_are_ignored(self):
        for text in ['hello', 'other hello', 'team hello', '<@9999> hello', self.sender + 'suffix hello']:
            await self.client.on_message(self.event(text))
        self.client._deliver_agent.assert_not_awaited()
        event = self.event('<@1001> hello')
        event.author.id = 999
        await self.client.on_message(event)
        self.client._deliver_agent.assert_not_awaited()

    async def test_prefix_and_reply_to_own_bot(self):
        self.assertEqual(self.client.addressed_content(self.event(self.sender + ': hi')), self.sender + ': hi')
        event = self.event('hi')
        event.reference = SimpleNamespace(resolved=SimpleNamespace(author=SimpleNamespace(bot=True, id=1001)))
        self.assertEqual(self.client.addressed_content(event), self.sender + ' hi')
        event.reference.resolved.author.id = 999
        self.assertIsNone(self.client.addressed_content(event))

    async def test_mention_cannot_route_to_peer_even_with_peer_name_in_body(self):
        await self.client.on_message(self.event('<@1001> other hello'))
        self.assertEqual(self.client._deliver_agent.call_args.args[0], self.sender)

    async def test_cannot_post_another_senders_envelope(self):
        p = self.envelope()
        cfg = dict(self.config, agent='different')
        otherstate = self.root / 'other-state'
        otherstate.mkdir()
        other = Connector(cfg, 'fixture-only', otherstate)
        other.post_record = AsyncMock()
        try:
            with self.assertRaisesRegex(ValueError, 'sender'):
                await other.deliver(p)
            other.post_record.assert_not_awaited()
            self.assertIsNone(other.db.execute('SELECT name FROM deliveries').fetchone())
        finally:
            await other.close()
            other.db.close()

    async def test_cutover_retains_old_and_uncertain_but_posts_only_new(self):
        old = self.envelope()
        uncertain = self.envelope('123457')
        peer = self.outbox / '2026-09-05_123458_123456789_123_other.json'
        peer.symlink_to('/not-a-readable-peer-envelope')
        self.client.db.execute('INSERT INTO deliveries VALUES (?,?,?)', (uncertain.name, 'prior-digest', 'attempted'))
        self.client.db.commit()
        self.assertEqual(hold_existing(self.config, self.root), 1)
        self.assertEqual(self.client.db.execute('SELECT status FROM deliveries WHERE name=?', (old.name,)).fetchone()[0], 'held-before-bot-cutover')
        self.assertEqual(self.client.db.execute('SELECT digest,status FROM deliveries WHERE name=?', (uncertain.name,)).fetchone(), ('prior-digest', 'attempted'))
        self.client.post_record = AsyncMock(return_value='remote-fixture-id')
        await self.client.deliver(old)
        await self.client.deliver(uncertain)
        self.client.post_record.assert_not_awaited()
        fresh = self.envelope('123459')
        await self.client.deliver(fresh)
        await self.client.deliver(fresh)
        self.client.post_record.assert_awaited_once()
        self.assertTrue(old.exists() and uncertain.exists() and fresh.exists() and peer.is_symlink())

    async def test_peer_and_team_lifecycle_are_refused_before_rpc(self):
        with patch('connector.asyncio.open_unix_connection', new_callable=AsyncMock) as rpc:
            self.assertFalse((await self.client.control('stop', 'other'))['ok'])
            self.assertFalse((await self.client.control_team('stop'))['ok'])
            rpc.assert_not_awaited()

    async def test_wrong_application_refuses_before_registration_or_post(self):
        with self.assertRaisesRegex(RuntimeError, 'configured application'):
            await self.client.setup_hook()

    async def test_dedicated_reply_has_only_bracketed_title_and_body(self):
        response = MagicMock(status=200)
        response.json = AsyncMock(return_value={'id': 'fixture-remote'})
        context = MagicMock()
        context.__aenter__ = AsyncMock(return_value=response)
        context.__aexit__ = AsyncMock()
        session = MagicMock()
        session.post.return_value = context
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock()
        with patch('connector.aiohttp.ClientSession', return_value=session):
            await self.client.post_record(dict(sender=self.sender, title='Loud and clear', message='Hello'))
        payload = session.post.call_args.kwargs['json']
        embed = payload['embeds'][0]
        self.assertEqual(embed['title'], '[Loud and clear]')
        self.assertEqual(embed['description'], 'Hello')
        self.assertNotIn('footer', embed)
        self.assertNotIn('timestamp', embed)
        self.assertEqual(payload['allowed_mentions']['parse'], [])


    async def test_group_and_fleet_roles_cannot_piggyback_on_an_agent(self):
        for flags in ({'group_router': True}, {'fleet_controls': True},
                      {'control_only': True, 'group_router': True, 'fleet_controls': True}):
            with self.subTest(flags=flags), self.assertRaises(ValueError):
                Connector(dict(self.config, **flags), 'fixture-only', self.root)

    def make_control(self):
        state = self.root / 'control-state'
        state.mkdir()
        config = dict(self.config, agent='operator-control', application_id=2002,
                      control_only=True, group_router=True, fleet_controls=True)
        return Connector(config, 'fixture-only', state)

    async def test_control_profile_routes_only_named_group_members_once(self):
        control = self.make_control()
        control._deliver_agent = AsyncMock()
        control._agent_attention = AsyncMock(return_value='running')
        control._show_failure = AsyncMock()
        groups = {'freq-devs': ['other'], 'idea-devs': [self.sender]}
        try:
            with patch('connector.load_groups', return_value=groups), patch('freq_discord_bot.load_groups', return_value=groups):
                event = self.event('freq-devs hello')
                await control.on_message(event)
                await control.on_message(event)
                await self.client.on_message(event)
                self.assertEqual([c.args[0] for c in control._deliver_agent.await_args_list], ['other'])
                self.client._deliver_agent.assert_not_awaited()
                self.assertIn('Operator group message: freq-devs', control._deliver_agent.call_args.args[1])
                await control.on_message(self.event('idea-devs hello', ident=112))
                self.assertEqual(control._deliver_agent.call_args.args[0], self.sender)
        finally:
            await control.close()
            control.db.close()

    async def test_team_uses_actual_roster_including_new_agent(self):
        control = self.make_control()
        control._deliver_agent = AsyncMock()
        control._agent_attention = AsyncMock(return_value='running')
        try:
            with patch('freq_discord_bot.discover_roster', return_value=(self.sender, 'other', 'new-agent')):
                await control.on_message(self.event('team hello'))
            self.assertEqual([c.args[0] for c in control._deliver_agent.await_args_list], [self.sender, 'other', 'new-agent'])
        finally:
            await control.close()
            control.db.close()

    async def test_control_profile_ignores_direct_agent_messages_and_never_reads_outbox(self):
        control = self.make_control()
        control._deliver_agent = AsyncMock()
        try:
            self.assertIsNone(control.addressed_content(self.event(self.sender + ' hi')))
            self.assertIsNone(control.addressed_content(self.event('operator-control hi')))
            with patch('connector.read_record') as read:
                with self.assertRaisesRegex(ValueError, 'never read'):
                    await control.deliver(self.root / 'not-readable')
                read.assert_not_called()
            with self.assertRaisesRegex(ValueError, 'do not post'):
                await control.post_record(dict(sender=self.sender, title='fixture', message='hello'))
            with self.assertRaisesRegex(ValueError, 'do not enroll'):
                hold_existing(control.site, self.root)
            self.assertEqual(control.addressed_content(self.event('<@2002> team hi')), 'team hi')
        finally:
            await control.close()
            control.db.close()

    async def test_partial_group_failure_remains_attempted_without_replay(self):
        control = self.make_control()
        control._deliver_agent = AsyncMock(side_effect=[None, ConnectorError('delivery', 'uncertain')])
        control._agent_attention = AsyncMock(return_value='running')
        control._show_failure = AsyncMock()
        try:
            event = self.event('team hello')
            await control.on_message(event)
            self.assertEqual(control.db.execute('SELECT status FROM inbound_receipts').fetchone()[0], 'attempted')
            await control.on_message(event)
            self.assertEqual(control._deliver_agent.await_count, 2)
            control._show_failure.assert_awaited_once()
        finally:
            await control.close()
            control.db.close()

    async def test_control_profile_fleet_management_rejects_other_operator_before_rpc(self):
        control = self.make_control()
        control.control = AsyncMock()
        event = SimpleNamespace(user=SimpleNamespace(id=999, bot=False), guild_id=456, channel_id=789,
                                response=SimpleNamespace(send_message=AsyncMock(), defer=AsyncMock()))
        try:
            await control.management(event, 'stop', 'other')
            control.control.assert_not_awaited()
            event.response.send_message.assert_awaited_once_with('Not authorized here.', ephemeral=True)
        finally:
            await control.close()
            control.db.close()

    async def test_explicit_fleet_role_expands_team_controls_without_weakening_agent_default(self):
        control = self.make_control()
        control.control = AsyncMock(side_effect=[{'ok': True, 'agents': {self.sender: 'running', 'other': 'running'}},
                                                {'ok': True}, {'ok': True}])
        try:
            result = await control.control_team('stop')
            self.assertTrue(result['ok'])
            self.assertEqual(control.control.await_args_list[0].args, ('list',))
            self.assertEqual({c.args for c in control.control.await_args_list[1:]}, {('stop', self.sender), ('stop', 'other')})
            self.assertFalse((await self.client.control_team('stop'))['ok'])
        finally:
            await control.close()
            control.db.close()

    async def test_processing_reaction_precedes_delivery_but_success_waits_for_all(self):
        control = self.make_control()
        events = []
        event = self.event('team hello')
        async def react(emoji):
            events.append(emoji)
            if emoji == '⏳':
                self.assertEqual(control.db.execute('SELECT status FROM inbound_receipts').fetchone()[0], 'attempted')
        async def deliver(*args):
            self.assertEqual(events, ['⏳'])
        event.add_reaction.side_effect = react
        event.remove_reaction.side_effect = lambda *args: events.append('clear')
        control._deliver_agent = AsyncMock(side_effect=deliver)
        control._agent_attention = AsyncMock(return_value='running')
        try:
            await control.on_message(event)
            self.assertEqual(events, ['⏳', 'clear', '✅'])
            event.remove_reaction.assert_awaited_once_with('⏳', control.user)
            self.assertEqual(control.db.execute('SELECT status FROM inbound_receipts').fetchone()[0], 'delivered')
        finally:
            await control.close()
            control.db.close()

    async def test_queued_second_group_gets_progress_before_first_group_finishes(self):
        control = self.make_control()
        first, second = self.event('team first'), self.event('team second', ident=112)
        entered, release, second_ack = asyncio.Event(), asyncio.Event(), asyncio.Event()
        async def deliver(*args):
            entered.set()
            await release.wait()
        async def react(emoji):
            if emoji == '⏳':
                second_ack.set()
        second.add_reaction.side_effect = react
        control._deliver_agent = AsyncMock(side_effect=deliver)
        control._agent_attention = AsyncMock(return_value='running')
        tasks = []
        try:
            tasks.append(asyncio.create_task(control.on_message(first)))
            await asyncio.wait_for(entered.wait(), 1)
            tasks.append(asyncio.create_task(control.on_message(second)))
            await asyncio.wait_for(second_ack.wait(), 1)
            self.assertEqual(control._deliver_agent.await_count, 1)
            self.assertEqual([c.args[0] for c in second.add_reaction.await_args_list], ['⏳'])
            release.set()
            await asyncio.gather(*tasks)
            self.assertEqual(control._deliver_agent.await_count, 4)
            self.assertEqual([c.args[0] for c in second.add_reaction.await_args_list], ['⏳', '✅'])
        finally:
            release.set()
            await asyncio.gather(*tasks, return_exceptions=True)
            await control.close()
            control.db.close()

    async def test_duplicate_group_does_not_repeat_progress_or_delivery(self):
        control = self.make_control()
        event = self.event('team hello')
        control._deliver_agent = AsyncMock()
        control._agent_attention = AsyncMock(return_value='running')
        try:
            await control.on_message(event)
            await control.on_message(event)
            self.assertEqual([c.args[0] for c in event.add_reaction.await_args_list], ['⏳', '✅'])
            self.assertEqual(control._deliver_agent.await_count, 2)
        finally:
            await control.close()
            control.db.close()

    async def test_progress_api_failure_does_not_prevent_group_delivery(self):
        control = self.make_control()
        event = self.event('team hello')
        event.add_reaction.side_effect = [asyncio.TimeoutError(), None]
        control._deliver_agent = AsyncMock()
        control._agent_attention = AsyncMock(return_value='running')
        try:
            await control.on_message(event)
            self.assertEqual(control._deliver_agent.await_count, 2)
            self.assertEqual(control.db.execute('SELECT status FROM inbound_receipts').fetchone()[0], 'delivered')
            event.remove_reaction.assert_awaited_once()
        finally:
            await control.close()
            control.db.close()

    async def test_failed_group_clears_processing_without_false_success(self):
        control = self.make_control()
        event = self.event('team hello')
        control._deliver_agent = AsyncMock(side_effect=ConnectorError('delivery', 'uncertain'))
        control._agent_attention = AsyncMock(return_value='running')
        control._show_failure = AsyncMock()
        try:
            await control.on_message(event)
            self.assertEqual([c.args[0] for c in event.add_reaction.await_args_list], ['⏳'])
            self.assertEqual(control.db.execute('SELECT status FROM inbound_receipts').fetchone()[0], 'attempted')
            control._show_failure.assert_awaited_once()
            event.remove_reaction.assert_awaited_once()
        finally:
            await control.close()
            control.db.close()

    async def test_other_operator_group_gets_no_processing_reaction(self):
        control = self.make_control()
        event = self.event('team hello')
        event.author.id = 999
        control._deliver_agent = AsyncMock()
        try:
            await control.on_message(event)
            event.add_reaction.assert_not_awaited()
            event.remove_reaction.assert_not_awaited()
            control._deliver_agent.assert_not_awaited()
            self.assertIsNone(control.db.execute('SELECT status FROM inbound_receipts').fetchone())
        finally:
            await control.close()
            control.db.close()

    async def test_slower_first_reaction_does_not_reorder_group_messages(self):
        control = self.make_control()
        first, second = self.event('team first'), self.event('team second', ident=112)
        first_reaction_started, release_first_reaction, second_ack = asyncio.Event(), asyncio.Event(), asyncio.Event()
        async def first_react(emoji):
            if emoji == '⏳':
                first_reaction_started.set()
                await release_first_reaction.wait()
        async def second_react(emoji):
            if emoji == '⏳':
                second_ack.set()
        first.add_reaction.side_effect = first_react
        second.add_reaction.side_effect = second_react
        control._deliver_agent = AsyncMock()
        control._agent_attention = AsyncMock(return_value='running')
        tasks = []
        try:
            tasks.append(asyncio.create_task(control.on_message(first)))
            await asyncio.wait_for(first_reaction_started.wait(), 1)
            tasks.append(asyncio.create_task(control.on_message(second)))
            await asyncio.wait_for(second_ack.wait(), 1)
            control._deliver_agent.assert_not_awaited()
            release_first_reaction.set()
            await asyncio.gather(*tasks)
            bodies = [c.args[1].splitlines()[-1] for c in control._deliver_agent.await_args_list]
            self.assertEqual(bodies, ['first', 'first', 'second', 'second'])
        finally:
            release_first_reaction.set()
            await asyncio.gather(*tasks, return_exceptions=True)
            await control.close()
            control.db.close()

    async def test_duplicate_during_group_delivery_does_not_clear_pending_feedback(self):
        control = self.make_control()
        original, duplicate = self.event('team original'), self.event('team duplicate')
        entered, release = asyncio.Event(), asyncio.Event()
        async def deliver(*args):
            entered.set()
            await release.wait()
        control._deliver_agent = AsyncMock(side_effect=deliver)
        control._agent_attention = AsyncMock(return_value='running')
        task = asyncio.create_task(control.on_message(original))
        try:
            await asyncio.wait_for(entered.wait(), 1)
            await control.on_message(duplicate)
            duplicate.add_reaction.assert_not_awaited()
            duplicate.remove_reaction.assert_not_awaited()
            self.assertEqual(control._deliver_agent.await_count, 1)
            original.remove_reaction.assert_not_awaited()
            release.set()
            await task
            self.assertEqual(control._deliver_agent.await_count, 2)
        finally:
            release.set()
            await asyncio.gather(task, return_exceptions=True)
            await control.close()
            control.db.close()


    async def test_direct_agent_message_uses_processing_then_single_result(self):
        event = self.event('<@1001> hello')
        events = []
        event.add_reaction.side_effect = lambda emoji: events.append(emoji)
        event.remove_reaction.side_effect = lambda *args: events.append('clear')
        await self.client.on_message(event)
        self.assertEqual(events, ['⏳', 'clear', '✅'])
        self.client._deliver_agent.assert_awaited_once()
        self.assertEqual(self.client.pending_progress, set())

    async def test_failure_removes_processing_before_cross(self):
        control = self.make_control()
        event = self.event('team hello')
        event.reply = AsyncMock()
        events = []
        event.add_reaction.side_effect = lambda emoji: events.append(emoji)
        event.remove_reaction.side_effect = lambda *args: events.append('clear')
        control._deliver_agent = AsyncMock(side_effect=ConnectorError('delivery', 'uncertain'))
        control._agent_attention = AsyncMock(return_value='running')
        try:
            await control.on_message(event)
            self.assertEqual(events, ['⏳', 'clear', '❌'])
            self.assertEqual(control.db.execute('SELECT status FROM inbound_receipts').fetchone()[0], 'attempted')
            event.reply.assert_awaited_once()
        finally:
            await control.close()
            control.db.close()

    async def test_uncertain_progress_removal_does_not_add_second_reaction(self):
        event = self.event('<@1001> hello')
        event.remove_reaction.side_effect = asyncio.TimeoutError()
        await self.client.on_message(event)
        self.assertEqual([c.args[0] for c in event.add_reaction.await_args_list], ['⏳'])
        event.remove_reaction.assert_awaited_once()
        self.client._deliver_agent.assert_awaited_once()
        self.assertEqual(self.client.db.execute('SELECT status FROM inbound_receipts').fetchone()[0], 'delivered')
        self.assertEqual(self.client.pending_progress, set())


    async def test_only_control_profile_exposes_lifecycle_commands(self):
        control = self.make_control()
        try:
            _, commands = control.define_commands()
            self.assertEqual([c.name for c in commands], ['agents', 'start', 'stop'])
            _, agent_commands = self.client.define_commands()
            self.assertEqual(agent_commands, ())
            for command in commands:
                payload = command.to_dict(control.tree)
                self.assertTrue(self.client.retired_command(payload))
                self.assertFalse(control.retired_command(payload))
            self.assertTrue(control.retired_command({'name': 'start-group', 'description': 'Start the members of a selected group'}))
            self.assertTrue(control.retired_command({'name': 'stop-group', 'description': 'Stop the members of a selected group'}))
            self.assertFalse(self.client.retired_command({'name': 'unrelated', 'description': 'Unrelated command'}))
        finally:
            await control.close()
            control.db.close()

    async def test_named_group_controls_only_exact_members(self):
        control = self.make_control()
        control.control = AsyncMock(side_effect=[{'ok': True, 'agents': {self.sender: 'running', 'other': 'running'}}, {'ok': True, 'message': 'private native output'}])
        try:
            with patch('connector.load_groups', return_value={'freq-devs': ['other']}):
                result = await control.control_group('stop', 'freq-devs')
            self.assertTrue(result['ok'])
            self.assertEqual([c.args for c in control.control.await_args_list], [('list',), ('stop', 'other')])
            self.assertEqual(result['message'], 'Stopped Other')
        finally:
            await control.close()
            control.db.close()

    async def test_invalid_group_member_refuses_entire_group_before_effects(self):
        control = self.make_control()
        control.control = AsyncMock(return_value={'ok': True, 'agents': {self.sender: 'running', 'other': 'running'}})
        try:
            with patch('connector.load_groups', return_value={'freq-devs': ['other', 'missing']}):
                result = await control.control_group('stop', 'freq-devs')
            self.assertFalse(result['ok'])
            control.control.assert_awaited_once_with('list')
        finally:
            await control.close()
            control.db.close()

    async def test_group_partial_failure_preserves_success_and_unknown(self):
        control = self.make_control()
        control.control = AsyncMock(side_effect=[{'ok': True, 'agents': {'rick': 'running', 'morty': 'running'}}, {'ok': True}, asyncio.TimeoutError()])
        try:
            with patch('connector.load_groups', return_value={'freq-devs': ['morty', 'rick']}):
                result = await control.control_group('stop', 'freq-devs')
            self.assertFalse(result['ok'])
            self.assertIn('Stopped Morty', result['message'])
            self.assertIn('rick: outcome uncertain', result['message'])
            self.assertEqual(control.control.await_count, 3)
        finally:
            await control.close()
            control.db.close()


if __name__ == '__main__':
    unittest.main()
