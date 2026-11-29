# M4 unresolved and externally blocked behavior

The M4 master specification supersedes earlier proposals and resolves salary increases, dead cap, Vickrey acquisition, keeper costs, H2H structure, tiebreakers, universal budgets, and NFL Week 18 handling. This document is reconciled through the M5/M6 evidence work on 2026-11-28. Historical M4 counts describe the original archive, not current coverage. Later approved append-only enrichments and narrow recurring policies supersede the original blanket data-absence statements; none authorize inferred missing values or unrestricted feeds.

| Area | Remaining dependency | Safe behavior |
| --- | --- | --- |
| Contracts | Expiration, extensions, tags and restricted free agency are deferred beyond M4. | Contract automation stays disabled; no expiry is inferred. |
| Rookie eligibility | Coverage is source/player-specific; approved explicit classifications now exist for some players. | `PENDING_DATA`; no player is inferred to be a rookie from age, draft year or absence. |
| Injury and IR | Approved prospective availability observations cover a subset; complete coverage is not established. | Only verified evidence can unlock IR; offseason inactivity and retirement do not qualify. |
| Retirement | Verified retirement evidence is not bundled. | Players remain rostered and are never inferred retired from missing statistics. |
| Professional schedules | V5 is accepted. Four NBA crosswalk rows remain unresolved, five future starts are unpublished, and observed season boundaries lack independent verification. | Use accepted games where eligible and keep unavailable dates pending. |
| Correction publication time | The development archive has no official publication timestamps on its 107,312 stat revisions. | Preserve original revision/publication fields. Use only separately approved observed-completion and box clocks where their required evidence is complete; keep unsupported outcomes provisional. Never relabel an observed clock as an official publication timestamp. |
| Waiver game clock | V5 alone gives starts/status, not completion instants. Later observed completion evidence covers only specific games. | Apply the verified release clock. Apply game-completion holds only where approved evidence provides the required instant; unknown completion remains pending. |
| Schedule normalization | Formula is explicitly unapproved. | Extension point only; never apply a multiplier. |
| MLB/NBA position repair | Seven immutable recovered CSV sources are now retained and excluded from Git. Reviewed MLB historical position revisions were appended; NBA estimates and conflicts retain provenance and are not official current eligibility. | Use approved evidence for its exact player/season and historical/current purpose; display unknown elsewhere and retain canonical IDs. Do not infer positions from age, role category or missing records. |

## Final decisions resolved by the latest request

No rookie lottery or ordinary custom ordering; reverse finalized standings only. Same-round playoff elimination uses original regular-season seed. Standalone universal cap transfers remain available throughout the current cycle; mixed trades obey all player deadlines. Player-specific acquisition floors use min(existing floor, new release penalty) and disappear when free agents in the applicable offseason. These are final rules, not remaining product gates. Over-cap franchises restore compliance through cuts; ordinary outgoing trades cannot replace the required releases, while compliant incoming proposals remain eligible. There is no pending authorization to add a bypass.

## Data blockers

The original M4 missing-input counts remain in `PLAYER_DATA_AUDIT.md` as historical evidence. Subsequent exact NHL faceoff/shorthanded revisions and MLB role/materialization approvals are recorded in `M5_REAL_DATA_REVIEW.md` and the M5 completion reports. The confirmed MLB rule is PITCHER for the starting pitcher, otherwise HITTER when the player bats. Unresolved appearances remain withheld; no unknown input becomes zero. Recovered source positions are reconciled by canonical identity, season and evidence; estimates do not become official current eligibility. Existing accepted Parquet inputs remain unchanged.

Current historical scientific blockers are enumerated in `product/historical-source-review.md` and its target-fingerprinted proposals. The four historical parents remain externally blocked. Source metadata review is not acquisition authority, an executable manifest, independent corroboration, or acceptance of a four-sport M6 cohort.

Rookie drafts default to four rounds and support longer persisted configurations through the approved lifecycle migration. Inventory expansion preserves existing original slots and traded ownership. Rookie lottery and ordinary custom ordering are revoked. Reverse finalized sport standings is mandatory.

Availability, retirement, rookie, completion-clock, season-boundary and publication coverage must each be evaluated for the specific retained evidence; no archive-wide completeness is asserted. The reconstructed master specification is now authoritative for confirmed decisions; isolated synthetic fixtures must exercise the corresponding mechanisms without manufacturing production evidence.

## Administrative safety boundaries

Offseason removal archives a franchise through an append-only event; it never deletes its team, results or ownership history. Every sport needs verified offseason bounds; championships and drafts must be finished, at least two participants remain, and assets/reservations/obligations must be resolved. Outstanding original or owned rookie selections block removal rather than being silently cancelled or reassigned.

Score corrections add audited signed adjustments inside the competitive correction window, with compensating entries for reversals. They preserve all V9 ledger entries and captured lineups; final results remain frozen. Draft undo/correction applies to the last reversible selection of an unfinished, paused traditional initial snake draft. Original immutable snapshots remain intact, replacements carry append-only label evidence, and timer jobs use a fresh correction generation. Downstream lineup/movement history, consumed rookie entitlements and settled auction accounting cannot be silently unwound. These are supported-operation guards, not missing-data excuses or ordinary rookie-order controls.
