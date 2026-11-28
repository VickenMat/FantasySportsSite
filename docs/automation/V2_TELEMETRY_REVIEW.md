# V2 token and context telemetry review

## Actual receipt reconciliation

A fresh bounded, read-only source collection on2026-11-28 reconciled **13 sessions /13 completed native turns /1,129,921 recorded tokens**. These totals are calculated from retained receipts; no expected token total is a production constant. The golden test contains an explicitly labelled copy of the actual numeric receipts and verifies progressive collection and replay.

| Retained source cohort | Sessions | Input | Output | Recorded total |
| --- | ---: | ---: | ---: | ---: |
| Three earlier managed executions |3|249,010|3,691|252,701|
| Later implementation stages |5|438,134|5,824|443,958|
| Later independent review stages |5|430,337|2,925|433,262|
| All retained usage |13|1,117,481|12,440|**1,129,921**|

The ten later stages explain the entire **877,220** difference. Cached input is794,112, a subset of1,117,481 input; reasoning is800, a subset of12,440 output. The earlier reasoning total25 was correct for the three earlier receipts. The actual62,819-input +1,045-output receipt remains63,864; its36,864 cached input is not added again.

All13 completed native receipts are top-level `.automation/runs/<run>/events.jsonl`. Later phase-start events are recorded between05:25 and05:35UTC, after the early three execution receipts. The collector already enumerated these paths. A read-only inspection of the dashboard SQLite store found13 turns/13 sessions and a fresh collection timestamp2026-11-28T14:29:07Z before the V2 changes. Its source read was456,678bytes, with zero total-budget skips. The fresh V2 audit read461,097bytes including the additional bounded controller timing log. Neither count nor byte limits explain a three-session view.

**Observed cause:**252,701 represents the exact earlier three-receipt cohort, while1,129,921 includes ten subsequent implementation/review executions. **Not established:** the timestamp, HTTP response or serving process for the user's earlier browser observation was not retained. There is no evidence proving a persistent collector omission, stale process or browser-cache defect at that instant. The present SQLite and fresh source collection agree. V2 surfaces refresh time and source coverage so subsequent stale observations can be diagnosed without guessing.

Failed executions remain billable recorded consumption: the earlier execution with a controller failure still contributes125,509 tokens. Native completion, controller verification and final task acceptance are distinct. Later phases with no persisted per-execution controller outcome are labelled native-completed/controller-unreported, rather than being declared accepted because a model returned successfully. Empty or missing native logs retain unknown usage; they are not recorded as zero-cost model executions.

## Periods and attribution

`buildUsageView(usage, agents, tasks, timezone, at?)` is a pure local calculation. It exposes:

- Local-calendar today and current month, rolling24hours and7days, and lifetime recorded coverage.
- `exactTimedTurns` from genuinely timestamped structured turn records.
- Separate `sessionAttributed` totals only when a complete recorded session interval falls within the period. These totals are never added to exact turn totals.
- Daily chart rows with separate exact-turn and session-attributed values.
- Per observed session/agent, task, milestone, exposed model, implementation/review phase and recorded outcome. Unexposed dimensions remain explicitly unreported.
- Current execution/session only when the server independently verified a managed process as active; persisted running state alone is insufficient.

The13 managed CLI completion events have no per-turn timestamps, so exact daily/rolling turn allocation remains unavailable. Controller `task_claimed` / `development_phase_started` / `task_cycle_result` events provide separate trusted run timing. Where the runner has only a phase-start event plus measured elapsed duration, the interval is labelled `CONTROLLER_PHASE_START_PLUS_RECORDED_ELAPSED`. Explicit controller start/end pairs use `CONTROLLER_RUN_START_END`. No file modification time or preceding session-metadata timestamp is substituted for a turn timestamp. Cross-period sessions are withheld from session allocation and counted in coverage.

At the actual audit time, all13 recorded sessions fell within the rolling24-hour and7-day intervals, yielding the separately labelled1,129,921 session-attributed total. Their local dates in America/Los_Angeles were the prior calendar day, so today's lack of recorded usage is not contradictory. This is imported managed-history coverage, not every interactive session or an account-wide usage statement.

## Supported context data

Local `codex-cli0.172.0` generated schemas were inspected without inference using:

```sh
codex app-server generate-json-schema --out /private/tmp/fantasy-codex-v2-schema
```

`v2/ThreadTokenUsageUpdatedNotification.json` documents `tokenUsage.total`, `tokenUsage.last` and nullable `modelContextWindow`. The [official app-server reference](https://learn.chatgpt.com/docs/app-server) documents `thread/tokenUsage/updated` and the `contextCompaction` item. These support an exposed model capacity, last-request token count, a separately labelled last-request/capacity ratio and deduplicated compaction events. A compaction invalidates the previous last-request snapshot until new usage arrives.

The schema does **not** provide an explicit live `currentContextTokens` field. Current occupancy and its utilization percentage therefore stay null. Lifetime input is never divided by capacity. The last-request/capacity ratio is explicitly not a live occupancy claim. Session IDs retain session boundaries, and historical records remain inactive. The13 actual managed completion logs expose no capacity/context/compaction payloads, so their context information remains unreported. Synthetic structured fixtures verify projection without claiming such fields were observed in those actual runs. No home-history import was triggered.

## Subscription windows

`buildSubscriptionView(probe, timezone, at?)` derives percentage remaining only as100 minus a genuinely exposed used percentage. It formats10,080minutes as7days, local reset time, countdown, last refresh, freshness and provenance. Missing secondary windows say none was reported; missing exact remaining tokens say not exposed. There is no account-configuration diagnosis without evidence and no allowance inferred from lifetime consumption.

Subscription probes remain the existing bounded documented metadata RPCs; dashboard polling requires no model inference. No API billing fallback, purchases, top-ups or model-budget increases are introduced. These changes do not alter authorization or unattended activation.

## Safety and verification

Raw messages, commands, outputs, credentials and account identifiers remain excluded from SQLite/API telemetry. The64MiB aggregate import limit, per-file/file-count bounds, nonsymlink history allowlist, read-only source access and source provenance are preserved. New controller-log parsing retains only timestamp/run/task/phase/status metadata. Cached/reasoning subsets remain nonadditive. Current controller state and execution-history phase/role have separate precedence so the latest task status cannot erase an earlier review's identity.

Run targeted verification:

```sh
npm run control-center:test -- --run control-center/usage.test.ts control-center/telemetry.test.ts
npm run control-center:typecheck
```

Coverage includes the actual3→13 golden receipt progression; repeated collection, resume/cumulative overlap and privacy; exact versus session intervals; local dates/month/DST; unknown and crossed boundaries; implementation/review roles; controller failures; context capacity/last request/compaction; provider windows/reset/freshness; and verified activity. Static checks cover the independent Control Center TypeScript project and scoped ESLint. No new AI execution, professional database operation, history reset, scheduler activation or resource-budget increase was used.

No before/after model-token savings are claimed: no comparable post-change inference benchmark was authorized or run. The observed input/output/cache breakdown is evidence for subsequent bounded context-efficiency work, not a fabricated savings estimate.
