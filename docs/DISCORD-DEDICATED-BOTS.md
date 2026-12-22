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
