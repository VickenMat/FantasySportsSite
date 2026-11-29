# Exact expanded standing activation review — pending

Separate proposal **DEV-EXPANSION-001** for task **AUTO-EXPANSION-001**. This is the single consolidated final Product Management/Overview/roadmap continuation review. Implementation is authorized; expanded runtime activation is not. Owner pause remains persisted. The prior Approved DEV-ACTIVATION-001 record, its expiry and private arming/install receipts are preserved unchanged. Its old source target cannot authorize current modified sources.

Target fingerprint: `c1aacb7cbcb0435c10822f1cce02d470116eaa6c234d69ac9e6720dc0392d4ad`

Task fingerprint: `e2496d08a53a2ba763b74e4482024dd57a3234ac80b835b115fd2887b76d8618`

Policy file SHA-256: `95dc72e447df77e976fa2b3ffd3d690383cc055ecf82da65809b72e1a4d3696a`

Scheduler SHA-256: `bf8545279c524aafec75a8ad600aa19553080a0e21cf32daf2337e2accf8c2e9`

Security-source count: **105**. [Complete exact manifest](STANDING_ACTIVATION_MANIFEST.json).

Required scopes together: `enable_unattended`, `enable_writable_execution`, `enable_subtask_creation`, `enable_service_recovery`, `enable_historical_acquisition`, `enable_product_management`. No older approval supplies these scopes. Recording this decision alone never arms or resumes the controller.

## Exact operation and proposed duration

Approve at most **seven days from the explicit owner decision**. The pending approval deliberately has `expires_at: null` and `decision: null`; no expiration or approval was invented. Both approval recording and runtime verification enforce a future expiry within604800seconds. The owner must select the actual expiry; a shorter window is permitted.

Use the same existing `com.fantasyevolution.development` label and fixed `orchestrator.py develop --max-tasks 2` command every900seconds, `RunAtLoad=false`, no extra scheduler. Proposed replacement configuration is rendered privately under `.automation/launchd/expanded/`; the installed old job was not replaced. It remains loaded but owner-paused. Only the owner-run post-approval install command can replace an exactly matching owned installation; unknown files are refused.

Preserve16rolling launches/24h,3lifecycle attempts,1revision,2continuations/cycle,3specialists/1active model stage and300/900/1800/7200second ceilings. Existing reservations/attempts are retained. Exact parent file/data/test grants and independent review still govern ordinary implementation, pinned checks and safe fast-forward integration/push. No force-push or unverified commit/discard occurs.

Subtasks: depth1,4lifetime children/root,128materialized tasks,1attempt/child,3attempts and12model stages per complete family. Parent aggregate model/check envelopes are not multiplied; all prior parent attempts count. Monotonic grants, deduplication, cycle/dependency validation, preserved failure evidence and required-child acceptance checks are security-bound implementation, not model discretion. [Review](SUBTASK_AUTHORIZATION_REVIEW.md).

Recovery:2attempts per rolling24h shared across targets,30minute cooldown including failures. Only a corroborated missing/stopped owned worker can use the verified supervisor mechanism. A dead/ambiguous supervisor, merely degraded app, owner pause/travel/emergency, active/unknown database activity, deployment/maintenance or integration conflict is ineligible. The database metadata check is point-in-time, not a transactional guarantee; graceful shutdown and dispatch fences remain necessary. Database/Docker/unrelated tools/power/volumes are excluded. [Review](SERVICE_RECOVERY_REVIEW.md).

Acquisition: fixed exact manifests, source/product/season/purpose/license/extraction profiles, allowed public release hosts, bounded redirects/retries/bytes/deadline and shared60requests/minute600/hour plus the existing provider lease. **The executable index and approved acquisition/handoff allowlists are empty.** This approval activates a guarded mechanism, not new historical product/season rights or dataset grants. New2023field permissions remain outside current operational2026/2026–27 scope. Read-only handoffs additionally need independent scientific review, stable exact target-task authorization and already granted path/SHA data. No automatic evidence/cohort/scoring promotion follows. [Review](HISTORICAL_ACQUISITION_REVIEW.md).

## Product Management and exact publication

The added scope permits explicitly requested bounded read-only orchestrator planning and exact inherited task intake through the existing workflow. One planning stage/cycle, three attempts/request across revisions,180seconds and128KiB source context share the existing global launch/time limits. Polling launches no model. Request/plan approval is not a gameplay, data, execution-grant or activation decision. Current revision/source binding, fixed control surfaces, independent verification and separate owner acceptance remain mandatory. Clean-only immutable reviewed requirement summaries can checkpoint only their exact validated paths on a synchronized upstream base; unrelated/staged work is preserved. Publication pins the verified SHA with an ordinary non-force refspec. New broader task grants still require exact review. [Owner workflow](../product/OWNER_WORKFLOW.md).

Ordinary application source/test changes and catalogue/accepted-summary updates are outside the security-source set unless specifically listed in the exact manifest. Administrative UI, control routes, task/permission enforcement and this preserved owner specification are bound. Application maintenance does not silently reopen this approval; security-boundary changes do.

## Boundaries and recovery

$0additional spending; no purchases/topups/paid fallback/new services. No new gameplay, scoring/V9 weight changes, methodology approximations, V10, M7, contracts, migrations/backfills, broader provider/network rights, deployment or remote dashboard exposure. D1–D6 and historical gates remain frozen. Offline specialists stay network-denied without credentials, operational DB or controller/Git access. Same-OS-user audit/permission limits are explicit; this is not cryptographic human identity or separate-OS-user isolation.

Pause/travel survives restart. New claims stop; an already claimed bounded drain may reach a checkpoint before its fixed deadline. Old changed/expired authority cannot downgrade to assisted. Recovery, acquisition and handoff checks revalidate exact source/expiry/admission before effects. Worktrees and previous reviews remain; cleanup is proposal-only. Four evidence parents are externally blocked on real missing facts/permissions with no attempt reset; no optional demonstration was merged to clear a queue.

## Evidence and owner commands

[Current completion report](../product/COMPLETION_REPORT.md), [verification](../../reports/product-verification.json), [database preservation](../../reports/product-preservation.json), [runtime/history preservation](../../reports/product-runtime-preservation.json), [local M6 diagnosis](../../reports/historical-acquisition-diagnosis.json), [browser/screenshots](EXPANSION_UI_REVIEW.md). Live acquisition/recovery is unverified: only harmless local status/health reads and isolated disruptive fixtures were used. No new professional facts or scientific acceptance are claimed.

Open the owner-authenticated approval inbox at http://localhost:3100. Select **DEV-EXPANSION-001**, check these exact fingerprints, choose the explicit future expiry within seven days, type the proposal ID and confirm. Then, only if intentionally reactivating, run:

```sh
python3 scripts/automation/orchestrator.py standing-plan
python3 scripts/automation/orchestrator.py activate-standing
python3 scripts/automation/orchestrator.py install-standing
python3 scripts/automation/workspace.py resume
```

The first command is read-only. Arming and installation retain pause; the last command explicitly reopens admission. **No activation, installation or resume command above was run during this delivery.**
