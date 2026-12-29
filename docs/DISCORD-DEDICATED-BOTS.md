# Dedicated Discord bots and independent controls

Each registered agent has an independently selected application/token and its own
bot profile. A standalone control-only application handles fleet lifecycle and
named-group routing; it creates no Linux agent and never reads agent outboxes.
The profiles may share one operator-selected channel. Actual IDs, tokens, operator
authority and group membership are deployment state, never public source.

See the [connector guide](../components/discord-connector/README.md) for generic
hidden-token staging, noninteractive authenticated apply, per-agent and standalone
control setup, exact group delivery, history preservation and qualification limits.
The installer includes the matching template/helper/components. Synchronize owned
files individually on a configured host; never rerun the full installer there.

Only selected new instances start. A new agent enrolls previous own envelopes as
held before activation, with no historical replay. A control-only instance has
no agent outbox to enroll. Group fanout is admitted only by the coordinator;
`team` uses the complete current roster. Partial failure retains uncertainty.

Recovery stops/disables only the affected profile. Preserve credentials and the
shared ledger; never roll it back over newer writes. Original posted/attempted
receipts and owner readbacks remain useful evidence when a later Discord GET
returns Unknown Message. Do not infer fresh remote-author verification from that
error or replay the message to manufacture proof. Native affected-client checks,
clean installation and reboot remain distinct acceptance scopes.

Only the control application exposes `/agents`, `/start` and `/stop`. Individual
bots retain ordinary messages/replies and retire their own managed slash menus.
Start/stop suggestions list individual agents only; an operator may still type
`team` or an exact named group in the same field. Named groups keep operator
membership and team resolves to the current roster. Successful individual replies
contain only the action and agent name, without terminal metadata or ending
punctuation. Partial failure remains explicit; uncertain effects are not replayed.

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
