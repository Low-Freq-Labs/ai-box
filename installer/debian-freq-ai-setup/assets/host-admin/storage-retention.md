# Shared storage housekeeping

Keep work organized and remove temporary material as soon as its purpose ends.
Do this at the work boundary, rather than leave a future cleanup queue. This
applies equally to developers, service owners and the infrastructure owner.

Before a substantial write, inspect capacity and use the existing storage-budget
admission/supervision procedures. Estimate peak download, extraction, build and
output space together. A reservation is not a quota and does not make a full
filesystem safe. Disk alarms do not replace admission or stopped-writer checks.

Retained source, unique inputs, compact useful provenance/results and needed
current recovery must have a clear purpose and canonical location. Record exact
artifact identity, actual result and limitations. Avoid retaining every bulk
download, extraction, duplicate staging tree, build cache and unused rollback
copy merely because it once helped produce a result. Delete these when finished
or superseded after checking ownership, writers and current dependencies.

Preserve authored source/history, credentials, live runtime and communications
history. A specific unique-data preservation instruction remains a real gate;
resolve it with the operator before deleting that material. Cleanup is not a
reason to erase unread messages or unfinished acceptance evidence. Never enter a
peer's private home or bypass an owner denial. Coordinate exact shared artifacts
with their named owner; infrastructure access does not expand project roles.

Keep a small disposition record for material cleanup: why the files are
obsolete, exact removed/retained scope, relevant owner/writer checks and measured
free space afterward. Do not copy all deleted payload bytes into a second
archive on the same constrained disk. Temporary research downloads and installer
build/download copies follow the same rule once the accepted canonical source,
published bytes and compact verification are retained.

The root disk alarm defaults to75% warning and80% escalation, with recovery at
70%, on a one-minute timer once the operator configures a notification owner.
See disk-alert.md. An alarm never automatically deletes files, releases leases,
stops writers or changes a storage guard. Review the actual consumers and next
work before producing more bulk data.
