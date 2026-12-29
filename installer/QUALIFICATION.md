# Installer qualification — ai-box-sync-20261228-attachments-r1

Standing reviewed outgoing media now uses the normal-user dev-attach command,
an exact content hash and the sender's existing dedicated profile. The Root-owned
sender policy is disabled by default; site-specific senders, tokens, destinations
and read-only service binds are excluded from this release. No new identity or
credential handoff is added. One published caller-owned image or MP4 up to10MiB
is supported. Private source paths, peer-owned files, symlinks/hardlinks, unsafe
file types and changed hashes/metadata are refused. No media spool is written.

One durable original envelope precedes one native POST. Ambiguous sends remain
held through connector restart. Native posting is committed before independent
message/attachment readback, so a failed GET never replays a POST. Safe receipt
metadata exposes native IDs and exact byte or encoded MP4 payload identity;
Discord metadata normalization and unavailable readback remain qualified.
No signed attachment URLs, conversation bodies or credentials are returned by
status. Generic message retry refuses attachments; stable keys bind file hashes.

139 relevant infrastructure checks pass:69 existing connector/control/login/
dedicated,44 core/inbound/outbound attachment,9 receipt and17 portable Discord
setup/enrollment checks. New checks cover own-user publication, private/peer/
symlink/FIFO/type/hash refusals, native multipart payload and original readback,
unsafe CDN rejection, metadata-only MP4 changes, idempotent media binding and
no replay after ambiguous POST or failed GET/restart. Initial normal sandbox
root-directory listing refusal was repaired with O_PATH traversal, without
relaxing the sandbox or reading private homes.

Both selected actual owner users submitted their reviewed media through the
installed command and native posting/readback passed. The image has exact-byte
identity; the MP4 retains exact encoded media with Discord metadata changes.
The first native mount refusal is preserved with its unchanged-namespace/code
reachability reconciliation and scoped same-original recovery; no HTTP attempt
was replayed blindly. New pre-HTTP refusals are separately durable, and only
scoped maintenance may requeue that exact proven refusal. Generic uncertainty
and posted outcomes remain unconditionally held. Two existing bot services and
the bounded metadata broker recovered native readiness; agent panes and tokens
were untouched. Four portable consistency checks also pass; the root-only case
remains explicitly skipped under this normal caller.

Actual owner-user delivery, connected readiness and persistent site-policy
acceptance are separately retained infrastructure evidence.
Synthetic fixtures do not establish human reading, artistic acceptance, clean
installation or reboot recovery. No full live installer, agent-pane restart,
credential change or paused creative-project resumption is performed.

# Installer qualification — ai-box-sync-20261221-discord-r4

Only the standalone control profile exposes agents/start/stop slash commands.
Individual bot profiles retire their own matching managed slash commands while
keeping ordinary messages/replies. Superseded separate group commands are also
retired; unrelated commands are preserved. Existing start/stop autocomplete
shows individual agents only. Typed team or exact named-group targets work in
the same field. All selected members are validated against the actual lifecycle
roster before effects; team resolves to that current roster. Already-correct
states are skipped and partial failure/uncertainty remains visible.

Successful individual cards show only Started/Stopped and the agent name, with
no message ID, pane, connect instructions or final period.110 isolated checks
pass:69 connector/control/login/dedicated,24 core/attachment and17 unchanged
setup/enrollment. New cases cover concise success, honest failure, hidden typed
group targets, exact named members, stale membership refusal before effects,
partial timeout, authorization and control-only command registration/retirement.

No real agent start/stop is submitted for qualification. Only bot connections
reload; actual gateway readiness and registered commands are verified separately.
Operator UI and real group effects remain external tests. Maintained/embedded
hashes, deterministic builds, redacted scans and actual release downloads are
verified. No full live installer, fresh-machine installation or reboot is run.

# Installer qualification — ai-box-sync-20261221-discord-r3

Every dedicated agent profile and the standalone control bot now starts a
bounded hourglass acknowledgment after persistent inbound identity admission,
before an accepted message waits behind ordered delivery. A slower reaction
cannot reorder messages. Native delivery still controls the final result.
The hourglass is removed before adding a check, cross or warning. If removal
is not acknowledged, no second result reaction is added; native delivery and
its retained status are independent. Failed or uncertain delivery retains its
no-replay boundary. Other operators and duplicate messages trigger neither
feedback nor duplicate delivery. Pending bodies remain process-held; this is
not a durable content replay queue.

One hundred two isolated infrastructure checks pass:61 connector/control/login/
dedicated,24 core/attachment and17 setup/enrollment. Added cases cover admission
before feedback, queued feedback during delivery, slow-reaction ordering,
duplicate admission during and after delivery, reaction timeout, failure cleanup,
unauthorized input, direct-agent feedback, remove-before-result on success and
failure, and no second reaction after uncertain removal. Dispatch stays ordered.

The deployed update changes only owned communications programs, tests and docs.
Bot connections are reloaded after active inbound deliveries finish. Agent
sessions, credentials and retained ledgers remain unchanged. Native gateway
readiness is verified separately. Actual operator timing and stop/start effects
remain separately qualified by live operator tests; isolated tests do not prove
those external outcomes. No full live installer, fresh-machine install or reboot
is performed. Maintained hashes, deterministic builds, embedded hashes, redacted
scans and actual release-download comparisons accompany publication.

# Installer qualification — ai-box-sync-20261221-discord-r2

Independent agent bot identities now coexist with a standalone control-only bot
for named-group messaging and fleet lifecycle commands. The control profile is
explicitly rejected if it is a registered agent. It never pumps, reads, enrolls
or posts agent reply outboxes. Individual bots keep their own sender/lifecycle
scope. Only the coordinator admits group prefixes; named memberships remain
operator-selected and team resolves to the current communications roster.
Persistent inbound attempt/delivery guards and partial-failure no-replay remain.

Generic staged enrollment accepts one hidden terminal token into Root-only
storage, then a separate noninteractive apply reuses an accepted connection and
checks intended/explicit application identity, exact operator ownership, intent,
unique app binding and actual effective channel permissions before activation.
Missing server access retains staged input. A new agent enrolls old own envelopes
without posting history; a control-only profile has no agent outbox cutover.
Private credentials and deployment/group/operator IDs remain excluded from source.

Ninety-one isolated infrastructure checks pass:50 top-level connector/control/
login/dedicated checks,24 core/attachment checks and17 setup/enrollment checks.
They include actual-roster team expansion, exact named recipients, one router,
control/agent separation, other-operator refusal, partial/ambiguous delivery,
private input protections, identity/intent/member-permission refusal, duplicate
application/coordinator refusal and cutover-before-enable. The dedicated test
fixture now uses the correct async teardown, closing connections and restoring
patches between cases.

Native deployment preserves existing agent processes and the old shared hold.
Operator questions are routed through Discord by maintained messaging guidance;
this is not a claim that native Codex async tools were globally removed. Actual
control-bot gateway authentication, group/UI interaction, fresh-machine install
and reboot remain separately recorded deployment qualifications. Later Discord
Unknown Message responses do not justify replay of retained original receipts.
Source/installer parity, deterministic builds, manifest verification, redacted
scans and actual release-download comparisons accompany publication. No full
installer is rerun on the configured host.

# Installer qualification — ai-box-sync-20261215-r1

Startup messaging now supports an optional operator-owned instruction file for a
single account. The ordinary read-only orientation and fresh startup pause remain
the default. A selected account can instead honor existing authorized autonomous
work after verifying its handoff; this configuration grants no new authority or
privilege and cannot revoke a specific operator pause.

The directory is root:root0755; a selected file must be root:root0644, regular,
non-symlink, single-link and at most32768bytes. Unsafe selections fail before
message storage. Selection is self-only and no caller-controlled source override
is added. The compact notification follows the selected instructions rather than
contradicting them with a mandatory default pause. No account policy is shipped
in the installer or published source.

Fifty-four offline startup/comms tests passed in private mount/PID/network
namespaces with a read-only host root and temporary fixture filesystem. Checks
cover account selection, unchanged peer/default pause, unsafe directory/file,
symlink/hardlink/size refusal, ordinary message/receipt behavior, bounded prompt
recognition and real fixture tmux delivery/readback. Native acceptance checks the
actual installed executable and stored message body, not only a notification
label. One deployment initially updated only the maintained installed copy;
actual-entrypoint verification found the second executable copy and corrected it
without replaying or rewriting the earlier stored message.

Component/installer copies and operator documentation match. Maintained hashes,
two deterministic builds, all embedded hashes, redacted tree/history scans and
actual release-download comparisons accompany publication. Site-specific policy,
authorization evidence, accounts and credentials remain excluded. No full live
installer replay, new reboot, fresh-machine installation, future provider session
or application/book acceptance is established by this system change.

# Installer qualification — ai-box-sync-20261210-r1

Shared CLI installation and the generated native shared-tool updater now set
umask022 explicitly. A restrictive calling environment previously made public
vendor package files inaccessible to ordinary agent accounts. Native execution
of the repaired updater under inherited0077 was observed with0022; its actual
registry check and ordinary-user Codex/Claude version commands passed. Private
runtime download/cache directories still use native mktemp protection. No vendor
application code, account, authentication file or running agent was changed.

The installer asset and deployed updater helper have exact source parity. Shell
syntax, maintained-source hashes, deterministic builds, embedded source hashes,
redacted public tree/history scans and actual release downloads accompany this
publication. Fleet-specific update schedules and storage guards remain private
site configuration and are not added to the portable installer.

This release does not qualify a fresh-machine installation, a forced new vendor
package install under the repaired mask, a new host reboot, real provider calls
or application behavior. The live installer was not replayed. Earlier package,
login and boot qualifications remain in the prior revisions below.

# Installer qualification — ai-box-sync-20261209-r1

This revision synchronizes the installer with the accepted deployed developer
release: uv 0.13.13, refreshed Semgrep dependency hashes and the refreshed web QA
lock. The Semgrep version and exact local compatibility policy are unchanged.
The native updater passed security audits for 67 Semgrep dependencies, three
fonttools dependencies and the web QA lock, then passed ordinary-user tool
acceptance before selecting this release. Existing package extraction tests,
local dependency compatibility checks and deterministic source/installer checks
are recorded with this publication. No application or framework was changed.

This release does not qualify a full fresh-machine installation, real expired
provider recovery or an actual host/guest reboot. The first maintenance run
stopped before reboot when these package-input changes were detected; it
restored sessions and scheduling. New-boot acceptance is a separate step. The
live installer was not replayed.

# Earlier login qualification — ai-box-sync-20261208-r2

This revision adds the operator `ai-box status` and `ai-box login` coordinator,
safe local per-agent authentication status, and before/after Discord pane
inspection. Explicit sign-in/setup dialogs are not submitted as chat input;
visible token errors produce attention feedback rather than a green delivery
reaction. Existing sessions and separate credential stores are preserved.

Relevant checks cover native-output redaction to fixed states, operator and
registry restrictions, maintenance-lock refusal, no unnecessary login for
authenticated profiles, pending-challenge reuse, named-user native login,
noninteractive refusal, onboarding/pane detection, no paste into login/setup
dialogs, token errors before/after delivery, post-delivery inspection failure,
existing message handling, authorization, deduplication and retained receipts.
The actual operator account's installed status and no-change login path passed
for seven registered agents; the live Discord/control services returned active.

This does not qualify a deliberately expired real provider session, every
possible future runtime screen, a new browser approval, a full fresh-machine
installation, or actual post-reboot recovery. Pane feedback remains an
observation rather than agent acknowledgement. No live credential was revoked
to manufacture a failure, and no message was automatically replayed. Source
hashes, deterministic builds, embedded hashes, redacted scans and downloaded
release assets are verified as part of publication. The live installer is not
replayed to deploy these targeted files.

## Earlier developer-package qualification

This maintenance revision updates the accepted shared developer package inputs and the Semgrep local dependency compatibility policy. It preserves the vendor scanner and the native security audits. The unmodified 1.187.0 dependency plan selected eight known vulnerabilities; the exact local policy selects MCP1.30.0, OpenTelemetry1.45.2 with instrumentation0.66b2, and wcmatch11.2. All67resolved Python dependencies pass OSV; the fonttools dependency lock and refreshed web QA lock also pass their native security audits.

The Semgrep candidate passed network-isolated native checks for the full dependency graph, recursive include/exclude target selection, prompt rejection of the advisory multi-star input, MCP factory/registration/authentication refusal/session limits/removal, and local telemetry requests/thread propagation and OTLP trace/log export. MCP uses a fixture verifier and disabled external issuer discovery. These are local packaging qualifications, not upstream support or live provider acceptance.

The final immutable developer release eccddd4f6faa476aaf3c passed the installed native devtools-accept command from Jarvis's actual ordinary agent session, including command resolution, Python environments, native build/debugger, YAML/database clients, Semgrep rule execution, profiling, image/font conversion, Chromium/Firefox/WebKit rendering and accessibility, local HTTP tools, clean-secret fixture and release write protection. The earlier candidate passed too; the second run was required by the reviewed uv/delta/DuckDB package changes. No project application or framework was tested or changed.

Current binary inputs include uv0.13.12, delta0.23.0 and DuckDB1.5.6. Actual native uv hash-locked compilation/environment creation and delta local diff checks passed. DuckDB1.5.6 version/query checks passed; the default2.0.1 Linux binary failed SIGILL on the current CPU and remains held. No project database migration is selected. Portable APT cron remains intentionally present even though the prior installed release manifest omits it.

Source syntax/hash checks, deterministic installer builds, embedded hash verification, public-tree/history secret scans and downloaded distribution hashes accompany the release. The unchanged board/comms suites retain their prior qualification; they were not rerun for this dependency-only change. Earlier broader qualification remains in prior commits/releases, including ai-box-sync-20261202-r1.

**Not qualified by this release:** complete fresh-machine installation, actual full ai-box OS/Node/Codex update completion, CPU cold boot, all fleet reboots, live model/Discord/provider authentication, or project application acceptance. Those maintenance steps remain separately gated. The live VM was not reinstalled; publication does not restart agents or guest services.

See [PORTABLE-INSTALL.md](PORTABLE-INSTALL.md) and [source maintenance](../docs/SOURCE-MAINTENANCE.md).

## Early disk alarms and storage housekeeping —2026-12-22

The root monitor samples capacity every minute after explicit site notification configuration, warning at75%, escalating at80% and recovering at70%. Durable per-route attempt records prevent automatic replay after unknown/failed delivery. Ten isolated checks cover thresholds, recovery hysteresis, initial critical state, no repeated delivery, simulated process death, unsafe/corrupt state, df-style reserved-space accounting and routing. Native service/timer and actual existing-agent/Discord notification acceptance are recorded privately by the infrastructure owner. The initial agent-route wrapper timed out despite the alert arriving; no resend was performed. This remains distinct from a future natural75% crossing, reboot persistence, full-disk/downstream-outage reporting and a clean installation.

Portable installation supplies the program, units and guides but enables no personal routing unless an operator-selected config already exists. Common instruction templates and the managed storage skill add immediate purpose-based cleanup, preserving source, compact useful evidence, unique inputs and needed recovery. The monitor does not remove workloads, release leases, weaken storage floors or change the emergency reserve.
# Installer qualification — ai-box-sync-20261222-capacity-r2

Admission now charges all active ledger commitments on every inspected
filesystem, conservatively covering Linux device renumbering at reboot. No
ledger migration, automatic release or weaker capacity floor is introduced.
The added regression verifies changed-device and expired commitments, byte and
inode accounting, explicit exclusion/release, and continued renewal refusal
when output identity changes. All nine host maintenance tests pass with their
required root fixture; all six storage cases also pass as an ordinary owner
outside the restricted agent filesystem sandbox. The installed broker was
replaced only while idle in accept and with its mutation lock held. Actual
ordinary-client inspection includes both previously omitted reservations;
ledger rows remain unchanged across deployment.

The host installer carries the operator-selected quiet kernel console setting.
Its live sysctl readback is zero console verbosity; journal logging remains
enabled. No full installer or reboot was run. Deterministic build, maintained
and embedded hashes, public-data exclusion and actual release asset download
verification accompany publication. These checks do not qualify a fresh
installation, restore, future load or physical-host storage repair.

## December22 immutable runtime dependency maintenance guidance

The portable VM administration skill and source-maintenance documentation now
describe narrow immutable system dependencies, inherited sandbox diagnosis,
same-inode entry locking, fresh normal owner contexts and private site-override
maintenance. The portable sandbox source and its default permissions are
unchanged; this release grants no site-specific owner or path access.

Documentation/skill source hashes, embedded payload hashes and deterministic
installer construction qualify distribution parity. A separately authorized
private host correction has its own actual build, installed bytes, original
runner closure and fresh native runner facts. Its owner access/isolation and
application results remain separately recorded; they are not inferred from this
public documentation release. No full installer, reboot or fresh-machine
installation was performed for these guidance changes.
