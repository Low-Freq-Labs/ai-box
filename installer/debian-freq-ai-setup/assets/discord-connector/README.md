# Discord profiles and AI-box controls

Each registered agent can use its own Discord application, bot profile and private
token in the same operator-selected server/channel. Agent replies show `[Title]`
and body; their real bot profile supplies the name and icon. A separate control
application can provide fleet commands and group routing without impersonating an
agent. The original shared-bot mode remains available for existing installations.

## Private token enrollment

Prepare the connector once with `setup-discord --prepare-only`. On a prepared
host, register the new Linux agent before adding its bot. Stage its token with:

```bash
sudo update-discord --stage-token --agent example
```

This command has one hidden terminal prompt. It creates a new Root-only staged
file and starts nothing. It refuses nonterminal input, unsafe paths, existing
profiles and already-staged input. Never put tokens in arguments, chat or Git.

The infrastructure administrator can then reuse an accepted connection's
operator/server/channel without more terminal questions:

```bash
sudo update-discord --apply-staged --agent example --connection existing-agent
```

Application identity, bot/operator ownership, Message Content Intent, unique app
binding and actual effective channel permissions are checked before writing a
profile or starting a service. Per-member channel overrides are supported. A bot
whose name does not identify the requested profile requires an explicit expected
`--application-id`. A missing server invite/access returns the correct invite link
and retains the private input; finish the invite and rerun before activation.

Agent profiles use `/etc/freq-ai-setup/discord/agents/example.json`, a Root-only
`example.token` loaded with systemd credentials, and the explicitly enabled
`freq-discord@example.service`. A failed partial activation requires actual-state
inspection before recovery. Staging is for new profiles; existing credential
rotation remains a separately selected maintenance operation.

The earlier interactive `setup-discord --agent example` and
`update-discord --agent example` interfaces remain supported. Ordinary operator
questions belong in the connected Discord conversation, not an unattended Codex
question widget. Private token entry is a separately agreed hidden terminal step.

## Separate control application

Create and invite a separate bot, enable Message Content Intent and grant the same
channel permissions. Its profile name is not a Linux agent and creates no account:

```bash
sudo update-discord --stage-token --control-profile ai-box-control
```

```bash
sudo update-discord --apply-staged --control-profile ai-box-control --connection existing-agent
```

Only this explicitly selected control profile enables `control_only`,
`group_router` and `fleet_controls`. Setup refuses a second coordinator for the
same operator/server/channel. It accepts named group prefixes and provides
operator-only `/agents`, `/start` and `/stop`. Typed group targets are accepted
while autocomplete lists only individual agents. It never pumps, reads, enrolls or posts an agent outbox.
It has no agent inbox or private home. Its fleet controls use the existing narrow
local lifecycle bridge; no shell, arbitrary path or peer Root grant is added.

Group membership comes from the Root-owned operator group registry. Named groups
keep their exact selected membership. `team` always resolves to the current
communications roster, including later agents. Only the coordinator admits group
prefixes; individual bots ignore them, avoiding duplicate fanout. Group bodies
identify the selected group and exact recipients. Partial or ambiguous delivery
is reported and retained without replaying the whole group.

## Individual messages and replies

Address an agent using `example message`, a mention of that agent's bot, or a
Discord reply to it. Its lifecycle commands remain scoped to itself. Only the
configured non-bot operator in the configured guild/channel is accepted. Other
agents, groups and unaddressed messages are ignored by individual profiles.

Agents reply through their own normal `dev-msg sonny TITLE BODY`. Native outbox
validation checks schema, filename, mode and the real Linux sender owner. A bot
posts only its bound agent's envelopes; mention expansion is disabled. Long
replies are attached as Markdown. Original envelopes and posted/attempted/held
receipts are retained. An unavailable later Discord message readback does not
justify resending an original acknowledged post.

Before a new agent's first start, setup marks only previously unseen own envelopes
`held-before-bot-cutover`; it posts no historical messages and preserves original
uncertain states. The control-only profile has no outbox cutover. Durable inbound
IDs are written before pane delivery and suppress retries across restarts. A
success reaction means pane delivery, not agent acknowledgment or human reading.
Every dedicated profile shows `⏳` after accepting its addressed message,
including a group waiting behind earlier delivery. The pending reaction is
removed before adding `✅` for completed delivery, `❌` for failure or `⚠️` for a
warning. If Discord does not acknowledge removal, no second result reaction is
added; local delivery and its retained status remain independent. Reaction API
waits are bounded. Input identity admission precedes feedback, and reaction
latency cannot reorder messages. Pending content is process-held; persistent
IDs prevent blind replay after interruption rather than promising a new
automatically replayed message queue.

All profiles use independent process locks and the compatible shared native ledger.

## Files, permissions and readiness

Channel permissions: View Channel, Send Messages, Read Message History, Add
Reactions, Attach Files and Embed Links. Administrator permission is not needed.
The apps use `bot` and `applications.commands` installation scopes. Message Content
Intent is required for ordinary unmentioned messages.

The existing attachment interface validates the complete upload batch before
publication. Limits remain ten files, 10 MiB per file and 50 MiB combined. Pictures,
text/source, PDF and ZIP are supported; ZIPs are retained without extraction and
code is not executed. Media is stored under each recipient's communications media
directory with safe generated names. Links and GIF-picker embeds are not fetched.

The local broker checks pane readiness before delivery. Sign-in dialogs are not
pasted into; post-delivery authentication/attention warnings do not invite blind
resends. See [agent login](../../docs/AGENT-LOGIN.md). Per-agent service setup does
not clear old shared-bot/operator holds or restart unrelated agents.

## Verification and recovery

Run the component's `test_dedicated`, `test_connector`, `test_control` and
`test_login_workflow` suites, its `tests/` discovery and the installer's
`test_*discord*.py` checks. Fixtures cover sender/control separation, dynamic team
membership, selected group scope, partial failure/no replay, private token staging,
identity/permission refusal and cutover-before-enable. Real Discord authentication,
actual owner/operator exchange, clean installation and reboot require separate proof.

Preserve exact program/config before-images before deployment. Recovery stops only
the selected new profile. Keep credentials, original envelopes and receipts; never
restore an old ledger over newer deliveries or automatically reconnect the retired
shared identity. Do not rerun the full installer to synchronize selected files.

## Lifecycle commands belong to the control bot

Only the standalone control profile registers `/agents`, `/start` and `/stop`.
Individual bot profiles provide messages and replies without their own slash
command menus. Matching previously managed agent commands and superseded group
commands are retired from their own application; unrelated commands are preserved.

Start and stop autocomplete lists contain individual agents in the relevant
running/stopped state. Operators may type `team` or an exact registered group
name into that same agent field; group names are never autocomplete suggestions.
Before the first action, all selected group members are validated against the
actual lifecycle roster. Team resolves to that current roster. Individual
success replies are `Started Example` or `Stopped Example`, without message IDs,
pane details, terminal instructions or final periods. Partial failure and
uncertainty remain visible per member; they are not automatically retried.

## Standing reviewed outgoing media

`dev-attach` sends one caller-owned public shared-project PNG/JPEG/WebP/GIF/MP4
(up to10MiB) to the sender's existing dedicated operator conversation. It accepts
an exact SHA256, caption and stable logical idempotency key; credentials remain
inside the connector. The root-owned /etc/freq-ai-setup/discord-attachment-access.json policy defaults to
no enabled senders and must be deliberately configured by the operator. Selected
profile services need a read-only shared-project bind beneath ProtectHome; this
is a site-specific drop-in, never a grant to agent homes or a portable enabled
sender list. Symlinks, private ancestors, peer-owned files, writable peers, unsafe
file types and content/hash races are refused before upload. Files are read into
bounded memory; no media spool/download copy is created.

Receipts bind the attachment path, size, type and hash to the original message.
One POST is admitted durably; ambiguous attempts never replay after restart.
Posting is committed before independent native message/attachment readback.
Safe status includes native IDs and byte/encoded-MP4-media comparison without
signed URLs, tokens or conversation bodies. Readback failure preserves posting
and uncertainty. MP4 metadata normalization is qualified separately from encoded
media identity. The source owner retains an unchanged public export until known
readback/consumer closure, then removes redundant output under their own rules.

A durable LOCAL_REFUSED_NO_POST result is distinct from an ambiguous HTTP send.
Only scoped communications maintenance may requeue that proven pre-HTTP refusal,
using the same original message and envelope through coms-admin delivery retry.
The ledger preserves the original refusal/recovery audit; no new key, identity
or deleted history is used. Ordinary users do not resubmit held attachments.
Profile read-only project binds use ProtectHome=tmpfs so required ancestors are
traversable while all unbound home directories remain hidden.
