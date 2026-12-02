# Installer qualification — ai-box-sync-20261202-r2

This maintenance revision updates the accepted shared developer package inputs and the Semgrep local dependency compatibility policy. It preserves the vendor scanner and the native security audits. The unmodified 1.187.0 dependency plan selected eight known vulnerabilities; the exact local policy selects MCP1.30.0, OpenTelemetry1.45.2 with instrumentation0.66b2, and wcmatch11.2. All67resolved Python dependencies pass OSV; the fonttools dependency lock and refreshed web QA lock also pass their native security audits.

The Semgrep candidate passed network-isolated native checks for the full dependency graph, recursive include/exclude target selection, prompt rejection of the advisory multi-star input, MCP factory/registration/authentication refusal/session limits/removal, and local telemetry requests/thread propagation and OTLP trace/log export. MCP uses a fixture verifier and disabled external issuer discovery. These are local packaging qualifications, not upstream support or live provider acceptance.

The final immutable developer release eccddd4f6faa476aaf3c passed the installed native devtools-accept command from Jarvis's actual ordinary agent session, including command resolution, Python environments, native build/debugger, YAML/database clients, Semgrep rule execution, profiling, image/font conversion, Chromium/Firefox/WebKit rendering and accessibility, local HTTP tools, clean-secret fixture and release write protection. The earlier candidate passed too; the second run was required by the reviewed uv/delta/DuckDB package changes. No project application or framework was tested or changed.

Current binary inputs include uv0.13.12, delta0.23.0 and DuckDB1.5.6. Actual native uv hash-locked compilation/environment creation and delta local diff checks passed. DuckDB1.5.6 version/query checks passed; the default2.0.1 Linux binary failed SIGILL on the current CPU and remains held. No project database migration is selected. Portable APT cron remains intentionally present even though the prior installed release manifest omits it.

Source syntax/hash checks, deterministic installer builds, embedded hash verification, public-tree/history secret scans and downloaded distribution hashes accompany the release. The unchanged board/comms suites retain their prior qualification; they were not rerun for this dependency-only change. Earlier broader qualification remains in prior commits/releases, including ai-box-sync-20261202-r1.

**Not qualified by this release:** complete fresh-machine installation, actual full ai-box OS/Node/Codex update completion, CPU cold boot, all fleet reboots, live model/Discord/provider authentication, or project application acceptance. Those maintenance steps remain separately gated. The live VM was not reinstalled; publication does not restart agents or guest services.

See [PORTABLE-INSTALL.md](PORTABLE-INSTALL.md) and [source maintenance](../docs/SOURCE-MAINTENANCE.md).
