# Dedicated Discord bot profiles

The optional dedicated-agent mode binds each real bot application to one registered
agent. Its application/operator/server/channel IDs and token are deployment state,
never public source. See the [connector setup](../components/discord-connector/README.md).

The portable installer includes the service template and matching setup command.
An existing installation may update the connector, setup helper and service
template individually; do not rerun the full installer to synchronize them. Keep
the old shared-bot hold, token, delivery ledger and uncertain deliveries intact.
Only the newly selected instance is enabled and started. Enroll existing messages
before first activation, then authenticate and verify an actual new inbound and
outbound exchange. Per-member channel permission overrides are supported normally.

Recovery stops/disables only the new instance. Restore exact accepted program
before-images when no newer deployment would be overwritten. Retain profile/token
and the shared ledger; never roll a ledger back over newer posted/attempted states.
Older held/uncertain records need a separately reviewed original-identity decision,
not automatic replay. Do not change bot or operator IDs to bypass a refusal.

Qualification includes dedicated sender isolation, explicit addressing, peer and
group refusal, pre-cutover holds, original-identity ambiguous outcomes, persistent
inbound deduplication, setup cancellation and enrollment-before-start. Offline
fixtures do not establish live Discord or clean-machine acceptance.
