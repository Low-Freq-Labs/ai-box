#!/usr/bin/env python3
"""One authenticated operator, one guild/channel, one connector process."""
import asyncio
import fcntl
import hashlib
import json
import logging
import os
from pathlib import Path
import pwd
import re
import sqlite3
import stat
import socket
import sys
from types import SimpleNamespace

import aiohttp
import discord
from discord import app_commands
from datetime import datetime, timezone
from freq_discord_bot import FreqDiscordClient
from freq_groups import load_groups
import attachments as media_delivery
from urllib.parse import urlparse
from freq_discord_core import ConnectorConfig, ConnectorError, color_for

NAME = re.compile(r"^[a-z][a-z0-9-]{0,31}$")
FILE = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{6}_\d+_\d+_([a-z][a-z0-9-]{0,31})\.json$")
LIMIT = 1024 * 1024


class SafeDiscordLog(logging.Handler):
    """Expose failure locations without logging message bodies or interaction tokens."""
    def emit(self, record):
        if record.exc_info and record.exc_info[0]:
            trace = record.exc_info[2]
            locations = []
            while trace:
                locations.append(f'{Path(trace.tb_frame.f_code.co_filename).name}:{trace.tb_lineno}')
                trace = trace.tb_next
            print(f'DISCORD_ERROR type={record.exc_info[0].__name__} trace={",".join(locations)}', flush=True)
        else:
            print(f'DISCORD_LOG level={record.levelname} source={record.name}', flush=True)


def roster(root):
    return sorted(p.name for p in Path(root).iterdir()
                  if NAME.fullmatch(p.name) and p.name not in ('sonny', 'freq-discord')
                  and not p.is_symlink() and p.is_dir()
                  and (p / 'inbox').is_dir() and not (p / 'inbox').is_symlink())


def authorized(config, interaction):
    return (not interaction.user.bot
            and interaction.user.id == config['user_id']
            and interaction.guild_id == config['guild_id']
            and interaction.channel_id == config['channel_id'])


def read_record(path, agents):
    match = FILE.fullmatch(path.name)
    if not match:
        raise ValueError('invalid filename')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        meta = os.fstat(stream.fileno())
        if not stat.S_ISREG(meta.st_mode) or stat.S_IMODE(meta.st_mode) != 0o660 or meta.st_size > LIMIT:
            raise ValueError('invalid record metadata')
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError('oversize record')
    record = json.loads(raw)
    if not isinstance(record, dict) or set(record) not in ({'schema', 'sender', 'title', 'message'},
            {'schema', 'sender', 'title', 'message', 'attachments'}):
        raise ValueError('invalid schema')
    if type(record['schema']) is not int or record['schema'] not in (1, 2):
        raise ValueError('invalid schema version')
    if any(not isinstance(record[k], str) or not record[k].strip() for k in ('sender', 'title', 'message')):
        raise ValueError('invalid fields')
    sender = record['sender']
    if sender not in agents or sender != match[1] or pwd.getpwuid(meta.st_uid).pw_name != sender:
        raise ValueError('sender ownership mismatch')
    if record['schema']==2:
        media_delivery.validate_record(record)
    elif 'attachments' in record:
        raise ValueError('Attachments require schema2')
    return record, meta, hashlib.sha256(raw).hexdigest()


class Connector(FreqDiscordClient):
    def __init__(self, config, token, state):
        self.bound_agent = config.get('agent')
        self.group_router = config.get('group_router', False)
        if type(self.group_router) is not bool:
            raise ValueError('group_router must be a boolean')
        self.fleet_controls = config.get('fleet_controls', False)
        if type(self.fleet_controls) is not bool:
            raise ValueError('fleet_controls must be a boolean')
        self.control_only = config.get('control_only', False)
        if type(self.control_only) is not bool:
            raise ValueError('control_only must be a boolean')
        if self.control_only and not (self.bound_agent and self.group_router and self.fleet_controls):
            raise ValueError('Control-only profiles require an explicit profile, group router and fleet controls')
        if (self.group_router or self.fleet_controls) and not self.control_only:
            raise ValueError('Group and fleet roles require a separate control-only profile')
        if self.control_only and self.bound_agent in roster(config['coms_root']):
            raise ValueError('The control profile must not be a registered agent')
        if self.bound_agent is not None:
            if (not isinstance(self.bound_agent, str) or not NAME.fullmatch(self.bound_agent)
                    or self.bound_agent in ('sonny', 'freq-discord', 'team')):
                raise ValueError('Invalid dedicated agent')
            if not re.fullmatch(r'[1-9][0-9]*', str(config.get('application_id', ''))):
                raise ValueError('Dedicated bot requires its application ID')
        frontend = ConnectorConfig(
            sonny_user_id=config['user_id'], guild_id=config['guild_id'],
            channel_id=config['channel_id'], agent_colors={},
            coms_root=Path(config['coms_root']), outbox=Path(config['outbox']),
            dev_msg=Path(config.get('dev_msg', '/usr/local/bin/dev-msg')))
        super().__init__(frontend)
        self.site, self.token, self.state = config, token, state
        self.db = sqlite3.connect(state / 'deliveries.sqlite')
        self.db.execute('CREATE TABLE IF NOT EXISTS deliveries (name TEXT PRIMARY KEY, digest TEXT, status TEXT)')
        self.db.execute('CREATE TABLE IF NOT EXISTS delivery_receipts (name TEXT PRIMARY KEY, remote_id TEXT, boundary TEXT, updated_at TEXT)')
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('CREATE TABLE IF NOT EXISTS inbound_receipts (application_id TEXT, message_id TEXT, status TEXT, PRIMARY KEY(application_id,message_id))')
        self.db.execute('CREATE TABLE IF NOT EXISTS attachment_receipts (name TEXT PRIMARY KEY, safe_json TEXT)')
        self.db.commit()
        self.seen = set()
        self.rejected = set()
        self.delivery_lock = asyncio.Lock()
        self.pending_progress = set()
        self.worker = None
        self.tree = app_commands.CommandTree(self)
        self.control_cache = (0.0, {})

    def addressed_content(self, message):
        """A bot sharing a channel ignores messages addressed to another agent."""
        if self.bound_agent is None:
            return message.content
        text = message.content
        mention = re.match(r'^\s*<@!?' + re.escape(str(self.site['application_id'])) + r'>\s*[:,]?\s*(.*)$', text, re.S)
        if mention:
            if self.control_only:
                text = mention[1]
            else:
                return self.bound_agent + ' ' + mention[1]
        if not self.control_only and re.match(r'^\s*' + re.escape(self.bound_agent) + r'(?:[:,])?(?:\s|$)', text, re.I):
            return text
        if self.group_router:
            prefix = re.match(r'^\s*([A-Za-z][A-Za-z0-9_-]*)(?:[:,])?(?:\s|$)', text)
            if prefix:
                name = prefix[1].lower()
                if name == 'team' or name in load_groups(self.config.groups_path):
                    return text
        if self.control_only:
            return None
        reference = getattr(message, 'reference', None)
        author = getattr(getattr(reference, 'resolved', None), 'author', None)
        if author and author.bot and str(author.id) == str(self.site['application_id']):
            return self.bound_agent + ' ' + text
        return None

    def _is_authorized_message(self, message):
        return (super()._is_authorized_message(message)
                and (self.bound_agent is None or self.addressed_content(message) is not None))

    async def _deliver_inbound(self, message):
        if self.bound_agent is None:
            return await super()._deliver_inbound(message)
        key = (str(self.site['application_id']), str(message.id))
        admitted = self.db.execute(
            'SELECT status FROM inbound_receipts WHERE application_id=? AND message_id=?', key).fetchone()
        if admitted != ('attempted',):
            raise ConnectorError('delivery', 'Incoming message was not admitted; no delivery was attempted.')
        proxy = SimpleNamespace(content=self.addressed_content(message), id=message.id,
                                attachments=message.attachments)
        # Failure or interruption leaves 'attempted' held across restarts.
        warnings = await super()._deliver_inbound(proxy)
        self.db.execute('UPDATE inbound_receipts SET status=? WHERE application_id=? AND message_id=?',
                        ('delivered', *key))
        self.db.commit()
        return warnings

    async def control(self, action, agent=None):
        if (self.bound_agent and not self.fleet_controls and action != 'list'
                and agent != self.bound_agent):
            return {'ok': False, 'message': f'This bot handles only {self.bound_agent}.'}
        request = {'action': action}
        if agent is not None:
            request['agent'] = agent
        async def exchange():
            reader, writer = await asyncio.open_unix_connection('/run/freq-agent-control.sock', limit=131072)
            try:
                writer.write(json.dumps(request).encode() + b'\n')
                await writer.drain()
                return json.loads(await reader.readline())
            finally:
                writer.close()
                await writer.wait_closed()
        result = await asyncio.wait_for(exchange(), 35)
        if self.bound_agent and not self.fleet_controls and action == 'list' and isinstance(result, dict) and result.get('ok'):
            result['agents'] = {k: v for k, v in result.get('agents', {}).items() if k == self.bound_agent}
            result['attention'] = {k: v for k, v in result.get('attention', {}).items() if k == self.bound_agent}
        return result

    async def _agent_attention(self, recipient):
        try:
            result = await asyncio.wait_for(self.control('inspect', recipient), 8)
        except (OSError, ValueError, asyncio.TimeoutError) as error:
            raise ConnectorError('agent status', 'Cannot check the agent pane. No pane delivery was attempted; '
                                 'inspect /agents and the operator terminal before retrying.') from error
        states = ('running', 'stopped', 'login_required', 'login_warning', 'setup_required', 'unavailable', 'unknown')
        if not isinstance(result, dict) or not result.get('ok') or result.get('state') not in states:
            raise ConnectorError('agent status', 'Agent pane status is unavailable. No pane delivery was attempted.')
        return result['state']

    async def on_interaction(self, interaction):
        # CommandTree handles dispatch; this hook records no payload or token.
        print(f'DISCORD_INTERACTION type={interaction.type.value} authorized={authorized(self.site, interaction)}', flush=True)

    async def choices(self, interaction, current, state):
        if not authorized(self.site, interaction):
            return []
        now = asyncio.get_running_loop().time()
        try:
            if now - self.control_cache[0] > 2:
                result = await asyncio.wait_for(self.control('list'), 2)
                if not result.get('ok'):
                    return []
                self.control_cache = (now, result['agents'])
            excluded = {'team', *load_groups(self.config.groups_path)}
            return [app_commands.Choice(name=name, value=name)
                    for name, value in self.control_cache[1].items()
                    if name not in excluded and value == state and current.lower() in name][:25]
        except (OSError, ValueError, asyncio.TimeoutError):
            return []

    async def control_group(self, action, group):
        """Expand one selected group through the existing lifecycle bridge."""
        if action not in ('start', 'stop'):
            raise ValueError('Unsupported team action')
        if not (self.control_only and self.fleet_controls):
            return {'ok': False, 'message': 'Group controls belong to the separate control bot.'}
        if not isinstance(group, str):
            return {'ok': False, 'message': 'Choose a registered group.'}
        groups = load_groups(self.config.groups_path)
        if group != 'team' and group not in groups:
            return {'ok': False, 'message': 'Unknown group. No lifecycle actions submitted.'}
        listed = await self.control('list')
        if not isinstance(listed, dict):
            return {'ok': False, 'message': 'Cannot read the registered team. No lifecycle actions submitted.'}
        agents = listed.get('agents')
        if not listed.get('ok') or not isinstance(agents, dict):
            return {'ok': False, 'message': 'Cannot read the registered team. No lifecycle actions submitted.'}
        if any(not isinstance(name, str) or not NAME.fullmatch(name)
               or name in ('team', 'sonny', 'freq-discord') for name in agents):
            return {'ok': False, 'message': 'Invalid team roster. No lifecycle actions submitted.'}
        selected = sorted(agents) if group == 'team' else groups[group]
        if not selected or any(name not in agents for name in selected):
            return {'ok': False, 'message': 'Group has no members or contains an unavailable agent. No lifecycle actions submitted.'}
        expected = 'stopped' if action == 'start' else 'running'
        target = 'running' if action == 'start' else 'stopped'
        completed = 'started' if action == 'start' else 'stopped'
        lines, ok = [], True
        for name in selected:
            state = agents[name]
            if state == target:
                lines.append(f'{name.capitalize()} is already {target}')
                continue
            if state != expected:
                ok = False
                lines.append(f'{name}: unknown state; check /agents. No action submitted.')
                continue
            try:
                result = await self.control(action, name)
                if not isinstance(result, dict):
                    raise ValueError('Invalid lifecycle response')
                if result.get('ok'):
                    lines.append(f'{completed.capitalize()} {name.capitalize()}')
                else:
                    ok = False
                    detail = str(result.get('message', 'Lifecycle request failed.'))[:180]
                    lines.append(f'{name}: {detail}')
            except (OSError, ValueError, asyncio.TimeoutError):
                ok = False
                lines.append(f'{name}: outcome uncertain; check /agents before retrying.')
        return {'ok': ok, 'message': '\n'.join(lines) or 'No registered agents.'}

    async def control_team(self, action):
        return await self.control_group(action, 'team')

    async def management(self, interaction, action, agent=None):
        if not authorized(self.site, interaction):
            await interaction.response.send_message('Not authorized here.', ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        try:
            is_group = action in ('start', 'stop') and (agent == 'team' or agent in load_groups(self.config.groups_path))
            if is_group:
                result = await self.control_group(action, agent)
            else:
                result = await self.control(action, agent)
            self.control_cache = (0.0, {})
            if action == 'list' and result.get('ok'):
                attention = result.get('attention', {})
                lines = [f"{'⚠️' if attention.get(name) in ('login_required', 'login_warning', 'setup_required', 'unavailable', 'unknown') else '✅' if state == 'running' else '🚫' if state == 'stopped' else '⚠️'} **{name}** — {state}"
                         + (f"; {attention[name].replace('_', ' ')}" if attention.get(name) not in (None, 'running', 'stopped') else '')
                         for name, state in result['agents'].items()]
                pages, page = [], ''
                for line in lines:
                    if len(page) + len(line) > 3800:
                        pages.append(page)
                        page = ''
                    page += line + '\n'
                pages.append(page or 'No registered agents.')
                for page in pages:
                    await interaction.followup.send(embed=discord.Embed(title='Agents', description=page, colour=0xA855F7), ephemeral=True)
                return
            output = result.get('message', 'Lifecycle request failed.')[:3500]
            if result.get('ok') and action in ('start', 'stop') and not is_group:
                output = f"{'Started' if action == 'start' else 'Stopped'} {agent.capitalize()}"
            embed = discord.Embed(title=('Success' if result.get('ok') else 'Unable to complete'),
                                  description=output, colour=0x36C98F if result.get('ok') else 0xD83C3E)
        except (OSError, ValueError, asyncio.TimeoutError):
            embed = discord.Embed(title='Control unavailable', colour=0xD83C3E,
                                  description='Check /agents before retrying; the previous action may have completed.')
        await interaction.followup.send(embed=embed, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

    def define_commands(self):
        guild = discord.Object(id=self.site['guild_id'])
        if self.bound_agent and not self.control_only:
            return guild, ()
        @self.tree.command(name='agents', description='Show registered agents and their running state', guild=guild)
        async def agents(interaction: discord.Interaction):
            await self.management(interaction, 'list')
        @self.tree.command(name='start', description='Start a stopped agent', guild=guild)
        async def start(interaction: discord.Interaction, agent: str):
            await self.management(interaction, 'start', agent)
        @start.autocomplete('agent')
        async def start_choices(interaction: discord.Interaction, current: str):
            return await self.choices(interaction, current, 'stopped')
        @self.tree.command(name='stop', description='Stop a running agent', guild=guild)
        async def stop(interaction: discord.Interaction, agent: str):
            await self.management(interaction, 'stop', agent)
        @stop.autocomplete('agent')
        async def stop_choices(interaction: discord.Interaction, current: str):
            return await self.choices(interaction, current, 'running')
        return guild, (agents, start, stop)

    def retired_command(self, command):
        name, description = command.get('name'), command.get('description')
        if self.control_only:
            return (name, description) in {
                ('start-group', 'Start the members of a selected group'),
                ('stop-group', 'Stop the members of a selected group')}
        if self.bound_agent:
            return (name, description) in {
                ('agents', 'Show registered agents and their running state'),
                ('start', 'Start a stopped agent'),
                ('stop', 'Stop a running agent')}
        return False

    async def setup_hook(self):
        if self.bound_agent and str(self.application_id) != str(self.site['application_id']):
            raise RuntimeError('Token does not belong to the configured application')
        # Preserve the existing service/config/state, but use the new ordinary
        # message UI. Upsert only our lifecycle commands, preserving unrelated commands.
        guild, commands = self.define_commands()
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"https://discord.com/api/v10/channels/{self.site['channel_id']}",
                headers={'Authorization': f'Bot {self.token}'}) as response:
                if response.status != 200:
                    raise RuntimeError(f'channel access HTTP {response.status}')
                channel = await response.json()
                if str(channel.get('guild_id')) != str(self.site['guild_id']):
                    raise RuntimeError('Configured channel does not belong to the configured server')
            url = f'https://discord.com/api/v10/applications/{self.application_id}/guilds/{guild.id}/commands'
            headers = {'Authorization': f'Bot {self.token}'}
            for command in commands:
                async with session.post(url, headers=headers, json=command.to_dict(self.tree)) as response:
                    if response.status not in (200, 201):
                        raise RuntimeError(f'command registration HTTP {response.status}')
            async with session.get(url, headers=headers) as response:
                if response.status != 200:
                    raise RuntimeError('Cannot inspect previous commands')
                previous = await response.json()
            for command in previous:
                if self.retired_command(command):
                    async with session.delete(url + '/' + command['id'], headers=headers) as response:
                        if response.status != 204:
                            raise RuntimeError('Cannot retire obsolete lifecycle command')
                elif (command.get('name') == 'msg'
                    and command.get('description') == 'Send a message to a development agent'
                    and [o.get('name') for o in command.get('options', [])] == ['agent', 'message']):
                    async with session.delete(url + '/' + command['id'], headers=headers) as response:
                        if response.status != 204:
                            raise RuntimeError('Cannot retire previous /msg command')
        if not self.control_only:
            self.worker = asyncio.create_task(self.pump())

    async def progress_reaction(self, message, clear=False):
        """Bounded feedback cannot prevent delivery when the Discord reaction API fails."""
        try:
            operation = (message.remove_reaction('⏳', self.user) if clear
                         else message.add_reaction('⏳'))
            await asyncio.wait_for(operation, 2)
            return True
        except (discord.HTTPException, OSError, asyncio.TimeoutError):
            print('DISCORD_PROGRESS_REACTION_FAILED action=' + ('clear' if clear else 'add'), flush=True)
            return False

    async def _result_reaction(self, message, reaction):
        if self.bound_agent and reaction == '🚫':
            reaction = '❌'
        if message.id in self.pending_progress:
            self.pending_progress.remove(message.id)
            if not await self.progress_reaction(message, clear=True):
                # Keep delivery independent, but do not add a second reaction
                # when removal was not acknowledged by Discord.
                return
        await super()._result_reaction(message, reaction)

    async def on_message(self, message):
        if not self._is_authorized_message(message):
            return
        # Admission contains no await: event-loop peers cannot claim the same
        # identity before it is committed. Queued groups get feedback before
        # waiting for the existing ordered delivery lock.
        try:
            if self.bound_agent and self.db.execute(
                    'SELECT 1 FROM inbound_receipts WHERE application_id=? AND message_id=?',
                    (str(self.site['application_id']), str(message.id))).fetchone():
                return
            if message.id in self.seen:
                return
            self.seen.add(message.id)
            if len(self.seen) > 10000:
                self.seen = {message.id}
            if self.bound_agent:
                self.db.execute('INSERT INTO inbound_receipts VALUES (?,?,?)',
                                (str(self.site['application_id']), str(message.id), 'attempted'))
                self.db.commit()
        except (OSError, sqlite3.Error):
            await self._show_failure(message, ConnectorError(
                'local storage', 'Incoming admission failed; delivery may be incomplete. Do not resend blindly.'))
            return
        if self.bound_agent:
            self.pending_progress.add(message.id)
        progress = asyncio.create_task(self.progress_reaction(message)) if self.bound_agent else None
        try:
            async with self.delivery_lock:
                # Acquire in arrival order before awaiting the acknowledgment;
                # a slower reaction must not reorder consecutive messages.
                if progress:
                    await progress
                await super().on_message(message)
        except OSError:
            await self._show_failure(message, ConnectorError(
                'local storage', 'Local storage failed; delivery may be incomplete. Do not resend blindly.'))
        finally:
            if progress:
                await progress
                if message.id in self.pending_progress:
                    self.pending_progress.remove(message.id)
                    await self.progress_reaction(message, clear=True)

    async def close(self):
        if self.worker:
            self.worker.cancel()
            try:
                await self.worker
            except asyncio.CancelledError:
                pass
        await super().close()

    async def on_ready(self):
        address = os.environ.get('NOTIFY_SOCKET')
        if address:
            if address.startswith('@'):
                address = '\0' + address[1:]
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as notify:
                notify.connect(address)
                notify.sendall(b'READY=1\nSTATUS=Discord connected')
        print('DISCORD_CONNECTED', flush=True)

    async def post_record(self, record):
        if self.control_only:
            raise ValueError('Control-only profiles do not post agent replies')
        sender = record['sender']
        # Identity files are root-owned; read the color on each post so newly
        # created agents need no connector restart or copied color registry.
        colors = {}
        identity = Path('/etc/freq-ai-setup/identities') / f'{sender}.conf'
        try:
            match = re.search(r"FREQ_USER_TRUECOLOR='([0-9]+);([0-9]+);([0-9]+)'",
                              identity.read_text())
            if match:
                rgb = tuple(map(int, match.groups()))
                if all(0 <= part <= 255 for part in rgb):
                    colors[sender] = rgb[0] << 16 | rgb[1] << 8 | rgb[2]
        except FileNotFoundError:
            pass
        title = f"[{record['title']}]" if self.bound_agent else f"{sender.upper()}-MSG: [{record['title']}]"
        embed = discord.Embed(title=title[:256], colour=color_for(sender, colors))
        if self.bound_agent is None:
            embed.timestamp = datetime.now(timezone.utc)
            embed.set_footer(text=f'{sender} · agent reply')
        embed.description = record['message'] if len(record['message']) <= 4096 else 'Full reply attached.'
        payload = {'embeds': [embed.to_dict()], 'allowed_mentions': {'parse': [], 'replied_user': False}}
        kwargs = {'json': payload}
        if record.get('schema') == 2:
            if self.bound_agent != sender:
                raise ValueError('Media require the sender’s existing dedicated profile')
            media = record['attachments'][0]
            try:
                data = media_delivery.load_media(record)
            except (OSError, ValueError) as error:
                raise media_delivery.LocalMediaRefusal(str(error)) from error
            payload['attachments'] = [{'id': 0, 'filename': media['filename']}]
            form = aiohttp.FormData()
            form.add_field('payload_json', json.dumps(payload))
            form.add_field('files[0]', data, filename=media['filename'], content_type=media['content_type'])
            kwargs = {'data': form}
        elif len(record['message']) > 4096:
            form = aiohttp.FormData()
            form.add_field('payload_json', json.dumps(payload))
            form.add_field('files[0]', record['message'].encode(),
                           filename=f'{sender}-reply.md', content_type='text/markdown')
            kwargs = {'data': form}
        # One HTTP attempt. Persist failure/uncertainty instead of blindly reposting.
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=45)) as session:
            async with session.post(
                f"https://discord.com/api/v10/channels/{self.site['channel_id']}/messages",
                headers={'Authorization': f'Bot {self.token}'}, **kwargs) as response:
                if response.status != 200:
                    raise RuntimeError(f'Discord HTTP {response.status}')
                receipt = await response.json()
                if not receipt.get('id'):
                    raise RuntimeError('Discord omitted the message receipt')
                return str(receipt['id'])

    async def verify_attachment(self, record, remote_id):
        """Independent native message and bounded original attachment readback, no POST."""
        expected = record['attachments'][0]
        original = media_delivery.load_media(record)
        endpoint = f"https://discord.com/api/v10/channels/{self.site['channel_id']}/messages/{remote_id}"
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=45)) as session:
            async with session.get(endpoint, headers={'Authorization': f'Bot {self.token}'}) as response:
                if response.status != 200:
                    raise ValueError('Native message readback unavailable')
                message = await response.json()
            items = message.get('attachments', [])
            if (str(message.get('id')) != remote_id or str(message.get('channel_id')) != str(self.site['channel_id'])
                    or str(message.get('author', {}).get('id')) != str(self.site['application_id'])
                    or len(items) != 1 or items[0].get('filename') != expected['filename']
                    or items[0].get('size') != expected['bytes']
                    or len(message.get('embeds', [])) != 1
                    or message['embeds'][0].get('description') != record['message']
                    or message['embeds'][0].get('title') != f"[{record['title']}]"):
                raise ValueError('Native message/attachment identity differs')
            url = items[0].get('url', '')
            parsed = urlparse(url)
            if parsed.scheme != 'https' or parsed.hostname not in ('cdn.discordapp.com', 'media.discordapp.net'):
                raise ValueError('Unrecognized native attachment host')
            async with session.get(url, headers={'User-Agent': 'AI-Box-Attachment-Verification/1.0'}, allow_redirects=False) as response:
                if response.status != 200:
                    raise ValueError('Native attachment download unavailable')
                chunks, count = [], 0
                async for chunk in response.content.iter_chunked(65536):
                    count += len(chunk)
                    if count > media_delivery.MAX_BYTES:
                        raise ValueError('Native attachment exceeds bound')
                    chunks.append(chunk)
                served = b''.join(chunks)
        digest = hashlib.sha256(served).hexdigest()
        exact = len(served) == expected['bytes'] and digest == expected['sha256']
        media_equal = exact
        if not exact and expected['content_type'] == 'video/mp4':
            media_equal = media_delivery.mp4_payload(original) == media_delivery.mp4_payload(served)
        return {'status': 'READBACK_VERIFIED' if exact else 'MEDIA_PAYLOAD_VERIFIED_METADATA_CHANGED' if media_equal else 'READBACK_DIFFERENT',
                'message_id': remote_id, 'attachment_id': str(items[0]['id']),
                'filename': expected['filename'], 'bytes': len(served),
                'source_sha256': expected['sha256'], 'served_sha256': digest,
                'byte_identity': exact, 'encoded_media_identity': media_equal,
                'message_readback_http': 200, 'attachment_readback_http': 200,
                'post_attempts': 1, 'human_read_claimed': False}

    async def deliver(self, path):
        if self.control_only:
            raise ValueError('Control-only profiles never read agent outboxes')
        record, meta, digest = read_record(path, roster(self.site['coms_root']))
        if self.bound_agent and record['sender'] != self.bound_agent:
            raise ValueError('Outbox sender does not belong to this bot')
        previous = self.db.execute('SELECT digest,status FROM deliveries WHERE name=?', (path.name,)).fetchone()
        if previous:
            if previous[0] != digest or previous[1] not in ('posted', 'retry-local-ready'):
                return
        if not previous or previous[1] == 'retry-local-ready':
            self.db.execute('INSERT OR REPLACE INTO deliveries VALUES (?,?,?)', (path.name, digest, 'attempted'))
            self.db.commit()
            # 'attempted' stays held after ambiguous HTTP/ACK failure, including
            # a successful remote post followed by local disk exhaustion.
            self.db.execute('INSERT OR REPLACE INTO delivery_receipts VALUES (?,?,?,?)',
                            (path.name, None, 'BEFORE_REMOTE_POST', datetime.now(timezone.utc).isoformat()))
            self.db.commit()
            try:
                remote_id = await self.post_record(record)
            except media_delivery.LocalMediaRefusal as error:
                # This exception is constructed only before ClientSession/POST.
                self.db.execute('UPDATE deliveries SET status=? WHERE name=?', ('local-refused', path.name))
                self.db.execute('INSERT OR REPLACE INTO delivery_receipts VALUES (?,?,?,?)',
                                (path.name, None, 'ATTACHMENT_LOCAL_REFUSED', datetime.now(timezone.utc).isoformat()))
                self.db.execute('INSERT OR REPLACE INTO attachment_receipts VALUES (?,?)',
                                (path.name, json.dumps({'status': 'LOCAL_REFUSED_NO_POST',
                                 'error': str(error)[:300], 'post_attempts': 0, 'human_read_claimed': False})))
                self.db.commit()
                return
            self.db.execute('UPDATE deliveries SET status=? WHERE name=?', ('posted', path.name))
            self.db.execute('INSERT OR REPLACE INTO delivery_receipts VALUES (?,?,?,?)',
                            (path.name, remote_id, 'REMOTE_ID_RECORDED', datetime.now(timezone.utc).isoformat()))
            self.db.commit()
            if record.get('schema') == 2:
                try:
                    proof = await self.verify_attachment(record, remote_id)
                except Exception as error:
                    proof = {'status': 'POSTED_READBACK_UNAVAILABLE', 'message_id': remote_id,
                             'error_type': type(error).__name__, 'post_attempts': 1,
                             'human_read_claimed': False}
                self.db.execute('INSERT OR REPLACE INTO attachment_receipts VALUES (?,?)',
                                (path.name, json.dumps(proof, sort_keys=True)))
                self.db.commit()
        current = path.lstat()
        if (current.st_dev, current.st_ino, current.st_mtime_ns, current.st_size) != (meta.st_dev, meta.st_ino, meta.st_mtime_ns, meta.st_size):
            raise ValueError('outbox record changed during delivery')
        # Retain the original envelope. The delivery ledger suppresses reposting.
        # An operator may later archive by identity; successful delivery is not
        # permission to delete unread/history or diagnostic evidence.

    async def pump(self):
        await self.wait_until_ready()
        while not self.is_closed():
            for path in sorted(Path(self.site['outbox']).glob('*.json')):
                if self.bound_agent:
                    match = FILE.fullmatch(path.name)
                    if not match or match[1] != self.bound_agent:
                        continue
                if path.name in self.rejected:
                    continue
                if self.db.execute("SELECT 1 FROM deliveries WHERE name=? AND status!='retry-local-ready'",(path.name,)).fetchone():
                    continue
                try:
                    await self.deliver(path)
                except Exception as error:
                    self.rejected.add(path.name)
                    # Never log tokens, interaction payloads, or message contents.
                    print(f'OUTBOX_HELD file={path.name} boundary={type(error).__name__}', flush=True)
            await asyncio.sleep(2)


def hold_existing(config, state):
    if config.get('control_only'):
        raise ValueError('Control-only profiles do not enroll agent outboxes')
    """Enroll a new identity without publishing pre-cutover queued messages."""
    agent = config.get('agent')
    if not isinstance(agent, str) or not NAME.fullmatch(agent):
        raise ValueError('Cutover requires a dedicated agent')
    db = sqlite3.connect(state / 'deliveries.sqlite')
    db.execute('CREATE TABLE IF NOT EXISTS deliveries (name TEXT PRIMARY KEY, digest TEXT, status TEXT)')
    held = 0
    with db:
        for path in sorted(Path(config['outbox']).glob('*.json')):
            match = FILE.fullmatch(path.name)
            if not match or match[1] != agent:
                continue
            record, meta, digest = read_record(path, roster(config['coms_root']))
            before = db.total_changes
            db.execute('INSERT OR IGNORE INTO deliveries VALUES (?,?,?)',
                       (path.name, digest, 'held-before-bot-cutover'))
            held += db.total_changes - before
    db.close()
    return held


def main():
    config = json.loads(Path(os.environ.get('FREQ_DISCORD_CONFIG', '/etc/freq-ai-setup/discord/config.json')).read_text())
    instance = os.environ.get('FREQ_DISCORD_AGENT')
    if config.get('agent') != instance:
        raise ValueError('Service instance does not match dedicated agent configuration')
    state = Path('/var/lib/freq-discord')
    suffix = '-' + instance if instance else ''
    lock = (state / ('connector' + suffix + '.lock')).open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    if sys.argv[1:] == ['--hold-existing']:
        print(json.dumps({'held_existing': hold_existing(config, state), 'messages_posted': 0}))
        return
    if sys.argv[1:]:
        raise ValueError('Unsupported connector argument')
    if instance and config.get('cutover_enrolled') is not True:
        raise ValueError('Dedicated bot requires explicit queued-message cutover enrollment')
    credentials = Path(os.environ['CREDENTIALS_DIRECTORY'])
    token = (credentials / 'bot-token').read_text().strip()
    client = Connector(config, token, state)
    client.run(token, log_handler=SafeDiscordLog(), log_level=logging.WARNING)


if __name__ == '__main__':
    main()
