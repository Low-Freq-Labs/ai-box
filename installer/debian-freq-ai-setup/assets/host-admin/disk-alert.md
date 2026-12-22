# Early root disk alarms

freq-disk-alert.timer checks root capacity every minute. Warning is75%, critical
is80%, and recovery is70%. Usage uses the same used-versus-user-available space
semantics as df, including reserved filesystem blocks. The monitor reads
statvfs; it does not scan workspaces, read payloads, delete files or kill work.

Install the program and units through the normal host tooling installation.
Select an existing registered agent and an enabled service-alert source owned by
that agent. Create root-owned /etc/freq-ai-setup/disk-alert.json, not writable by
other users, with this schema (replace the example identities):

```json
{"sender":"operator-agent","source":"agent-disk-alert","name":"Agent host","mount":"/","warning_percent":75,"critical_percent":80,"recovery_percent":70,"notify_operator":false}
```

notify_operator=true additionally queues a normal dev-msg sonny notification
under the configured agent identity. No token is stored in this configuration;
normal installed messaging authorization and the existing Discord profile apply.
Portable installation does not create personal routing or enable an unconfigured
alarm. After selecting a valid configuration:

```sh
systemctl enable --now freq-disk-alert.timer
systemctl start freq-disk-alert.service
systemctl status freq-disk-alert.timer freq-disk-alert.service --no-pager
```

Verify the actual installed service and the resulting receipt/remote Discord
acknowledgment. A unit exit or durable outbox acknowledgment alone does not prove
the operator received a post. A future threshold crossing, reboot persistence,
unavailable/full-disk reporting and every downstream outage need their own
qualification; fixture checks do not establish those effects.

The root-private /var/lib/freq-disk-alert/state.json records the latest sample
and eight recent threshold-event metadata records. An event consumes each route
attempt durably before sending. While elevated it sends once per threshold;
crossing80% can escalate an earlier75% warning, and dropping to70% starts recovery.
The next later warning is a new episode. No recurring reminder or automatic
retry follows a failed, ambiguous, timed-out or interrupted attempt. Queued
message history remains in the existing communications system.

For unknown delivery, inspect the recorded message ID and normal comms receipt.
Do not reset/delete alarm state or create a fresh message to force a resend.
Use supported reconciliation/recovery with the original identity. A process
death between recording intent and sending can leave an unknown/unattempted
route; inspect it manually rather than treating it as successful delivery.
The same applies to malformed state/configuration or a failed unit.

Rollback disables only freq-disk-alert.timer and preserves configuration, state,
delivery history and any current threshold record. Restore only the backed-up
program/units if selected. The independent emergency reservoir, storage-budget
floors, admission ledger and workload policies are unchanged by this monitor.
