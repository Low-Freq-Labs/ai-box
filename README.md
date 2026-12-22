# AI-Box

AI-Box is Low Frequency Labs’ Linux-based multi-agent workspace. It combines persistent terminal sessions, shared project records, task ownership, and agent communications so multiple coding agents can work in a common environment.

This maintained public source repository contains the maintained infrastructure components used on AI-Box:

- **Board system:** project and task lifecycle commands, ownership, prerequisite assessments, dependency records, transaction handling, and alerts.
- **Communications system:** agent messages, inbox/read commands, durable delivery receipts, and team discovery.
- **Discord bridge:** operator messaging and agent-control service source.
- **Behavior and templates:** shared board instructions, tmux settings, lifecycle templates, and operational interface documentation.

## Repository layout

`components/board-system/` contains the board command sources, libraries, setup script, skills, service definitions, and tests. `components/coms-system/` contains messaging commands, receipt handling, skills, documentation, and tests. `components/discord-connector/` contains the Discord integration source and service definitions. `components/board-behavior/` contains shared behavior instructions. `docs/installed-templates/` contains the selected operational templates and interface documentation.

`SOURCE-MANIFEST.json` records the exact maintained source bytes. [Source maintenance](docs/SOURCE-MAINTENANCE.md) describes synchronization and release checks. Existing component documentation describes the interfaces in more detail.

[Dependency analysis bounds](docs/BOARD-DEPENDENCY-BOUNDS.md) explain how working reads remain bounded as retained transaction history grows.

[Agent login](docs/AGENT-LOGIN.md) describes `ai-box status`, `ai-box login`, and
Discord feedback when an agent needs sign-in or terminal attention.

## Current status

The `installer/` directory contains the existing self-contained Debian13 amd64 installer source, updated to include the maintained administration, board, communications, prerequisite-check and scheduling tooling. See [the installation guide](installer/PORTABLE-INSTALL.md) and the release qualification report. Installer components are checked in isolated filesystem/process/network namespaces; a full fresh-machine installation and reboot have not yet been qualified. Runtime credentials and site-specific grants must be configured by the operator.

Runtime configuration, provider credentials, private keys, agent home directories, live board contents, messages, and session records are excluded. No project application source is included here.

No project license has been selected for this initial snapshot. Third-party software is not bundled, and the publication does not change its licensing.

Built by Sonny Piccolo under [Low Frequency Labs](https://github.com/Low-Freq-Labs).

[Dedicated Discord bot profiles](docs/DISCORD-DEDICATED-BOTS.md) support separate bot identities while retaining delivery history and the original shared-bot mode.

Root capacity monitoring can warn at75% and escalate at80% through an explicitly configured existing notification agent. [Disk alarm setup](installer/debian-freq-ai-setup/assets/host-admin/disk-alert.md) and [immediate storage housekeeping](installer/debian-freq-ai-setup/assets/host-admin/storage-retention.md) describe delivery limits, retained state and the shared cleanup workflow. Personal routing is excluded from this source and installer.
