# Local Agent Control Center

## Current owner decision experience (November 30, 2026)

The Inbox shows current actionable product, testing and exact authorization decisions; historical and superseded approvals are collapsed. Routine standing development reviews offer **Approve & Resume Development**, **Approve Only** and **Keep Paused**. The combined action records an authenticated exact approval and a separate explicit resume choice, publishes the approval to the tracked upstream, then verifies the existing activation and owner-pause state. If activation fails, it reports whether pause was verified; an unverified pause calls for Emergency Stop. Approve Only leaves development paused. Sensitive destructive, spending and permission changes retain stronger confirmation. Exact fingerprints and manifests remain available in collapsed technical details.

Pause Development, Resume Development and current status now appear in the global header on every page. A blocked resume shows its observed reason and the next owner action. Product questions display genuine options with their consequences when the plan provides them, or accept a custom answer for the next Product Manager plan. These controls do not grant broader task files, database writes, provider rights or spending. The pending exact successor remains owner-paused until its owner decision; the reviewed 64 rolling local reservation ceiling is retained in that proposal.

The independent dashboard is available at **http://localhost:3100**. It binds only 127.0.0.1. The Fantasy Evolution server, PostgreSQL and managed data workers are separate processes; unavailable/degraded health probes do not stop the dashboard. No unattended AI schedule is activated.

From the permanent repository:

```sh
npm run control-center:start
npm run control-center:status
npm run control-center:stop
```

Use `npm run control-center:start -- --port 3101` if port 3100 is occupied. The start command builds the frontend and starts one local process. Stop verifies the saved PID/UID/start/session identity before signalling only the dashboard; it leaves the fantasy application and agents alone. If process observation is denied, status says unavailable and stop refuses to guess. Restart manually after host restart; private SQLite records persist.

The owner password is generated locally in `.automation/control-center/owner-password.txt`, mode0600. Open that file locally; **do not paste it into a conversation or log**. `npm run control-center:credentials` reports its location without printing the password. The UI never returns it through an API. Login creates an eight-hour HttpOnly,SameSite=Strict owner session and a separate CSRF token. Lock workspace explicitly invalidates that browser session. No Codex OAuth/API credentials are collected by the dashboard.

## Authorization Git persistence

Authenticated owner approval, rejection, standing revocation and new standing successor preparation now checkpoint exact authorization files under the controller lease. The owner control validates the selected decision and unchanged historical rows, requires a clean primary checkout at the tracked upstream, commits only the named queue and proposal files, then pushes the exact verified commit with a normal fast forward. No agent can use this path to approve itself. The existing clean checkout rule remains in force.

Settings shows the private publication checkpoint if commit or push fails. A failed push leaves a clean local commit and blocks autonomous admission and Resume Development. Use **Retry exact push** after restoring the upstream connection. A failed commit retains the exact pending files and offers **Retry exact commit**; recovery checks the same decision, file set and base before publishing. Other checkout changes or Git divergence stop recovery for review. Revocation persists owner pause first, so an active controller lease or publication failure cannot silently continue development. A new authorization is still a separate owner decision and Resume Development is still separate.

## Architecture and sources

React19/TypeScript is bundled locally with the existing esbuild version. A separate Node24 HTTP server uses built-in SQLite; it imports no Next.js or Prisma runtime. Node24's SQLite API is experimental, so the repository's pinned Node engine is required. `control-center/tsconfig.json` is independent from the fantasy application's type configuration.

Private `.automation/control-center/` contains authentication/audit/control SQLite, telemetry SQLite, lifecycle metadata and built static assets. Parent directories are0700; database/authentication/log files are0600. No raw datasets or professional database contents enter these databases. Queues remain `docs/automation/TASK_QUEUE.json` and `APPROVAL_QUEUE.json`; the fixed Python bridge mutates them only under the existing controller lease. There is no competing scheduler/task system and no arbitrary command endpoint.

V3 presents six primary destinations: **Overview, Projects, Agents, Inbox, Activity, Settings**. Overview shows the real registered project, verified working agents, owner decisions, provider usage and meaningful recent activity. Projects contains Fantasy Evolution's summary, Work and Product views; project settings contain authorization, pause and resume. Inbox keeps owner decisions. Activity groups retained evidence by task. Settings separates Global appearance, Project controls and Advanced diagnostics. The former Tasks, Token Usage, Approvals, Git & Testing and Infrastructure capabilities remain reachable through these destinations. The typed project adapter reads the existing Fantasy Evolution state; adding another project later requires its own independently scoped adapter and backend, not an inferred scheduler or agent.

Configured roles are separate from observed executions. Verified process liveness is scoped to managed controller receipts, not a claim to see every IDE/account process. Session/parent IDs, model/reasoning, task, milestone, timing, retries, recorded snapshot/commit and intervention are shown where observed in expandable details; absent fields remain unavailable. Historical sessions are never marked live merely because they were imported. Light and dark appearance choices are stored only in this browser.

## Token accounting and subscription policy

The actual retained receipt verifies **62,819input+1,045output=63,864total**. Its36,864cachedinput tokens are a subset. The earlier completed-but-output-rejected session records125,509tokens; the two retained sessions therefore record189,373before the new dashboard demonstration. Validation/rejected output does not erase actual consumption. No raw prompts or private output logs are published.

The collector deduplicates session/turn usage and overlapping cumulative history; parent/child sessions are not recursively added. Ambiguous old CLI turns without global IDs carry an explicit conservative-under-count warning. Daily/weekly views mean rolling24hours/7days and include only timestamp-supported turns. Untimed CLI events are not silently assigned to today. Lifetime means **lifetime recorded in this SQLite store**, not account-wide lifetime billing.

Input, cached input, output, reported reasoning, per-turn/session/agent/task totals and source coverage are available where emitted. Current context utilization, exact remaining subscription tokens and unobserved sessions remain unavailable. The documented app-server `account/read` and `account/rateLimits/read` metadata methods expose authentication and reported percentage windows/reset times when supported. They never start a model thread or turn. The initial actual probe reported ChatGPT authentication,35%used in a10,080minute window, reset2026-12-02T20:25:07Z; the UI refreshes actual metadata rather than hardcoding that value. A usage-window percentage is not a remaining-token balance.

Additional spending authorization is **$0**. Managed AI work requires existing ChatGPT subscription authentication; no API-key fallback, purchase or automatic top-up exists. Exhausted reported windows block new work. The guard retains the exact blocked window/reset, uses progressive bounded backoff when unavailable, and reserves retries only for actual start attempts, not Resume/status refresh. The existing controller still enforces three attempts per task, six reservations per rolling day, deadline180seconds and usage-error pause. These controls do not govern other applications or establish an account-wide spending guarantee.

Local history import is explicit opt-in and read-only, limited to the exact nonsymlink `~/.codex/sessions` directory. It never modifies session records or reads authentication/configuration files. Imports are bounded to300files,16MiB per file and64MiB aggregate; skipped/unknown coverage is visible. The local rollout schema is version-specific and not a stable public API. Default collection uses only managed execution metadata. [Detailed telemetry provenance](CONTROL_CENTER_TELEMETRY.md).

## Controls, security and recovery

Authenticated same-origin JSON POSTs require a session-bound CSRF header. Host validation blocks DNS rebinding; CSP denies framing and external scripts. Agent/user text is treated as text. Passwords, cookies, headers and raw model messages are excluded from audit history. The activity feed stores only known controller event fields and owner-control metadata, including exact approval/task fingerprints and expiration.

Supported controls start one bounded read-only cycle, pause/resume, cancel an exact observed owned execution, emergency stop, adjust future concurrency/priority, add guidance to an unclaimed ready task, and approve/reject the exact prepared read-only activation proposal. Concurrency stays at most three; the managed invocation itself is serial with native spawning disabled. Emergency stop needs explicit acknowledgement to resume. Owner guidance does not change authorization scope; claimed/completed tasks need a reviewed follow-up. Independent ordinary task acceptance remains the existing reviewed CLI procedure.

Approval is an owner decision bound to current targets, scope and explicit expiration. Stale sources/targets, expired expiry and self-reported agent actors fail closed. Recording approval **does not arm, install or activate** anything. Writable implementation, automatic integration, professional database deployment/backfill and unrestricted commands have no executor in this dashboard. The refreshed activation manifest also binds security-critical dashboard source files, so changes invalidate that exact unattended proposal.

PID/start/UID/session ownership and canonical controller locks prevent duplicate execution and unrelated cancellation. Truncated auxiliary PID metadata is treated as unavailable; canonical state corruption refuses new AI work while the local interface remains accessible. Internet/authentication failures produce unavailable/stale metrics, not invented quotas. No AI call refreshes status. No remote notifications/public endpoint are enabled; local approval inbox/activity events are persistent. An authenticated remote notification channel would require separate review.

A privileged same-OS-user process can access owner files; this app does not claim cryptographic human identity against arbitrary same-user code. Managed AI command profiles deny the primary repository/credentials and command network access. A future writable executor must preserve those boundaries. [Independent security review](../../control-center/SECURITY_REVIEW.md).

## Validation and evidence

```sh
npm run control-center:test
npm run control-center:typecheck
npm run control-center:browser
```

HTTP tests use temporary Git repositories and synthetic owner/approval fixtures. They do not grant real approvals. Browser screenshots and the managed demonstration use actual loopback state, with credentials kept in process memory and HAR/tracing disabled. [Browser receipt](../../reports/control-center-browser.json). Screenshots: [desktop](screenshots/overview.png), [token usage](screenshots/token-usage.png), [mobile](screenshots/mobile-overview.png). The final completion receipt records exact counts, database preservation and the unchanged milestone gates.

V3's read-only live browser check is `node control-center/v3-browser-check.mjs` after a local build. It verifies all six destinations, Work and Product tabs, Project and Advanced settings, reported provider values against the authenticated API, light/dark appearance and tablet/mobile widths. It never executes an owner control. See the [V3 browser receipt](../../reports/control-center-v3-browser.json), [before screenshot](screenshots/v2/overview.png), and [after screenshots](screenshots/v3/overview-dark.png), [light](screenshots/v3/overview-light.png), [mobile](screenshots/v3/overview-mobile.png).

## Remote notifications prepared for review

The current inbox and activity feed stay local. A future authenticated private overlay/VPN could provide remote access without opening a public listener; a separately configured email or webhook sender could send only event IDs, severity and a link through that private network. Approval prompts must retain exact scope/fingerprint/expiry and require owner authentication; a notification reply must never directly grant authority. Credentials belong in a reviewed OS credential store, not the queue, browser or model context. Deduplicate by event ID and notify only required decisions, critical failures, exhaustion, failed recovery or milestone completion. Provider choice, recipients, credentials, transport and any cost need separate approval; none is configured, contacted or enabled here.

## Writable development extension

The later explicit complete-system request authorizes the bounded development start option, actual worktree phases, independent reviewer and trusted ordinary integration. The [development workflow](AUTONOMOUS_DEVELOPMENT.md) supersedes earlier handoff-only limitations above. The UI advertises writable availability separately from still-disabled scheduler activation. New exact DEV-ACTIVATION-001 has two scopes; the old read-only proposal is withdrawn. Historical source/milestone gates and $0 additional spending remain unchanged.


V2 extends this same service: see [delivery and commands](V2_COMPLETION_REPORT.md), [workspace ownership/control rules](WORKSPACE_OPERATIONS.md), [current/proposed authorization](V2_AUTHORIZATION_POLICY_REVIEW.md) and [inactive evidence acquisition proposal](V2_EVIDENCE_ACQUISITION_REVIEW.md). Earlier tiny typography/limited-period telemetry and handoff-only statements are superseded by the V2 report. No scheduler is activated.
