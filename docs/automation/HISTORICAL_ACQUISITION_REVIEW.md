# Controlled historical acquisition: implementation and exact inactive scope

The owner authorized implementation and testing, not expanded runtime activation. The operator, source proposals and handoffs remain **inactive**. Existing standing policy contains no approved acquisition/handoff fingerprints. No HTTP retrieval, new professional fact, database write, methodology change or scientific milestone acceptance occurred in this work.

## Operator and enforcement

`src/workers/historical-acquisition.ts --status` reads the sanitized public report. `--execute <64-hex manifest fingerprint>` accepts only a manifest from the committed exact index. It refuses offline-agent context, invokes the fixed trusted Python standing gate, reads private owner authorization, validates an exact catalogue entry/extraction profile, then obtains the existing provider lease/quota adapter. There are no arbitrary URL, shell, registry-edit, dataset-grant or promotion commands. The committed executable-manifest list is empty.

The new `historical-*` modules reuse existing `fetchPublicData`, `preserveObject`, release registry/windows and `reserveProviderRequest`. The quota namespace is exactly `open-release:<publisher>`, shared with the current operational scheduler across every sport/product. Provider concurrency stays one. Redirects and retries reserve from the same60/minute and600/hour windows; reservations are not reset. Future authorized execution writes only request/lease bookkeeping through existing tables, not professional identities, statistics, ownership, ledgers or current eligibility. No database was accessed during implementation/tests.

A strict manifest binds provider/product, season/version, purpose, canonical source-to-target IDs, requested fields, license/attribution reference, exact reviewed extraction profile, host/redirect policy, requests/body bytes/deadline/retries, source permission fingerprint, D1–D6 fingerprint, immutable destination and scientific-review requirement. New publisher/product/season/purpose combinations remain owner-gated. Extraction columns, season value and regular-phase values must match the reviewed catalogue profile; source-key aliases cannot silently select a first duplicate. No transformation can turn zero goals against into a shutout, a missing row into DNP or retrieval time into completion/publication/known-at time.

Only HTTPS GitHub release URLs for the declared publisher repository are eligible. Every GitHub hop must retain the exact approved source product path. GitHub release-asset hops are restricted to the existing asset host/path policy; other hosts/repositories/credential URLs are rejected. Signed redirect queries are not retained in receipts. Failed attempts and redirects consume shared quota. Body bytes are bounded across an operation; request count is a conservative quota-reservation count, while response receipts distinguish actual transport responses. A rejected hop may consume its reserved quota without contacting that URL.

Current bounds are at most12 reserved requests,64MiB body bytes,180seconds overall,60seconds per request and2 retries, subject to stricter per-manifest limits. Authority and effective expiry are checked before each request, after parsing and immediately before successful receipt publication. Worker expiry is capped to the earlier private/exact standing authorization. Revalidation observes owner pause/drain and standing-scope invalidation. Failed operations preserve a failure receipt and release only their own fenced lease. Nothing retries indefinitely.

## Retention, quarantine and scientific review

Raw bytes, derived facts, quarantine rows and immutable receipts live separately under ignored `data/historical_evidence/`, never in accepted/recovered/V5/frozen-partition locations. Content addressing reuses the existing no-overwrite storage mechanism; every child directory/object path is checked against symlinks and every receipt hash must be64hex. New evidence objects become read-only. Existing accepted inputs are untouched.

CSV/CSV.gz, JSON and Parquet adapters validate bounded containers and exact required fields. CSV stops after maxRows+1; JSON is capped at8MiB. Parquet uses projected reviewed columns, a capped row reader and a cumulative64MiB raw-plus-decoded GZIP/ZSTD/SNAPPY budget. Derived/quarantine serialization has a64MiB bound. Invalid schema, unsupported roles, missing fields, contradictory known values and conflicting duplicates are quarantined. Exact duplicates aggregate field-level row/column/hash proofs; excessive duplicate proofs are held. These are resource/structural checks, not certification that a publisher field means a missing historical fact.

Successful retrieval remains `PENDING` scientific review. A handoff requires a protected persisted controller-backed independent-review record, exact source/derived/quarantine fingerprints, unchanged D1–D6, a distinct producer/reviewer execution, and the fixed trusted standing handoff gate. Caller-supplied reviewer names or matching arbitrary hashes cannot establish review. The gate must already whitelist the stable handoff definition and the existing task's exact read-only derived path/hash. The operator never adds a task grant itself.

The stable handoff fingerprint excludes the current authorization fingerprint, avoiding a circular target inside its own activation manifest. Runtime authority is attached as a separate receipt envelope; renewal does not change the definition or overwrite an older authority receipt. This is same-user protected-file/audit enforcement, not a cryptographic signature or a claim of OS-account isolation. New dataset authority requires separate owner review if absent from current exact grants. Implementation review does not establish scientific acceptance; no M6 cohort or V9 baseline is accepted automatically.

## Current provider/product permissions

The exact20 current registered products, seasons, URLs, attribution references and byte caps are enumerated in `reports/historical-acquisition-status.json`. They are the existing current-season release permissions:

| Publisher | Exact products | Season interpretation |
| --- | --- | --- |
| nflverse | rosters, weekly player statistics, game results | NFL2026; a results file containing other years does not grant those years/purposes |
| SportsDataverse | MLB play-by-play, schedules, injuries | MLB2026 |
| SportsDataverse | NBA direct/listed rosters, player boxscores, schedule results, injuries | file suffix2027 means2026–27 |
| SportsDataverse | NHL skaters, goalies, scoring CSV/Parquet, game-info, events, rosters, injuries | file suffix2027 means2026–27 |
| SportsDataverse | NFL injuries | NFL2026 |

Current licenses are the already reviewed CC BY4.0 release-store grants, with preserved attribution and primary license references in the registry. General publisher approval is not a new2023 season/product/purpose permission. This task repeated no broad legal research or restricted API access. Nine existing2023/2023–24 immutable source objects referenced by the M6 reports were hash-verified locally: use these retained bytes first. Their earlier retrieval receipts do not establish new standing authority to refetch all historical seasons.

New historical seasons/products, newly automated official publication references and unresolved licenses require exact review. Restricted direct league/ESPN APIs, paid feeds, credential scraping and undocumented endpoints stay disabled. Existing official references may be inspected as retained evidence; no collector was activated for their publisher websites.

## Actual M6 local diagnosis and priorities

The reproducible local entry points are:

```sh
python3 scripts/historical_evidence/diagnose.py
node --import tsx src/workers/historical-acquisition-inventory.ts
```

They read retained reports/JSONL/compiled traces, verify linked source hashes and write only new separate target inventories and sanitized reports. They initialize no database and issue no HTTP requests.

| Blocker | Exact retained result | Next source/evidence requirement |
| --- | --- | --- |
| Canonical2023 regular games |5,244 unique sport/game keys | NFL272/NBA1,230 membership already supported; MLB2,430/NHL1,312 alternative remains gated under D6 |
| Verified completion UTC days |3,710 verified /1,534 missing | NFL270,NHL1,260,MLB3,NBA1 actual completion days; no scheduled-date/duration/fetch-time replacement |
| Corrected unresolved assignments |12,479; all keys preserved |12,426 participation/membership targets plus53 separately known-played missing-SO components |
| Corrected NHL missing shutout components |53 exact trace/source-outcome joins | Explicit credit, not sole-goalie/zero-GA inference; original52 remains a distinct historical denominator |
| Accepted four-sport cycles |0 | Independent scientific evidence review and unchanged existing M6 gates |

The52 retained official NHL summaries contain useful completion/context evidence but do not publish the required explicit shutout credit. The three MLB final-call exceptions remain718394,716453,716404; NBA401585363 retains an end-day/PBP conflict gate. Different same-upstream filenames or matching counts do not establish independent inventory closure.

`reports/historical-acquisition-target-proposals.json` pins four prioritized target sets with task IDs, canonical keys, counts, source-artifact paths and fingerprints. Full target rows remain ignored under `data/historical_evidence/proposals/`; reports bind their fingerprints. The executable acquisition manifest index is intentionally empty: no newly approved licensed product with a reviewed extraction profile currently establishes these missing facts. Filling it with an invented column or a redundant download would not be progress. Requests remain source-permission/evidence blocked; don't spend repeated AI attempts on unavailable facts.

No actual tiny acquisition was run because no new historical product/season/purpose operation is authorized and the useful existing bytes are retained. Actual recovered-new-fact count is zero; all network acceptance results below are explicitly synthetic fixtures.

## Verification and remaining activation

Unit fixtures exercise arbitrary/unlicensed URL rejection, product/season/purpose/extraction drift, same-host and cross-host redirect rejection, request/byte/deadline limits, authority revocation, exact existing60/minute600/hour shared quota and lease fencing, immutable retention, source schema/known-field conflicts, explicit zero versus missing SO, symlink/hash traversal/drift, forged scientific reviews, stable handoff renewal and exact existing dataset grants. No professional database, model inference, provider request or live service mutation is used.

```sh
npx vitest run tests/unit/historical-acquisition*.test.ts
npx tsc --noEmit
```

The expanded standing policy, operator hashes/catalogue, any future exact product/extraction permission, acquisition whitelist and handoff/task dataset grants require the applicable owner approval before runtime. Owner pause remains authoritative. Current requests/launch attempts/budgets are unchanged; no scheduler was resumed or reinstalled by this work.

Final targeted receipt: **22/22 unit fixtures passed**; project TypeScript, scoped ESLint, Python compile and diff checks passed. Independent review closed the raised authority, path, expiry, redirect, extraction, resource and quarantine-tamper findings. `--status` additionally projects bounded immutable runtime receipts through `historicalProgress`; future actual requests/bytes/quarantine are not permanently hardcoded to the initial public zero snapshot. Runtime receipt projection exposes counts/status/hash IDs only, with explicit coverage bounds. All actual new acquisition/scientific-review/handoff execution remains unverified and inactive.
