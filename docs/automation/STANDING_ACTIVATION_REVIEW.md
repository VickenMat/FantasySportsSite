# Exact expanded standing activation review — pending

Separate proposal **DEV-EXPANSION-001** for task **AUTO-EXPANSION-001**. Implementation is approved; expanded runtime activation is not. Owner pause remains persisted. The prior Approved DEV-ACTIVATION-001 record, its expiry and private arming/install receipts are preserved unchanged. Its old source target cannot authorize current modified sources.

Target fingerprint: `4f9789b28418be5a4cf9e84d8b6a712c060c0a9ef576472a727dcb9c362776b6`

Task fingerprint: `b82d47a4e34e6f1143d68416eb7b00687b52753dfcbe2a5eb5080d25895e0497`

Policy file SHA-256: `a991761be2dad423a5c32321b316b037dcc17a0c7dbb9fb49af2633e148e0a8e`

Scheduler SHA-256: `bf8545279c524aafec75a8ad600aa19553080a0e21cf32daf2337e2accf8c2e9`

Security-source count: **97**. [Complete exact manifest](STANDING_ACTIVATION_MANIFEST.json).

Required scopes together: `enable_unattended`, `enable_writable_execution`, `enable_subtask_creation`, `enable_service_recovery`, `enable_historical_acquisition`. No older approval supplies these scopes. Recording this decision alone never arms or resumes the controller.

## Exact operation and proposed duration

Approve at most **seven days from the explicit owner decision**. The pending approval deliberately has `expires_at: null` and `decision: null`; no expiration or approval was invented. Both approval recording and runtime verification enforce a future expiry within604800seconds. The owner must select the actual expiry; a shorter window is permitted.

Use the same existing `com.fantasyevolution.development` label and fixed `orchestrator.py develop --max-tasks 2` command every900seconds, `RunAtLoad=false`, no extra scheduler. Proposed replacement configuration is rendered privately under `.automation/launchd/expanded/`; the installed old job was not replaced. It remains loaded but owner-paused. Only the owner-run post-approval install command can replace an exactly matching owned installation; unknown files are refused.

Preserve16rolling launches/24h,3lifecycle attempts,1revision,2continuations/cycle,3specialists/1active model stage and300/900/1800/7200second ceilings. Existing reservations/attempts are retained. Exact parent file/data/test grants and independent review still govern ordinary implementation, pinned checks and safe fast-forward integration/push. No force-push or unverified commit/discard occurs.

Subtasks: depth1,4lifetime children/root,128materialized tasks,1attempt/child,3attempts and12model stages per complete family. Parent aggregate model/check envelopes are not multiplied; all prior parent attempts count. Monotonic grants, deduplication, cycle/dependency validation, preserved failure evidence and required-child acceptance checks are security-bound implementation, not model discretion. [Review](SUBTASK_AUTHORIZATION_REVIEW.md).

Recovery:2attempts per rolling24h shared across targets,30minute cooldown including failures. Only a corroborated missing/stopped owned worker can use the verified supervisor mechanism. A dead/ambiguous supervisor, merely degraded app, owner pause/travel/emergency, active/unknown database activity, deployment/maintenance or integration conflict is ineligible. The database metadata check is point-in-time, not a transactional guarantee; graceful shutdown and dispatch fences remain necessary. Database/Docker/unrelated tools/power/volumes are excluded. [Review](SERVICE_RECOVERY_REVIEW.md).

Acquisition: fixed exact manifests, source/product/season/purpose/license/extraction profiles, allowed public release hosts, bounded redirects/retries/bytes/deadline and shared60requests/minute600/hour plus the existing provider lease. **The executable index and approved acquisition/handoff allowlists are empty.** This approval activates a guarded mechanism, not new historical product/season rights or dataset grants. New2023field permissions remain outside current operational2026/2026–27 scope. Read-only handoffs additionally need independent scientific review, stable exact target-task authorization and already granted path/SHA data. No automatic evidence/cohort/scoring promotion follows. [Review](HISTORICAL_ACQUISITION_REVIEW.md).

## Boundaries and recovery

$0additional spending; no purchases/topups/paid fallback/new services. No new gameplay, scoring/V9 weight changes, methodology approximations, V10, M7, contracts, migrations/backfills, broader provider/network rights, deployment or remote dashboard exposure. D1–D6 and historical gates remain frozen. Offline specialists stay network-denied without credentials, operational DB or controller/Git access. Same-OS-user audit/permission limits are explicit; this is not cryptographic human identity or separate-OS-user isolation.

Pause/travel survives restart. New claims stop; an already claimed bounded drain may reach a checkpoint before its fixed deadline. Old changed/expired authority cannot downgrade to assisted. Recovery, acquisition and handoff checks revalidate exact source/expiry/admission before effects. Worktrees and previous reviews remain; cleanup is proposal-only. Four evidence parents are externally blocked on real missing facts/permissions with no attempt reset; no optional demonstration was merged to clear a queue.

## Evidence and owner commands

[Completion report](STANDING_EXPANSION_COMPLETION_REPORT.md), [verification](../../reports/standing-verification.json), [database preservation](../../reports/standing-preservation.json), [runtime/history preservation](../../reports/standing-runtime-preservation.json), [local M6 diagnosis](../../reports/historical-acquisition-diagnosis.json), [browser/screenshots](EXPANSION_UI_REVIEW.md). Live acquisition/recovery is unverified: only harmless local status/health reads and isolated disruptive fixtures were used. No new professional facts or scientific acceptance are claimed.

Open the owner-authenticated approval inbox at http://localhost:3100. Select **DEV-EXPANSION-001**, check these exact fingerprints, choose the explicit future expiry within seven days, type the proposal ID and confirm. Then, only if intentionally reactivating, run:

```sh
python3 scripts/automation/orchestrator.py standing-plan
python3 scripts/automation/orchestrator.py activate-standing
python3 scripts/automation/orchestrator.py install-standing
python3 scripts/automation/workspace.py resume
```

The first command is read-only. Arming and installation retain pause; the last command explicitly reopens admission. **No activation, installation or resume command above was run during this delivery.**
