Current owner control (November 30): DEV-PERSISTENT-006 received an authenticated owner decision and remains historical authority for its exact prior task grants. Owner pause is persisted. DEV-PERSISTENT-007 is the feature-first successor prepared for separate authenticated owner review; it adds four bounded application tasks and one non-executable trusted acceptance hold. No agent grant or Resume Development action is implied. Authorization queue decisions receive exact Git persistence through the authenticated dashboard, with private retry receipts for commit or push failure.

# Current development workflow

## Navigate the V3 Control Center

The dashboard opens to **Overview** for verified current work, owner attention, account-wide Codex provider usage and the registered project. Open **Projects → Fantasy Evolution** for the project summary, **Work** for task history and **Product** for product requests. **Agents** shows only verified managed sessions working or waiting now; completed sessions are in **Activity**. **Inbox** holds actual owner decisions, including exact authorization reviews. **Settings → Global** contains appearance; **Settings → Project** contains standing authorization, pause/resume and emergency controls; **Settings → Advanced** retains local capacity, usage accounting, infrastructure and technical diagnostics. Expand technical details when an exact ID, fingerprint, receipt or log is needed. Light/dark appearance is a browser preference only.

The V3 project registry currently contains Fantasy Evolution alone. A future independent Control Center can reuse the presentation components and add isolated project adapters, but a separate project must first define its own authenticated state, authorization and scheduler ownership. This release does not migrate or share scheduler state. UI source changes bound by the activation manifest require a fresh exact owner review before development resumes; do not treat a previous approval as authority for changed source.

## Observe Codex provider usage

Overview places **Codex Provider Usage** beside **Local execution capacity**. The provider panel reads only the supported `codex app-server --listen stdio://` account rate-limit metadata through the standalone [provider usage adapter](../../tools/codex-provider-usage/README.md). It shows reported primary and optional secondary windows, additional named limits, used and remaining percentages, reset time and countdown, credit balance, available free-reset count, ordinary availability, and the last successful observation. Provider windows can be shared across Codex, Work, Workspace Agents and ChatGPT for Excel; the panel does not attribute usage to this project. Local reservations remain the separate controller's 16-launch rolling limit.

While the authenticated dashboard is open, its state polling reuses an in-memory provider observation and refreshes it every five minutes. Retrieval failure marks the last observation **stale** and availability false; if no observation succeeded, values stay unavailable. The adapter uses existing managed Codex authentication, never exposes account or reset-credit identifiers, and sends no model turn. It does not purchase credits, redeem free resets, reload usage, change task admission or adjust spending limits. A stale panel is diagnostic, not permission to override local safeguards. The dashboard process must be restarted after these bound source changes before the new panel can load; a fresh exact standing authorization and separate owner Resume Development are required for autonomous execution.

## Recover standing authorization after revocation

`npm run control-center:status` reports scheduler activation from the current exact standing authorization, its activation and installation receipts, and the observed loaded `com.fantasyevolution.development` LaunchAgent. `schedulerLoaded` reports launchd presence separately; `authorizationActive` and `activationCurrent` report the other prerequisites. A true `schedulerActivated` does not mean a model is executing at that instant. Check the orchestrator's `mode` and `reason` for an owner pause, emergency stop, or rolling model limit. A local model-limit pause retains the task checkpoint and recovers through the existing scheduler when capacity becomes available; do not reset reservations or start a second scheduler.

Settings shows **Grant Authorization** when the standing grant is revoked, expired, consumed or inactive under a changed exact source. The panel reports the authorization decision, installation receipt and observed launchd presence, activation receipt, and owner execution pause separately. The owner opens Grant Authorization to inspect the previous approval ID, approved development resources, Until Revoked default, $0 additional spending and disabled paid fallback. Confirming **Prepare new review** creates a new `DEV-PERSISTENT-NNN` pending proposal in the existing approval queue. It does not approve, arm or resume anything. The revoked decision, revocation timestamp, temporary expiration or one-time consumption, prior activation and audit records remain intact.

If **Grant Authorization** is visible but disabled, read the explanation in that panel. A running dashboard process loaded before the recovery controls were installed can omit `prepareReauthorization` from its capabilities even while the static page shows the button. This is a dashboard version mismatch, not a restriction imposed by the revoked approval or stale source. An operator should verify ownership with `npm run control-center:status`, then restart only the owned Control Center service and refresh the page. Restarting that interface neither changes the standing grant nor releases owner pause. A stale exact source is expected to require a new proposal; it must not block preparing one.

In **Needs Your Attention**, review the new exact target and task fingerprints, source changes, limits and scope. Select **Until I revoke it** (the default), one complete task attempt, or a temporary preset; type the new approval ID and explicitly confirm the decision. The approval records a new owner decision; development remains paused. Return to Settings and confirm **Resume Development** separately. That action verifies the current exact grant, existing owned scheduler bytes, owner pause and absence of an overlapping execution. It arms the new identity, reuses the loaded owned scheduler or reinstalls that same label through the reviewed launchd installer if the job is absent, then resumes through Workspace Controls. It neither creates a second scheduler nor resets launch reservations, task attempts or development history. If scheduler ownership or bytes differ, resume fails closed. Emergency stop still requires its own acknowledgement.

After resuming, **Revoke Authorization** remains available. Revoking again pauses admission and retains both decisions. The next recovery uses the next numbered identity. Changed grants, policy limits, paid access, database operations, deployment and new product scope require their own authorization; this workflow cannot expand them. The Control Center must be restarted after these source changes before using the new controls. Do not edit the approval queue by hand to undo revocation.

The later complete-system request supersedes the legacy handoff-only implementation scope below. Use [Autonomous development operations](AUTONOMOUS_DEVELOPMENT.md) for bounded writable cycles, exact grants, independent review, integration and the new inactive scheduling proposal. Existing read-only controls remain available; AUTO-ACTIVATION-001 is withdrawn and cannot authorize development.

## Legacy read-only workflow reference

# Local automation operations

The default is assisted mode. The current executor supports bounded read-only project-memory reviews and isolated implementation-worktree handoffs. It does not automatically implement code, integrate main, deploy data, approve restricted actions, commit or push. Six logical roles are prepared; native child spawning is disabled in the bounded review invocation. The thread ceiling is explicitly three. This is not a claim that six native agents ran.

## Normal commands

Run from the permanent repository with the installed Python 3.12 interpreter:

```sh
python3 scripts/automation/orchestrator.py status
python3 scripts/automation/orchestrator.py tasks
python3 scripts/automation/orchestrator.py cycle
python3 scripts/automation/orchestrator.py cycle --execute-read-only --max-tasks 1 --timeout-seconds 180
python3 scripts/automation/orchestrator.py handoff
python3 scripts/automation/orchestrator.py pause
python3 scripts/automation/orchestrator.py resume
python3 scripts/automation/orchestrator.py stop
python3 scripts/automation/orchestrator.py resume --acknowledge-stop
python3 scripts/automation/orchestrator.py worktree --task-id TASK-ID
python3 scripts/automation/orchestrator.py fingerprint --task-id TASK-ID
python3 -m unittest discover -s tests/automation -v
```

`cycle` is a dry run unless `--execute-read-only` is supplied. Lower priority numbers run first. The owner-maintained queue is `TASK_QUEUE.json`; mutable attempts, claims and results live in ignored private `.automation/`. Locks/state are canonical to the primary Git common root, including related worktrees; runtime overrides cannot create a second lease. One orchestrator owns the lock. Top-level execution is serial and bounded to at most three tasks; approved unattended policy narrows this to one.

A successful model result enters `verification`, never `completed`. Dependencies remain blocked until an independent review is recorded. To accept or reject an ordinary task, first create a nonempty public review report under `reports/` or `docs/`, then use:

```sh
python3 scripts/automation/orchestrator.py review --task-id TASK-ID --task-fingerprint EXACT-TASK-SHA256 --reviewer orchestrator --reviewer-run-id DISTINCT-REVIEW-RUN --evidence reports/REVIEW.json --decision accept
```

The reviewer must differ from the producing role/run, and the task fingerprint must match both its claim and current definition. Restricted scopes cannot be approved through this command. Implementation handoffs additionally require `--associated-commit REVIEWED-INTEGRATED-COMMIT`, already present in main history. Review receipts are durable; they are ordinary acceptance records, not product authorization. Rejections remain blocked for a reviewed follow-up. No model result can accept its own work. Changed task definitions require a separately reviewed superseding task rather than deleting prior attempts.

## Execution and secret boundaries

Each review gets a fresh Git-initialized snapshot outside the primary checkout containing a fixed project-memory allowlist. It has no copied `.env`, datasets, Git remote, MCP configuration or authentication file. Child environments omit inherited database URLs, PG credentials, API keys, shell startup overrides and arbitrary PATH entries. Existing ChatGPT subscription authentication is required; there is no API-billing fallback.

The runner uses the installed CLI's named filesystem permissions, not a legacy sandbox flag that could override them: default filesystem denial, minimum system/runtime reads, snapshot reads, explicit primary-repository and credential-directory denials, and disabled command network access. Apps/plugins/web are disabled, global user configuration is ignored, and native child spawning is disabled. The CLI client retains its subscription authentication outside the command sandbox.

Before every model invocation, an actual no-model sandbox probe must show permitted snapshot reading and denied parent-canary reading, fake-auth-canary reading, snapshot writing and connection to a harmless local socket. No real credential, `.env` or authentication file is opened by the probe. It uses the installed controller interpreter rather than the `/usr/bin/python3` Xcode shim, with read access only to its runtime directory. Unsupported/failed enforcement prevents model execution; there is no permissive fallback.

These are verified command-sandbox controls, not OS-user isolation for the controller or a guarantee about arbitrary writable agents. The current engine has no database executor or arbitrary queue-provided shell command. Implementation remains a reviewed worktree handoff. A broader writable executor needs separately verified safeguards and authorization.

## Stop, recovery and resource bounds

`pause` writes a persistent marker that the active review observes. `stop` persists emergency stop and signals only the verified owned process group, escalating after a short grace period. It checks PID ownership/start/session/group, includes descendants after the leader exits, and never signals a reused/unrelated PID. Surviving groups retain active-run evidence and prevent new work. Emergency stop needs explicit acknowledgement before assisted mode resumes.

Interrupted claims retain attempts and acquire backoff. Live orphan groups block recovery until inspected or stopped. There are at most three attempts per task, six reserved read-only attempts per rolling day, and at most 600 seconds per manual invocation (180 by default). Backoff starts at sixty seconds. Usage-limit evidence pauses the controller; it does not continuously retry. Resuming the controller does not silently clear blocked usage/exhaustion tasks or reset their attempts. Such tasks require reviewed follow-up after the underlying condition changes.

Private execution records retain actual elapsed time, available native usage counters and `thread.started` session IDs even when final schema validation rejects output. Large-log telemetry examines bounded head/tail regions and marks truncation; absent counters are not reported as zero cost or unlimited remaining usage. Session IDs support owner inspection/manual recovery, not automatic replay into a broader working directory or permission profile. A new review is preferable when scope changes.

## Worktree handoffs

The helper creates an `automation/TASK-ID-fingerprint` branch from committed HEAD. It copies no untracked credentials/data, rejects tracked sensitive paths/configuration and archive symlinks, and allows reviewed `.codex/agents/*.toml` role definitions. Fixed local Git operations disable hooks and filesystem monitors. Primary tracked diffs are checked before/after; user changes are never stashed, reset, overwritten, force-pushed or automatically merged. Git common-directory sharing is not an OS security boundary. One integration authority reviews and integrates verified results.

## Product approvals

`APPROVAL_QUEUE.json` is externally owner-maintained. Agents have no approve/reject command. A valid approval requires the exact reviewed target and task fingerprints, required scopes, a future timezone-qualified expiration, `status: approved`, and a decision with `actor_kind: human`, `actor: project_owner`, and its actual recorded timestamp. Agent-origin, expired, rejected or changed decisions fail. Only affected tasks wait; independent work can continue. Even an approved restricted action only reaches an external-executor handoff here; it does not create a database or production capability.

This is not cryptographic proof of a human against arbitrary same-user write access. Future writable agents must not have access to owner approval files. Stronger threats need a trusted external approval authority. Sandbox/tool approval never substitutes for project authorization.

## Prepared scheduling, not activated

The committed plist is an uninstalled dry-run template with `RunAtLoad: false`. `prepare_activation.py` renders a concrete private proposal and public fingerprint manifest; it never approves, arms, installs or starts a job:

```sh
python3 scripts/automation/prepare_activation.py --bind-pending-queues
python3 scripts/automation/orchestrator.py activation-plan --approval-id AUTO-ACTIVATION-001
```

The exact proposed unattended mode permits one read-only task every 900 seconds, timeout 180 seconds, three task attempts and six daily reservations. Preparation binds only pending queue targets. No approved record is created. The manifest binds critical engine/schema/template/preparation code, public policy/roles, and the exact rendered plist. Extra launch triggers, KeepAlive, arbitrary environment/log paths or changed resources are rejected.

After subsequent explicit owner approval, the separately gated command `activate --approval-id AUTO-ACTIVATION-001` can arm only this bounded read-only policy. It never installs or loads launchd, and every autonomous cycle revalidates current task/target hashes, files, resource limits and approval expiration. Revocation or a changed target blocks further work. Independent owner installation/review remains required; current approval remains pending and mode remains assisted.

An eventual approved installation would copy the exact reviewed plist under `~/Library/LaunchAgents/` and use `launchctl bootstrap gui/$(id -u) APPROVED-PLIST`; removal uses `launchctl bootout gui/$(id -u) APPROVED-PLIST`. These examples are not authorization to execute them now. No power changes, paid subscriptions, remote service or external notifications are configured.

## Evidence and troubleshooting

Use `status` and private `.automation/runs/RUN-ID/{sandbox-probe.json,probe-stderr.log,events.jsonl,stderr.log,last-message.json}`. Local event summaries and independent-review receipts are private too. Do not commit raw logs, snapshots or credentials. The outer Codex sandbox may deny `/bin/ps` or nested `sandbox_apply`; ownership/probe tests then need a specifically reviewed host execution, never a weakened profile. Tests use temporary repositories, fake credentials and owned subprocesses, without a database or provider acquisition.

## Local owner dashboard

The [Agent Control Center](CONTROL_CENTER.md) is an independent React/Node/SQLite application at http://localhost:3100. `npm run control-center:start`, `npm run control-center:status` and `npm run control-center:stop` manage only that local interface. Its authenticated controls reuse the same canonical queue/lease and exact approval rules. Starting the dashboard does not start a model or activate scheduling. Owner credentials stay in a private local file; the service never returns them through an API.
