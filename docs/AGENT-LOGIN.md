# Agent login from the operator terminal

SSH to AI-Box as its configured operator and run:

```sh
ai-box status
ai-box login
```

`status` checks every registered agent's native local Codex login status and
visible tmux pane state. `ai-box status --json` returns only fixed state values,
never terminal text, device codes, tokens or native account output. A locally
signed-in profile is not proof that its next provider request will succeed.

`login` skips agents that report signed in and show no authentication error.
It guides required device logins through the same operator terminal. Complete
each browser approval there. `ai-box login <agent>` explicitly refreshes one
registered agent even if its local status says signed in. Login needs an
interactive terminal; a status check does not. The workflow refuses concurrent
central login and maintenance operations.

If a device challenge is already waiting in the agent's tmux, the command reuses
that challenge instead of generating a competing code. Complete it, then press
Ctrl-b d to return to the remaining checks. Existing agent sessions are
preserved. Stopped agents are not started by the central workflow; use the
normal lifecycle commands when startup is intended. Other runtime types remain
explicitly unsupported by the Codex device-login coordinator.

The command centralizes operator interaction, not credentials. Each agent keeps
its own protected authentication storage and runs native login under its own
Linux identity. Nothing copies or shares authentication stores. Native device
URLs and codes go directly to the operator's terminal, never shared evidence,
the Discord status response, or a command log.

## Discord feedback

Before and immediately after ordinary operator delivery, the connector asks its existing authenticated
control broker for a bounded, read-only pane inspection. An explicit sign-in
dialog produces **AGENT NEEDS SIGN-IN**, naming `ai-box login`, with no paste or
Enter sent to that agent. Setup dialogs and unavailable/unmarked panes also
block delivery with a concrete terminal action. If inspection is unavailable,
the connector refuses rather than claiming delivery without the check.

A visible token-refresh error in an otherwise running session produces a
warning reaction and sign-in card instead of a green delivery check. The
message is still sent once, allowing a turn to recover after authentication
was refreshed externally. Inspect the session and inbox before resending that
message. Group delivery reports individual failures without replaying members
that already received it. `/agents` shows detected login/setup attention while
preserving the running/stopped lifecycle distinction.

Pane inspection recognizes explicit visible dialogs/errors; it is not a provider
validation request or proof that a model read or answered a message. A token can
expire after inspection, and a runtime can display an unrecognized error.
Neither green delivery feedback nor successful device login is agent
acknowledgement. No inbound message is replayed automatically.

The existing `<agent>-login` and `<agent>-connect` commands remain available.
The configured operator or root can run the coordinator; it gives agents no
additional host or credential access.

## Operator-selected startup instructions

The normal startup message keeps its read-only orientation and explicit operator
pause. An operator may select account-specific startup text in the optional
`/etc/freq-ai-setup/startup.d/<agent>.md`. The directory must be root:root0755;
the file must be root:root0644, regular, non-symlink, single-link and at most
32768bytes. An unsafe directory or selected file refuses before message storage.
An absent account file retains the normal default. Selection is self-only and
ignores caller environment overrides. The compact notification directs the agent
to the selected instructions instead of imposing the default pause text.

A selected policy may honor existing operator-authorized autonomous work while
requiring current handoff, board and authority checks. It grants no new privilege
or project scope, and never revokes a specific operator pause. Configure only
accounts the operator selected; the installer ships no account overrides. Local
policies and their operator approval evidence are site state excluded from public
source. Default startup pauses for other accounts remain intact.
