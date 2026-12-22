import json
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
                               add_reaction=AsyncMock())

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


if __name__ == '__main__':
    unittest.main()
