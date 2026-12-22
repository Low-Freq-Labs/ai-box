#!/usr/bin/python3 -I
"""Bounded disk alarms, with durable one-attempt delivery per threshold event."""
import argparse
import fcntl
import json
import math
import os
from pathlib import Path
import pwd
import re
import stat
import subprocess
import tempfile
import time
import uuid

CONFIG = Path('/etc/freq-ai-setup/disk-alert.json')
STATE = Path('/var/lib/freq-disk-alert')


def save(path, value):
    data = (json.dumps(value, sort_keys=True) + '\n').encode()
    if len(data) > 32768:
        raise ValueError('disk alarm state exceeds bound')
    fd, name = tempfile.mkstemp(prefix='.state-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def sample(mount):
    v = os.statvfs(mount)
    used = (v.f_blocks - v.f_bfree) * v.f_frsize
    free = v.f_bavail * v.f_frsize
    if used + free <= 0:
        raise ValueError('filesystem capacity unavailable')
    return {'percent': used * 100 / (used + free), 'available_bytes': free}


def event_for(state, percent, config):
    warning = config.get('warning_percent', 75)
    critical = config.get('critical_percent', 80)
    recovery = config.get('recovery_percent', 70)
    if not 0 <= recovery < warning < critical <= 100:
        raise ValueError('invalid disk alarm thresholds')
    level = 2 if percent >= critical else 1 if percent >= warning else 0
    if state['episode'] and percent <= recovery:
        state.update(episode=None, highest=0)
        return 'recovered'
    if level > state['highest']:
        state['episode'] = state['episode'] or str(uuid.uuid4())
        state['highest'] = level
        return 'critical' if level == 2 else 'warning'
    return None


def notify(sender, route, key, title, body, source):
    command = ['/usr/sbin/runuser', '-u', sender, '--']
    if route == 'agent':
        command += ['/usr/local/bin/service-alerts', 'send', source]
        args = {'input': body}
    else:
        command += ['/usr/local/bin/dev-msg', '--idempotency-key', key,
                    'sonny', title, body]
        args = {}
    try:
        result = subprocess.run(command, text=True, capture_output=True,
                                timeout=10, **args)
        receipt = re.search(r'MESSAGE-ID: ([0-9a-f-]{36})', result.stderr)
        return {'state': 'accepted' if result.returncode == 0 else 'failed-no-auto-retry',
                'exit': result.returncode,
                'message_id': receipt.group(1) if receipt else None}
    except subprocess.TimeoutExpired:
        return {'state': 'uncertain-timeout-no-auto-retry'}
    except OSError:
        return {'state': 'execution-failed-no-auto-retry'}


def check(config, directory, get_sample=sample, send=notify):
    directory.mkdir(mode=0o700, exist_ok=True)
    meta = directory.lstat()
    if not stat.S_ISDIR(meta.st_mode) or meta.st_uid != os.geteuid() or meta.st_mode & 0o077:
        raise ValueError('unsafe disk alarm state directory')
    lock = os.open(directory / 'lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        path = directory / 'state.json'
        if path.exists() or path.is_symlink():
            meta = path.lstat()
            if (not stat.S_ISREG(meta.st_mode) or meta.st_uid != os.geteuid()
                    or meta.st_nlink != 1 or meta.st_mode & 0o077 or meta.st_size > 32768):
                raise ValueError('unsafe disk alarm state file')
            state = json.loads(path.read_text())
            if state.get('schema') != 1 or state.get('highest') not in (0, 1, 2):
                raise ValueError('invalid disk alarm state')
        else:
            state = {'schema': 1, 'episode': None, 'highest': 0, 'events': []}
        observed = get_sample(config.get('mount', '/'))
        percent = observed['percent']
        if not math.isfinite(percent) or not 0 <= percent <= 100:
            raise ValueError('invalid observed disk percentage')
        kind = event_for(state, percent, config)
        state['last_sample'] = dict(observed, checked_epoch=time.time())
        if kind is None:
            save(path, state)
            return {'event': None, **state['last_sample']}
        key = 'disk-alert-' + str(uuid.uuid4())
        name = config.get('name', 'Agent host')
        title = name + ' disk ' + kind
        body = (f'{name} root disk is {percent:.1f}% used, with '
                f'{observed["available_bytes"] / 1024**3:.1f} GiB available. '
                f'Warning at {config.get("warning_percent", 75)}%; '
                f'critical at {config.get("critical_percent", 80)}%. '
                + ('Capacity has recovered.' if kind == 'recovered' else
                   'Review output admission and remove verified obsolete temporary data.'))
        event = {'key': key, 'kind': kind, 'created_epoch': time.time(),
                 'title': title, 'body': body, 'deliveries': {}}
        state['events'] = state['events'][-7:] + [event]
        save(path, state)
        routes = ['agent'] + (['operator'] if config.get('notify_operator', False) else [])
        for route in routes:
            # Consume the attempt before crossing a messaging boundary. A crash,
            # failure or timeout must not silently create duplicate notifications.
            event['deliveries'][route] = {'state': 'attempted-outcome-unknown-no-auto-retry'}
            save(path, state)
            event['deliveries'][route] = send(config['sender'], route, key,
                                             title, body, config['source'])
            save(path, state)
        return {'event': kind, **state['last_sample'], 'deliveries': event['deliveries']}
    finally:
        os.close(lock)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=CONFIG)
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise PermissionError('root-owned disk alarm configuration required')
    meta = args.config.lstat()
    if (not stat.S_ISREG(meta.st_mode) or meta.st_uid != 0 or meta.st_nlink != 1
            or meta.st_mode & 0o022 or meta.st_size > 4096):
        raise ValueError('unsafe disk alarm configuration')
    config = json.loads(args.config.read_text())
    for field in ('sender', 'source'):
        if not re.fullmatch(r'[a-z][a-z0-9-]{0,63}', config[field]):
            raise ValueError('invalid configured notification identity')
    pwd.getpwnam(config['sender'])
    if not (Path('/etc/freq-ai-setup/agents.d') / (config['sender'] + '.conf')).is_file():
        raise ValueError('notification sender is not a registered agent')
    if config.get('mount', '/') != '/' or len(config.get('name', 'Agent host')) > 80:
        raise ValueError('unsupported disk alarm configuration')
    print(json.dumps(check(config, STATE)))


if __name__ == '__main__':
    main()
