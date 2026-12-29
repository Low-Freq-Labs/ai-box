"""Own-user, hash-bound reviewed-media delivery; no credentials or new destination."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import stat
import sys
import tempfile
import time
from datetime import datetime
from zoneinfo import ZoneInfo

POLICY = Path('/etc/freq-ai-setup/discord-attachment-access.json')
PROJECTS = Path('/home/freq-agents/projects')
OUTBOX = Path('/var/lib/freq-agents/discord/outbox')
MAX_BYTES = 10 * 1024 * 1024
FIELDS = {'path', 'filename', 'bytes', 'sha256', 'content_type'}


class LocalMediaRefusal(ValueError):
    """Raised only before a native HTTP request can exist."""



def permitted(sender, policy=POLICY):
    fd = os.open(policy, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as f:
        s = os.fstat(f.fileno())
        if not stat.S_ISREG(s.st_mode) or s.st_uid != 0 or s.st_mode & 0o022 or s.st_size > 4096:
            raise ValueError('Unsafe attachment-access policy')
        d = json.load(f)
    if (not isinstance(d, dict) or set(d) != {'schema', 'agents'} or d['schema'] != 1
            or not isinstance(d['agents'], list) or sender not in d['agents']):
        raise ValueError('Standing attachment access is not configured for this sender')


def media_type(data, filename):
    extension = Path(filename).suffix.lower()
    kinds = {'.png': ('image/png', data.startswith(b'\x89PNG\r\n\x1a\n')),
             '.jpg': ('image/jpeg', data.startswith(b'\xff\xd8\xff')),
             '.jpeg': ('image/jpeg', data.startswith(b'\xff\xd8\xff')),
             '.gif': ('image/gif', data[:6] in (b'GIF87a', b'GIF89a')),
             '.webp': ('image/webp', data[:4] == b'RIFF' and data[8:12] == b'WEBP'),
             '.mp4': ('video/mp4', len(data) >= 12 and data[4:8] == b'ftyp')}
    kind, valid = kinds.get(extension, ('', False))
    if not valid:
        raise ValueError('Only matching PNG, JPEG, WebP, GIF or MP4 reviewed media are supported')
    return kind


def read_media(path, sender, expected, projects=PROJECTS):
    """Walk with directory FDs: never follow a user-controlled symlink or FIFO."""
    path = Path(path)
    if not path.is_absolute() or '..' in path.parts or not path.is_relative_to(projects):
        raise ValueError('Media must be a published file beneath the shared projects root')
    if not re.fullmatch(r'[0-9a-f]{64}', expected):
        raise ValueError('An exact SHA256 is required')
    owner = pwd.getpwnam(sender).pw_uid
    fd = os.open('/', os.O_PATH | os.O_DIRECTORY)
    try:
        for part in path.parts[1:-1]:
            next_fd = os.open(part, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = next_fd
            # No private ancestor is made readable by the connector.
            if not os.fstat(fd).st_mode & 0o011:
                raise ValueError('Publish the file under traversable shared output directories')
        source = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        with os.fdopen(source, 'rb') as stream:
            before = os.fstat(stream.fileno())
            if (not stat.S_ISREG(before.st_mode) or before.st_uid != owner or before.st_nlink != 1
                    or not before.st_mode & 0o004 or before.st_mode & 0o022
                    or not 0 < before.st_size <= MAX_BYTES):
                raise ValueError('Media must be caller-owned, single-link, public-readable, nonwritable by peers and at most10MiB')
            data = stream.read(MAX_BYTES + 1)
            after = os.fstat(stream.fileno())
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise ValueError('Media changed while being read')
        if len(data) != before.st_size or hashlib.sha256(data).hexdigest() != expected:
            raise ValueError('Media byte count or SHA256 mismatch')
        filename = path.name
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,119}', filename):
            raise ValueError('Publish media with a safe filename, at most120characters')
        return data, dict(path=str(path), filename=filename, bytes=len(data), sha256=expected,
                          content_type=media_type(data, filename))
    finally:
        os.close(fd)


def validate_record(record):
    attachments = record.get('attachments')
    if (record.get('schema') != 2 or not isinstance(attachments, list) or len(attachments) != 1
            or not isinstance(attachments[0], dict) or set(attachments[0]) != FIELDS):
        raise ValueError('Exactly one hash-bound media attachment is required')
    a = attachments[0]
    if (type(a['bytes']) is not int or not 0 < a['bytes'] <= MAX_BYTES
            or any(not isinstance(a[k], str) for k in FIELDS - {'bytes'})):
        raise ValueError('Invalid attachment fields')
    if len(record['message']) > 4096:
        raise ValueError('Attachment caption exceeds4096characters')
    return a


def load_media(record):
    a = validate_record(record)
    permitted(record['sender'])
    data, actual = read_media(a['path'], record['sender'], a['sha256'])
    if a != actual:
        raise ValueError('Attachment metadata differs from its admitted original')
    return data


def mp4_payload(data):
    """Compare encoded media when Discord normalizes MP4 metadata; never transcode."""
    at, chunks = 0, []
    while at < len(data):
        if at + 8 > len(data):
            raise ValueError('Invalid MP4 box')
        size, kind = int.from_bytes(data[at:at+4], 'big'), data[at+4:at+8]
        header = 8
        if size == 1:
            if at + 16 > len(data):
                raise ValueError('Invalid extended MP4 box')
            size, header = int.from_bytes(data[at+8:at+16], 'big'), 16
        if size == 0:
            size = len(data) - at
        if size < header or at + size > len(data):
            raise ValueError('Invalid MP4 box size')
        if kind == b'mdat':
            chunks.append(data[at+header:at+size])
        at += size
    if not chunks:
        raise ValueError('No MP4 media payload')
    return hashlib.sha256(b''.join(chunks)).hexdigest()


def queue(sender, title, caption, path, expected, key, receipts, outbox=OUTBOX):
    permitted(sender)
    _, media = read_media(path, sender, expected)
    if not title.strip() or len(title) > 160 or any(c in title for c in '\r\n') or title.startswith('['):
        raise ValueError('Use a nonempty plain single-line title, at most160characters')
    if not caption.strip() or len(caption) > 4096:
        raise ValueError('Use a caption of1to4096characters')
    ident, new, value = receipts.begin('sonny', title, key, caption, attachments=[media])
    if not new:
        return dict(message_id=ident, state=value['state'], existing=True, no_resend=True)
    stamp = datetime.now(ZoneInfo('America/Chicago')).strftime('%Y-%m-%d_%H%M%S_') + str(time.time_ns())
    target = outbox / f'{stamp}_{os.getpid()}_{sender}.json'
    fd, name = tempfile.mkstemp(prefix='.dev-attach-', dir=outbox)
    temp = Path(name)
    try:
        with os.fdopen(fd, 'w') as f:
            os.fchmod(f.fileno(), 0o660)
            json.dump(dict(schema=2, sender=sender, title=title, message=caption, attachments=[media]), f)
            f.flush()
            os.fsync(f.fileno())
        receipts.publish(ident, temp, target, discord=True)
    finally:
        temp.unlink(missing_ok=True)
    return dict(message_id=ident, state='DISCORD_QUEUED', filename=target.name,
                source_sha256=expected, bytes=media['bytes'], posted=False)


def main():
    parser = argparse.ArgumentParser(description='Send one reviewed own-user media file to the existing bound Sonny conversation; never retry an uncertain post.')
    parser.add_argument('--idempotency-key', required=True)
    parser.add_argument('--file', required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('recipient', choices=['sonny'])
    parser.add_argument('title')
    parser.add_argument('caption')
    args = parser.parse_args()
    sys.path.insert(0, '/usr/local/lib')
    import freq_coms_receipts as receipts
    try:
        sender = pwd.getpwuid(os.geteuid()).pw_name
        print(json.dumps(queue(sender, args.title, args.caption, args.file, args.sha256,
                               args.idempotency_key, receipts)))
    except (OSError, ValueError) as error:
        print('ATTACHMENT FAILED: ' + str(error), file=sys.stderr)
        return 1
    return 0
