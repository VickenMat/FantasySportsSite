# Agent Control Center V2 completion

The independent local dashboard remains **http://localhost:3100**. V2 extends the existing React/Node/SQLite service and Python controller; it introduces no competing queue or scheduler. Persistent unattended development is **unapproved, unarmed and uninstalled**. Additional spending authorization remains **$0**.

## Interface and evidence

Comfortable typography now uses 30px page titles, 22px sections, 18px cards, 16px body/navigation/buttons, 15px tables, 14px secondary/status text and 36px statistics. Compact, Comfortable and Large persist only a nonsensitive display preference. All nine sections retain authentication and responsive layouts. [Overview screenshot](screenshots/v2/overview.png), [usage](screenshots/v2/token-usage.png), [approvals](screenshots/v2/approvals.png), [infrastructure](screenshots/v2/infrastructure.png), [worktrees](screenshots/v2/git-and-testing.png), [settings](screenshots/v2/settings.png), [mobile](screenshots/v2/mobile-overview.png), [200% reflow](screenshots/v2/usage-zoom-200.png).

Actual receipt collection reconciles **1,129,921 tokens across 13 sessions**: the original three total **252,701**; five later implementation sessions consumed **443,958** and five reviews **433,262**, totaling the **877,220** increase. Failed/rejected work with recorded usage remains included. The live SQLite collector already contained all 13 when inspected. The historical three-session browser response and timestamp were not retained, so a stale process/browser is a possible explanation, not an established cause. No expected totals are hardcoded. See [telemetry review](V2_TELEMETRY_REVIEW.md).

All thirteen receipts have separately labelled controller execution intervals. None has an exact timestamped per-turn usage event; local-day/24h/7d/month statistics therefore keep exact-turn and partial/session-attributed coverage separate. Cached input and reasoning are subsets, never extra tokens. Current reported consumption covers retained managed receipts, not every ChatGPT conversation on the account. Current-execution/session, role/task/milestone/model/phase/outcome breakdowns, charts and glossary preserve unknown values.

At the final browser snapshot the primary window reported **41% used /59% remaining**, seven days, resetting **December2,2026 at12:25:07PM Pacific**; no secondary window was reported. Subscription windows expose supported used/remaining percentages, durations, reset/countdown, freshness and provenance. Seven days replaces 10,080 minutes. Exact remaining token entitlement is not exposed. Supported context schema can report model capacity, last-request usage and compactions; no retained live context event currently establishes current occupancy. Last-request/capacity is explicitly distinct from live utilization. Polling makes no model call.

## Budget, context and approvals

At the verified snapshot all **16 rolling reservations** remained within 24 hours, leaving **zero** available. The first expires **November 28, 2026 at 7:07:43 PM Pacific**; the dashboard derives eligibility from timestamps. Three attempts, one revision, two continuations, three-specialist ceiling/one active stage and 300/900/1,800/7,200-second ceilings remain unchanged. Per-task retries and local/provider/owner reasons are separate. No reservation history or attempt was reset; future reservations also retain expired audit timestamps while counting only the current rolling window.

Versioned task context packages retain full applicable instructions, exact task/data/file authority, relevant sources/hashes, acceptance criteria, checks and previous findings. Redundant prompt fields and automatic irrelevant skill loading are removed. Local hash/dependency/Git/health calculations remain deterministic. Independent review remains mandatory; already accepted pending-push recovery does not relaunch review. **No comparable after-change inference exists, so token savings are unmeasured.** Actual inventory-task writer/reviewer profiles each passed eleven harmless no-model sandbox canaries; prompt-input preparation passed without consuming a launch or model turn. [Profile evidence](../../reports/v2-profile-verification.json).

At clean `0ab8121`, the saved manifest, source hashes, task fingerprint and rendered scheduler matched. The original stale badge's precise cause could not be reproduced. V2's subsequent critical-source changes correctly invalidate that old target. The dashboard now shows exact source/configuration/grant/scheduler/expiry/supersession changes and loaded-source freshness. Prepare Fresh Review is authenticated, CSRF-protected, archives prior evidence privately and creates only a pending exact proposal. Already approved targets cannot be silently replaced. [Initial audit](../../reports/v2-initial-approval-audit.json).

[Authorization policy review](V2_AUTHORIZATION_POLICY_REVIEW.md) distinguishes current enforcement from inactive proposed standing expansion. Ordinary application files were already excluded from activation source binding; controller, grants, scheduler, integration and owner decision surfaces remain exact-bound. No checks were removed. New subtasks, automated service recovery and expanded free-source acquisition are proposals requiring separate exact review, not newly active AI authority.

## Workspace and recovery

Run commands from `~/Developer/FantasySportsSite`. This single startup line starts the dashboard and owned application services without resuming AI or clearing owner pause:

```sh
npm run control-center:start && python3 scripts/automation/workspace.py start
```

| Operation | Command |
| --- | --- |
| Read-only status | `python3 scripts/automation/workspace.py status` |
| Structured status | `python3 scripts/automation/workspace.py status --json` |
| Finish current task and pause | `python3 scripts/automation/workspace.py drain --timeout 300` |
| Pause now | `python3 scripts/automation/workspace.py pause` |
| Resume admission, no model launch | `python3 scripts/automation/workspace.py resume` |
| Travel, retain services by default | `python3 scripts/automation/workspace.py travel` |
| Prepare shutdown, inspect blockers | `python3 scripts/automation/workspace.py shutdown` |
| Explicit owned-service shutdown request | `python3 scripts/automation/workspace.py shutdown --stop-services --stop-docker` |
| Emergency stop | `python3 scripts/automation/workspace.py emergency` |
| Acknowledge emergency before resume | `python3 scripts/automation/workspace.py resume --acknowledge-stop` |

Drain blocks new claims while a previously claimed writable task can reach verified checkpoints before its fixed deadline; repeated drains do not extend it. Immediate pause/emergency interrupts only owned execution. Restart preserves owner pause. Stale autonomous authority cannot resume as assisted authority. Worktrees and unverified changes are retained; no automatic commit/discard occurs. Shutdown is staged and can require another explicit request after quiescence. The dashboard stays alive. The final Mac instruction uses the Apple menu; no operating-system shutdown command exists.

Read-only observation verifies project Compose labels/container IDs and the existing PostgreSQL volume. In-container `pg_isready` avoids installing host PostgreSQL. Docker/container/TCP/readiness/application/worker health remain distinct. Fixed owner controls support the verified application supervisor and project PostgreSQL/Mailpit only; ownership, process start identity, dependencies, independent connections, execution leases and deployment/maintenance fences gate stops/restarts. Logs expose sanitized operation metadata, not raw provider/credential output. Codex daemons, independently launched sessions, VS Code, Prisma Studio and caffeinate are observation-only. [Exact operations and semantics](WORKSPACE_OPERATIONS.md).

The actual snapshot observed dashboard3100, Fantasy3000, Studio51212, PostgreSQL5432, Mailpit1025/8025, the application supervisor, three worker statuses, Docker, external Codex/VS Code and caffeinate. Health is dynamic: the later sample classified Fantasy and professional-data as degraded while draft/gameplay were healthy; PostgreSQL was ready. Independent Codex-related processes, an unknown database connection, running owned workers and missing owner pause correctly prevented shutdown readiness. No live service stop or host shutdown was used as proof.

All **six** linked worktrees are inspected with attempt-specific ownership/review, branch/base/current commit, dirtiness, integration/recovery and retention blockers. Cleanup only prepares a proposal. Completed task status cannot make an earlier unreviewed attempt disposable. DEV-DEMO-002 remains blocked outside main with its contradictory purity/import review preserved; recommend clarifying that optional function contract before any further attempt. M61-INVENTORY-002 retains its prior failed attempt; the no-model profile/context repair passes. No counters were reset to manufacture acceptance.

## Historical evidence and preservation

The four ready M6 grants permit offline diagnostics only. Their integration cannot acquire missing facts or close scientific gates. The [separate inactive acquisition design](V2_EVIDENCE_ACQUISITION_REVIEW.md) reuses existing provider-product boundaries where applicable and specifies exact free requests, retained immutable raw bytes/hashes, rate limits, quarantine, independent evidence review and hash-bound read-only handoffs. Any expanded product/network/task authority requires its own approval. No acquisition was activated. Frozen D1–D6, all historical gates, V5 and 56 V9 rules remain unchanged; V10, M7 and contracts remain inactive.

The read-only initial audit found pre-existing feed-worker additions since the last report: 24 NFL +360 NHL stats/imports/global V9 scores and ten completion records. **Every original row prefix in the five changed tables matched**; explicit source/decision provenance identifies existing recurring activity. These additions predate V2's test baseline and are not V2 backfills. [Prior activity audit](../../reports/v2-prior-activity-audit.json).

The exact before/after V2 audit preserves **90 tables**, validates **196 foreign keys**, preserves **38 enabled triggers**, **28 migrations**, all **56 V9 rules**, **16 immutable recovered/archive/V5 sources**, user screenshots and **66 frozen partition/gate artifacts**. Only identified runtime bookkeeping can change. No migration, backfill, gameplay or ingestion code changed. [Preservation](../../reports/v2-preservation.json), [frozen sources](../../reports/v2-frozen-artifacts.json).

## Verification and remaining limits

Final automated evidence: **135 controller tests run, 133 passed and two platform-specific skips; 61 Control Center tests; 394 project unit tests**. Both TypeScript configurations, ESLint, frontend build, production webpack build and diff checks pass. Host-only process/loopback fixtures run outside the restrictive workspace sandbox; their initial restricted-environment failures were not hidden or weakened. Lifecycle/deployment/container/PID-reuse/restart/exhaustion tests are isolated fixtures, not claims of an actual reboot or provider exhaustion. No database integration rerun was needed for unchanged gameplay/schema code. Browser evidence is recorded in [the acceptance report](../../reports/control-center-v2-browser.json); zoom is an explicitly labelled CSS reflow fixture.

The [fresh activation review](DEVELOPMENT_ACTIVATION_REVIEW.md) binds the final controller, scheduler, limits, task grants and recovery/shutdown behavior. It remains pending with no installed job. Human approval must choose an explicit future expiration; a pending null expiry never permits execution. Expanded network/service/subtask standing authority is excluded. No comparable token-savings result, live context occupancy, exact account token entitlement, actual host shutdown or subscription exhaustion is claimed.
