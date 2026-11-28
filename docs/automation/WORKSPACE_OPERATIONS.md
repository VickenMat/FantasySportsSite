# Workspace operations

The local workspace controller observes services and provides explicit owner controls. It does not shut down macOS, remove containers or volumes, run database migrations, reset data, activate a scheduler, or resume AI when services start. The authenticated Control Center remains available during workspace travel and shutdown preparation.

## Commands

Run these from the repository root. `status` is read-only; the other commands are explicit owner actions.

```sh
python3 scripts/automation/workspace.py status
python3 scripts/automation/workspace.py status --json
python3 scripts/automation/workspace.py start
python3 scripts/automation/workspace.py pause
python3 scripts/automation/workspace.py drain --timeout 300
python3 scripts/automation/workspace.py travel
python3 scripts/automation/workspace.py shutdown
python3 scripts/automation/workspace.py shutdown --stop-services --stop-docker
python3 scripts/automation/workspace.py resume
python3 scripts/automation/workspace.py resume --acknowledge-stop
python3 scripts/automation/workspace.py emergency
python3 scripts/automation/workspace.py service fantasy-stack refresh --json
python3 scripts/automation/workspace.py service fantasy-stack stop
```

`--timeout` accepts 5–900 seconds. Repeating the same drain does not extend its original deadline. Travel and shutdown preserve owner pause and checkpoint metadata. They stop no services unless the owner explicitly selects the stop flags. `--stop-services` requests the verified application supervisor to stop; `--stop-docker` requests stops of the verified existing Mailpit and PostgreSQL containers, subject to dependency and activity checks. Neither flag stops Docker Desktop.

A drain is staged: new tasks cannot start; a previously claimed writable task may finish permitted phases before the deadline. The development engine checks the deadline during model/test processes and before subsequent phases. At the deadline it preserves the worktree and interrupts owned execution. The workspace request returns its current status rather than holding an HTTP request open for the entire drain. Refresh to observe progress, then repeat travel/shutdown if explicit service stops are still desired. An unresponsive or unknown process prevents readiness; it is not silently killed.

Emergency stop cancels only a currently verified managed model process group and persists emergency mode. Resuming requires explicit acknowledgment of that stop. Resume also revalidates any previous autonomous authorization; it cannot turn an expired autonomous grant into assisted execution. Resume changes admission state but launches no model. Starting application services preserves owner pause.

## Ownership and health

The application supervisor must match its repository lock PID, user ID, process start identity, fixed launcher and canonical working directory. Its own shutdown handler owns cleanup of its child processes. A stale PID, stale supervisor lock, foreign listener or unverified process is not adopted. Individual worker health comes from the application's allowlisted health response; observing a supervisor alone does not establish worker health.

Container controls require the exact Compose project `fantasysportssite`, allowlisted service/name and immutable container ID. PostgreSQL also requires the existing `fantasysportssite_fantasy_postgres` volume. No control runs Compose down, removes a container/volume or changes database contents. Readiness distinguishes container state, Docker health, in-container `pg_isready`, and application database connectivity. SQL transaction activity is not inferred from a listening port. An unobservable or independent database connection, Prisma Studio, dependent workers, maintenance process or deployment lock prevents relevant stop operations.

A deployment fence excludes reviewed data applications while stopping or restarting services. Only the lock inode created by the controller is removed. Unknown existing locks remain for owner review. Services cannot be stopped while the canonical execution lease is held. The dashboard itself, VS Code, independently launched Codex, caffeinate and Prisma Studio are observation-only; the controller never stops those processes. Unknown Codex activity blocks shutdown readiness even when actual inference activity cannot be established.

Shutdown readiness requires persistent owner pause, no active owned execution/integration, no independent or unobservable critical activity, and quiescent application workers. The final instruction is to save other applications and use the Apple menu to shut down. No OS power command exists in this controller.

## Public interface and privacy

`Workspace(repo).status()` returns only the public status object. Internal ownership receipts and transient process arguments are excluded. `Workspace(repo).action(operation, payload)` accepts these fixed operations:

- `refresh`, `start`, `pause`, `drain`, `travel`, `shutdown`, `resume`, `emergency`.
- `service`, with an allowlisted `serviceId` and operation `start`, `stop`, `restart`, `refresh`, `logs` or `openLocal`; each service advertises only applicable controls.

Owner confirmations use `confirmed: true`. Optional fields are `timeoutSeconds`, `stopServices`, `stopDocker`, and `acknowledgeStop`. Emergency acknowledgment is a separate explicit boolean. Managed specialist contexts are refused. The web layer supplies authentication, Host/Origin and CSRF checks; the module supplies ownership, locking and fixed-command checks. No request can provide shell text, executable paths or arbitrary URLs.

The public object contains `collectedAt`, `lifecycle`, `services`, `shutdown` and observation availability/counts. Service metadata may include PID, container ID, ports, resource counters, dependency names and allowlisted health enums. It contains no environment, full process arguments, database rows, credentials, raw Codex output or application log contents. The `logs` operation returns only bounded controller action metadata and explicitly reports that coverage. `openLocal` returns a fixed loopback URL; the module does not launch an arbitrary browser command.

Lifecycle state is stored at `.automation/workspace/lifecycle.json` in the canonical shared runtime. A corrupt lifecycle file fails closed as owner pause. Checkpoints record task/worktree/base/commit/push-pending metadata without committing, discarding or copying implementation files. Startup never clears that state automatically.

## Verification and observed limits

The fixture suite uses a fake host and temporary Git repositories. It exercises ownership, privacy, layered health, persistent pause, drain deadlines, explicit emergency acknowledgment, unknown connections, protected tools, stale identities, deployment locks, fixed controls and fake shutdown. It does not stop/restart a live container or execute a model.

A separate read-only host inventory on November 28, 2026 at 14:44:45 UTC observed the owned dashboard on port 3100, the verified application supervisor, all three healthy workers, a separately degraded application response, a ready verified PostgreSQL container and reachable Mailpit endpoints. Prisma Studio was observed on port 51212; VS Code, caffeinate and external Codex processes remained observation-only. Four independent Codex-related processes and one independent database connection correctly prevented shutdown readiness. No lifecycle action or service change was performed for this inventory. PIDs and ports are observations, not future ownership grants.

Restricted host permissions may make process, Docker, socket or listener evidence unavailable. Such evidence remains unknown and blocks safety-sensitive readiness; it does not establish that a service is stopped or unhealthy. Health polling and container inspection are bounded. No database client installation or direct SQL inspection is required.

## Restart checks

Public status and the startup response also include `restartChecks`. This runs a fixed three-second `codex login status` inspection, returning only recognized authentication state/method. It makes a fixed TCP connection check to `chatgpt.com:443` with a three-second process deadline, including DNS; no HTTP request, inference, login, purchase or paid fallback occurs. Network reachability does not establish provider quota or model availability.

Git inspection reads branch, local ahead/behind counters and dirty state without fetching, exposing changed filenames or changing the checkout. The existing V2 deterministic helpers report retained worktrees, the shared rolling local model-launch budget without resetting reservations, and exact approval staleness/expiry. Missing evidence remains unknown. The runtime check reports existing directory/writability and persistent pause; it performs no automatic worktree recovery, activation or AI restart. Approval source hashing happens once per public status/startup inspection, not recursively for each internal service-control snapshot. Human-readable status includes authentication, transport, Git, budget and retained-worktree summaries. Tests inject transport/authentication facts and use temporary Git repositories.

The final read-only restart-check observation at 14:47:55 UTC recognized ChatGPT authentication and reachable TCP transport. The main branch had local ahead/behind counts of zero and retained uncommitted changes; no fetch occurred. The rolling model-launch budget remained 16 used of 16, with zero available and no reset. Six linked worktrees were retained; both inspected approval proposals were stale. PostgreSQL remained ready. The later aggregate included two healthy and two degraded service records (the application and one worker), rather than assuming the earlier three-worker health snapshot remained current. Independent activity still blocked shutdown readiness. No recovery, AI launch, database write or lifecycle control was performed.
