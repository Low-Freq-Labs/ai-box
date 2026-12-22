# Keeping AI-Box source current

Shared-output admission conservatively charges every active reservation against
each inspected filesystem. Device numbers can change at boot; a changed number
must never silently discard a commitment. Different-filesystem outputs may
therefore overreserve. Expiry, byte/inode floors, owner release and output
identity checks retain their existing semantics. The portable host installer
also applies a console-only kernel logging setting: messages remain in the
journal while unsolicited kernel output is suppressed on local consoles.

The AI-Box infrastructure owner maintains this public repository and its portable Debian installer when the deployed system changes. Source synchronization is part of completing a system change and of the owner's session wrap-up.

For an owned infrastructure change:

1. Review the actual deployed program and its maintained source, then preserve the accepted revision and rollback evidence.
2. Update both the `components/` copy and the corresponding `installer/debian-freq-ai-setup/assets/` copy when both exist. Keep matching skills, documentation and meaningful infrastructure tests current.
3. Classify differences explicitly: portable setup and fresh-install behavior may intentionally differ from a configured running host. Exclude live board tasks, messages, session records, credentials, private keys, private homes, site-specific grants and unrelated project applications. Synthetic fixture project/agent names in infrastructure tests are not live project state.
4. Run checks relevant to the changed behavior, check syntax and source hashes, and scan the public tree and Git history for secrets. Rebuild the self-contained installer deterministically and verify its embedded source hashes.
5. Commit and push the reviewed source to the intended repository. Verify the remote commit, publish a versioned installer release without replacing earlier evidence, and verify the actual downloaded assets from that GitHub release. GitHub is the current installer distribution; do not recreate retired NAS mirrors or archive folders.
6. Report exact revisions, checks and limits. Wrap-up is incomplete if a required public-source or installer update is outstanding.

Current launch defaults match the maintained installed template: `gpt-6.1-sol` with `high` reasoning effort. This is parity with the selected deployment default, not a recommendation to migrate models. See the [official configuration reference](https://learn.chatgpt.com/docs/config-file/config-reference) for the settings. Existing agents' model choices and live contracts are not overwritten by a source update.

The repository includes portable setup improvements that are intentionally different from old installed setup helpers: preservation of custom agent contracts, managed stopping checks and caller-owned assessment directories. Developer-tool package inputs reflect accepted managed releases rather than old bootstrap lockfiles. Personal notification destinations and operator-specific authority grants are never exported.

A clean-machine install, reboot and real provider/Discord authentication require their own qualification. Offline fixtures and an installer `--help` check do not establish those outcomes. Never rerun the full installer on a working host just to synchronize source.

The current accepted developer release and installer inputs select Semgrep 1.188.0 with an exact local dependency policy: MCP 1.30.0 and wcmatch 11.2. Upstream now declares the accepted OpenTelemetry 1.45.2/instrumentation 0.66b2 range directly. The vendor scanner is unchanged. Native dependency checking records these packaging exceptions explicitly; OSV audits remain enforced. Offline acceptance covers recursive include/exclude selection, bounded rejection of the reported multi-star input, real MCP sessions with a fixture verifier, and local telemetry export. This establishes local compatibility, not upstream support or live provider authentication.

Current accepted binary inputs include uv 0.13.13, delta 0.23.0 and DuckDB 1.5.6. The DuckDB 2.0 default Linux binary failed with SIGILL on the current guest and remains a major-version hold; no project database migration is implied. The uv upgrade was checked with explicit system-Python environment creation and hash-locked dependency compilation, and delta with a local diff. Managed updates retain their compatibility gates.

The portable APT manifest intentionally includes cron for own-user scheduling even when an older deployed release manifest omits that bootstrap prerequisite. Do not remove it merely to make those manifests identical. Publishing the verified immutable developer release does not establish completion of the separate OS, Node/AI-runtime update or reboot.

Managed planning retains the exactly qualified Semgrep release and records a hold when a newer release has not received local dependency/security qualification. It never silently drops the compatibility policy. An installed release newer than its policy or unavailable qualified selection refuses planning. All audits remain enforced.

The current accepted managed release refreshes the Semgrep lock to cryptography 51.0.1, idna 3.21, pydantic-settings 2.16.4 and uvicorn 0.56.0, and the web QA lock to tldts-core/tldts-icann 7.6.6 and yargs 18.2.1. The exact Semgrep 1.188.0/MCP 1.30.0/wcmatch 11.2 policy remains enforced. Native dependency audits and ordinary-user tool acceptance accompany these inputs; package-source parity alone does not establish a host reboot.

## Public shared CLI package permissions

The AI package installer and generated shared-tool updater set umask022 before
writing public vendor code. Their private temporary cache directories remain
protected by mktemp. Preserve this boundary when invoking the updater from a
root environment with a more restrictive mask: ordinary agent accounts must be
able to execute the shared vendor tools after an update. Site schedules may
add maintenance locking and ordinary-user post-update checks; personal routing,
keys and fleet-specific policies stay outside this public source tree.


## Separate Discord control profile

Agent identity and control-plane routing are distinct. A control-only profile
has no Linux agent and no outbox pump; its explicit group/fleet roles cannot be
attached to an agent profile. Stage new tokens privately, reuse a selected
connection only after authenticated qualification, and preserve every historical
posted/attempted/held state. Test exact group membership and actual-roster team
expansion along with lifecycle/operator restrictions. Current native credentials,
group members, Discord IDs and operator routing preferences stay site-private.

## Root capacity alarms and retention

Maintain disk_alert.py, its service/timer, installation integration, meaningful threshold/delivery checks, storage-budget skill and matching common instruction templates together. The operator-selected disk-alert.json and alert state/delivery IDs are site runtime data and must never be embedded in a portable release. Current policy and qualification are documented in installer/debian-freq-ai-setup/assets/host-admin/{disk-alert.md,storage-retention.md}; generic portable installation does not infer recipients or enable unconfigured personal alerts. Preserve the root emergency reservoir and admission semantics.

## Isolated immutable runtime dependencies

A supported owner tool's declared Root-owned immutable runtime dependency is a
platform prerequisite, distinct from another agent's private files. Diagnose the
actual owner-process failure using both Unix permissions and inherited sandbox
rules. Preserve private-home isolation and scope any selected correction to the
required owner, fixed dependency and operation. Broad directory grants, copied
application helpers and privileged verifier proxies are not repairs for a
missing narrow platform dependency.

Keep reviewed site-policy source, installed binary/build pins, authority and
current rollback privately maintained. Portable baseline policy remains separate;
public source and installer qualification must explicitly exclude the site grant.
Before updating a native sandbox or planning a reinstall, consult the current
override record and reconcile it deliberately instead of overwriting it with a
generic baseline. Do not rerun the full installer to synchronize a single repair.

Stage and compile outside the existing entry lock, verify bounded native
replacements under the same lock inode and release it before owner lifecycle
work. An existing domain cannot be relaxed by reattaching it or spawning children.
Use the supported normal lifecycle, owner checkpoint and genuine fresh context;
then obtain actual owner access and negative isolation results. A source review,
Root-readable file or successful build cannot replace those observations.
Restoring old policy does not revoke already admitted contexts or bytes read.
