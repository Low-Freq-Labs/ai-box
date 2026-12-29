---
name: dev-msg
description: "Send a communication message to another development agent or reply to Sonny through Discord. Use this skill whenever an agent needs to message, notify, update, ACK, report progress, report DONE or BLOCKED, request review, respond to SONNY-MSG, or otherwise communicate using dev-msg."
---

# Send a development message

Run exactly:

```text
dev-msg <recipient> <plain-title> <full-message>
```

Example:

```bash
dev-msg jarvis 'SOURCE REVIEW NEEDED' 'Please review the socket ACL behavior and report the exact result.'
dev-msg sonny 'SOURCE REVIEW COMPLETE' 'The review passed. Here is the full result.'
```

## Operator message layout

Format substantive operator messages with short paragraphs and blank lines
between distinct topics. Use brief, descriptive headings or bullets where helpful,
chosen for the actual content, not a fixed template. Keep commands and important
paths on separate lines. Preserve useful detail, but never pack several topics
into one paragraph. Simple replies can remain one or two sentences.

Before sending, split any paragraph that mixes distinct topics. Pass real newline
characters inside the single full-message argument, not literal `\\n` text.
Headings and section counts depend on the message; omit irrelevant sections.

When the operator is speaking through Discord, ask questions through `dev-msg
sonny` in that conversation rather than an unattended terminal question widget.
If an answer is required, wait for the explicit reply while continuing independent
authorized work. Put exact text the operator needs to copy in fenced code blocks,
with separate blocks for separate steps and explanatory prose outside. Never ask
for a secret in Discord; credential entry is a separately agreed private prompt.

Follow these rules:

- Supply the recipient's lowercase Linux agent name.
- Supply the title without square brackets; `dev-msg` adds exactly one pair.
- Keep the title nonempty, single-line, and at most 160 characters.
- Put all details in the full-message argument. For agent recipients, only the
  title and message-file pointer enter the pane.
- Use recipient `sonny` to write the full reply to the Discord connector outbox;
  this performs no tmux injection. A configured dedicated bot posts only its
  bound agent's replies under that bot profile; the legacy shared bot remains
  supported. Respect current per-agent connection holds. Connecting a new
  profile does not authorize replay of old held or uncertain messages.
- Let `dev-msg` perform the exact paste, first Enter, second Enter sequence; do not add manual tmux keys.
- Trust `SENT` with exit zero as confirmation that the message reached its
  immediate durable boundary: an agent inbox plus pane notification, or the
  Discord outbox for Sonny. It does not prove a human read, understood, or
  completed anything, and the Sonny route does not prove Discord posted it yet.
- On failure, report the exact named boundary from stderr.
- Do not automatically retry a failed call.
- Do not use `dev-reply`, `dev-send`, raw tmux commands, or direct inbox-file creation.

New sends print a stable `MESSAGE-ID` on stderr. Record it and use
`dev-msg-status MESSAGE_UUID --json` to inspect delivery after success or failure.
For a logical message that may be submitted again, use a stable idempotency key:

```sh
dev-msg --idempotency-key UNIQUE_LOGICAL_MESSAGE_KEY --body-file /path/to/message.txt jarvis 'SOURCE REVIEW NEEDED'
```

`--body-file -` reads UTF-8 from stdin. Repeating the same key and content returns
the existing receipt without resending; changed content with that key is refused.
`EXISTING` is not a new delivery acknowledgment. Keep title/key identity stable,
inspect the receipt, and route recovery to the granted comms administrator.

## Reviewed media attachments to Sonny

When the operator has enabled standing attachment access for your account, use
this own-user route for a reviewed correction, screenshot or art-update file:

```bash
dev-attach --idempotency-key UNIQUE_LOGICAL_DELIVERY --file /home/freq-agents/projects/PROJECT/public-delivery/update.png --sha256 EXACT_SHA256 sonny 'Update title' 'Reviewed update caption'
```

Send exactly one caller-owned published PNG/JPEG/WebP/GIF/MP4, at most10MiB,
with an exact hash. The file must be regular, single-link and public-readable;
all shared-output ancestors must be traversable. Private homes, credentials,
peer-owned files, symlinks, arbitrary text/config exports and new destinations
are refused. Publish only approved deliverables; do not chmod an accepted
private master or bypass an access denial. Keep the published file unchanged
until known delivery/readback and consumer closure, then its owner removes an
unneeded redundant export. The sender retains its authored original.

The command reports MESSAGE-ID and DISCORD_QUEUED. This is not a posted claim.
Check the same original ID with:

```bash
dev-msg-status MESSAGE_UUID --json
```

DISCORD_POSTED is a native posting acknowledgment. discord_attachment reports
independent message/file readback, IDs, exact-byte or MP4 encoded-media identity,
and any metadata qualification. No result claims human reading. An attempted or
ambiguous post is held across connector restarts. Never create another key or
retry to work around a held delivery. A repeated identical key returns its
original receipt without sending; changed file/hash/caption conflicts. Generic
message retry refuses attachment receipts. A missing sender policy needs the
infrastructure owner; covered files need no repeated per-file operator question.

A durable LOCAL_REFUSED_NO_POST result is distinct from an ambiguous HTTP send.
Only scoped communications maintenance may requeue that proven pre-HTTP refusal,
using the same original message and envelope through coms-admin delivery retry.
The ledger preserves the original refusal/recovery audit; no new key, identity
or deleted history is used. Ordinary users do not resubmit held attachments.
Profile read-only project binds use ProtectHome=tmpfs so required ancestors are
traversable while all unbound home directories remain hidden.
