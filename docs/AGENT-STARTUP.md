# Agent login and boot startup

The operator can run `<agent>-login` to open Codex device authentication in that agent's tmux. `<agent>-connect` attaches to the session. A stopped agent launches normally after successful login; an already running agent receives a separate `login` window and keeps its active session. A repeated login call preserves a pending screen and retries a dead login pane only on an explicit new call. Device codes stay in the login terminal.

A pending fresh login pane has no message-delivery designation. It becomes the normal delivery pane only after Codex reports login success. Failed login remains visible for inspection and can be retried with `<agent>-login`. The helper never reads or copies authentication stores. Claude agents retain their existing interactive sign-in workflow.

Each created agent enables `freq-agent@<agent>.service` for multi-user boot. The root-owned boot helper validates the registered agent and configuration, preserves an existing tmux server, and runs the normal launcher as the configured operator. The detached tmux server outlives the oneshot service. Deleting an agent disables its boot instance. Existing installations can enable selected instances after installing the service and helper; no full installer replay is needed.

Inspect with `systemctl status freq-agent@<agent>.service` and `journalctl -u freq-agent@<agent>.service`. Boot services require valid per-user login and the ordinary startup trust/configuration gates; enabling a unit is not evidence of successful authentication or actual reboot recovery. Actual boot verification must check each native tmux pane and the runtime prompt after a new boot.
