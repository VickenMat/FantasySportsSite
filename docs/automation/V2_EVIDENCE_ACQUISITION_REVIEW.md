# Historical evidence acquisition: inactive review proposal

**Status: design only.** This document enables no network capability, provider product, acquisition schedule, task grant, migration or backfill. The four existing writable historical grants remain offline diagnostics. Integrating their tools cannot close a scientific evidence gate when the required source facts are unavailable.

## Current authority and limitations

`M61-INVENTORY-002`, `M61-COMPLETION-003`, `M62-PARTICIPATION-004` and `M62-NHL-STATS-005` have exact output/test grants and read-only historical inputs in [DEVELOPMENT_TASKS.json](DEVELOPMENT_TASKS.json). Their command network remains denied. They can inspect retained facts, quantify coverage/conflicts and build reproducible diagnostics; they cannot independently acquire missing external evidence or authorize M6.1/M6.3 acceptance.

The existing [release source catalog](../../src/ingestion/open-data/sources.ts) identifies reviewed nflverse/SportsDataverse products, primary publisher references, attribution, license evidence and byte bounds. [Existing release storage](../../src/ingestion/open-data/storage.ts) already provides bounded retrieval and immutable content retention. [The registry](../../src/ingestion/open-data/registry.ts) specifies shared limits of **60 requests/minute and 600/hour**. These existing mechanisms and accepted provider boundaries should be reused. Existing provider approval is not blanket permission for every season, endpoint or redistributed artifact.

The existing licensed source paths support only the exact reviewed products/seasons and purpose. They do not authorize arbitrary URLs, restricted direct league APIs, raw repositories with unresolved licensing, credential scraping, paid sources or specialist internet access. This proposal does not expand the accepted recurring source/promotion policy or reacquire accepted V5 schedules.

## Proposed bounded workflow

1. **Diagnose locally first.** Use retained recovered CSVs, accepted Parquets/V5 artifacts and immutable previously fetched seasonal products. Produce exact canonical game/player/season keys, required missing fields, conflicting facts and a source inventory. Avoid repeated model launches for a task deterministically held for external evidence.
2. **Prepare an exact acquisition manifest.** Name the already reviewed product/source ID, provider, season/version, missing-field purpose, retained primary license/attribution proof, allowed release hosts, redirect policy, maximum bytes/requests, shared request windows, deadline, retry bound and output destination. Any unregistered product, historical season or new permission must be separately reviewed and explicitly approved before use. No arbitrary URL or shell command is accepted from a model.
3. **Use a trusted fixed retrieval operation.** An owner-authorized acquisition operator uses the existing release downloader and shared per-request reservation callback. Account for redirects as requests and fail closed on rate/deadline/size/host violations. Conditional requests may reuse accepted immutable bytes; no model inference is needed to poll, hash, inspect a schema or honor backoff. The operator has no database deployment or promotion authority. This stage is separate from offline specialist execution.
4. **Retain immutable source bytes and receipts.** Store original bytes separately from derived enrichment, addressed by SHA-256. Record source product/version/URL, license references, request/response receipt, retrieval time, actual source timestamps where exposed, byte count and hash. Preserve older versions. Do not overwrite recovered inputs, accepted Parquets, V5 artifacts or frozen partitions. Keep large/raw inputs and private receipts out of Git; commit only permitted small manifests, code and documentation.
5. **Quarantine and normalize offline.** Validate container/schema/version, canonical identifiers, source completeness, duplicates, role semantics and all known-field comparisons before supplementing missing values. Reject ambiguous joins and conflicts. Preserve explicit nulls. Receipt time does not establish official publication, actual completion, participation or historical known-at time. No clock or eligibility backdating is allowed.
6. **Review the evidence independently.** A separate reviewer inspects source/permission receipts, exact target keys, field-level proofs, known-value conflicts, exclusions and before/after coverage. Code correctness is not authority to invent an approximation or accept a historical milestone. New methodology/product decisions remain owner-gated; D1–D6 and V9 stay unchanged.
7. **Create a read-only handoff.** Only validated derived artifacts are offered to specialist worktrees through new exact path/hash owner grants. Pin the transformation version, source hashes, target fingerprint and rejected records. The specialist receives no network or acquisition credentials and cannot rewrite source evidence. An updated grant or security-boundary change invalidates the relevant activation proposal for fresh review.
8. **Keep promotion separate.** Offline evidence review is not permission for a development/production backfill, current eligibility change, score publication, migration or finalized-result update. Any such change requires its own concrete reviewed scope and required owner approval. This proposal supplies no execution path for it.

## Field-specific holds remain meaningful

| Task | Useful offline output | Evidence still required for closure |
| --- | --- | --- |
| Regular-season inventories | Exact accepted schedule/source-key coverage and duplicate/conflict reports | Supported missing-game/phase identity facts; no fabricated games or acceptance from row counts alone |
| Completion UTC days | Precision-aware comparison of recorded completion evidence | Actual permitted completion/day facts; scheduled dates or retrieval dates are not replacements |
| Participation | Explicit participation/category masks and unresolved actor lists | Supported roster/category-complete participation evidence under the approved methodology |
| NHL statistics | Exact missing/conflicting field targets and reusable normalization | Explicit shutout-credit evidence where missing; never infer shutouts from zero goals against, or integer faceoff wins from percentages |

When evidence is absent, publish a precise blocked reason and let unrelated authorized work continue. Current offline diagnostic integration should not consume repeated attempts trying to acquire facts its permission profile denies. Existing attempts, unknown usage, worktrees and review receipts remain preserved.

## Required owner review before expansion

The owner-reviewable proposal must bind the exact acquisition manifest, provider/license evidence, fixed retrieval implementation, rate/byte/deadline/retry limits, immutable storage/quarantine paths, independent review requirements and proposed read-only handoff grants. It must clearly identify which existing permissions cover the request and which new product/season/security permissions are requested. No approval is inferred from this document or from a code review.

Additional spending authority stays **$0**. There are no purchases, credit top-ups, paid API fallbacks, new paid services or unrestricted network capabilities. Do not bundle new evidence-acquisition authority into approval of the already implemented development scheduler. That scheduler remains separately exact-hash/expiry gated and inactive until explicitly approved.

## Verification before any enablement

Use isolated fixtures to prove rejection of arbitrary/unlicensed URLs, cross-host redirects, excess requests/bytes, unknown schema versions, hash drift, duplicate/conflicting keys and missing field-level proof. Verify replay retains immutable bytes, quarantine does not promote records, accepted inputs/V9 rules remain unchanged and specialist handoffs are read-only. Then report an actual small permitted acquisition, if and only if its exact scope is already authorized or separately approved. Synthetic fixtures are not evidence that missing historical facts were recovered.

No acquisition, permission change, queue/grant update or network activation was performed to prepare this proposal.
