# NBA draft blocker and roster mutation diagnosis

The observed NBA draft at pick 11 is blocked by a **different sport's legacy NFL roster**, which uses 14 of five bench positions. It is not evidence of an NBA roster containing 14 bench players. The draft's franchise-wide compliance check is working as designed. A separate, reproducible computer-lineup defect was found and fixed; it did not cause these human-managed legacy rows.

[Sanitized provenance and verification report](../../reports/product-nba-roster.json). Operational roster entries, picks, results and ownership remain unchanged.

## What the retained evidence establishes

The read-only development sample, observed November 28, 2026, contains two human-managed, normal dynasty NFL rosters from the same league. One has 14 owned players, all on the sport bench; the other has 13 owned players, ten on the sport bench and three in starting positions. Their configured sport benches contain five positions. Respectively 13 and 12 owned players are classified synthetic; those classifications are existing evidence, not changes made for this investigation.

The blocked NBA background job's exact franchise/roster references match the first NFL roster. It records NBA pick 11 and the error `14/5 bench slots`. `makePick` calls `currentCompliance` for the franchise, which checks all its sport rosters and shared reserves. An NFL violation therefore properly prevents an NBA acquisition. The NFL draft is already complete at pick 28, with 14 rounds; that does not imply the active NBA draft should ignore the inherited violation.

All observed acquisitions in these two NFL rosters date to November 24. Their audit history includes `M4.3 migration baseline` assignments; no `Computer lineup optimization` events were found in the supplied roster audit. Git history at `1f0107f` shows ordinary draft acquisitions written directly to `BENCH`, before bounded repeated-slot placement existed. The M4.3 migration in `ba7bb36` deliberately preserved every existing row, original slot and timestamp, assigned deterministic one-based indices, and appended baseline events. It did not invent ownership or silently redistribute legacy players. The retained data and history support legacy pre-M4.3 placement as this blocker’s origin, rather than a current NBA draft regression.

The grouped audit includes historical/released entries, so its event totals are not presented as counts of currently active players. The supplied sample has zero immutable lineup snapshots for the two affected rosters. That observation does not authorize rewriting picks, audit events, statistics or past results.

## Separate current defect and correction

The old `setComputerLineups` implementation greedily filled supported starters, assigned every remaining unlocked player to `BENCH` using an unbounded increment, then recorded compliance without rejecting the result. Missing current position evidence could turn a capacity-compliant 14-player roster into 14 bench assignments. The old query also omitted locked occupants and franchise-wide shared reserve occupancy when planning. This implementation dates to `ba7bb36` and is shared across sports and league formats.

The correction uses a pure bounded placement planner and a transaction-fresh view of the entire franchise:

- Accepted as-of position evidence controls starting eligibility; unknown positions never grant a starter position. Existing historical/current source separation remains intact.
- Matching accounts for flexible positions without stranding a specialist. It respects configured sport and shared bench capacities, including zero/custom overrides.
- Locked starters/reserves, other sports, IR and rookie overflow remain fixed. Out-of-range locked positions cause a rejected plan rather than additional placements around an invalid occupant.
- Existing noncompliance stops computer optimization. An infeasible legal replacement preserves every assignment; no ownership, cut, artificial overflow or unsupported eligibility is manufactured.
- A serializable transaction reads current occupants/settings, checks compliance before mutation, rechecks operational game locks for changed normal-league entries, writes atomic assignment audits and rejects any noncompliant result.

This is an ordinary enforcement fix, not a new roster size, eligibility rule, scoring rule or repair of existing development data. The separate historical blocker remains visible until an owner-authorized correction is chosen.

## Mutation-boundary audit

The following is a source audit of the current entry points, supported by existing regression suites and the new focused fixtures. It is not a claim that every permutation of every route was newly executed.

| Boundary | Existing enforcement / disposition | Evidence |
| --- | --- | --- |
| Draft creation and ordinary picks | Franchise compliance before start/pick; configured total capacity; legal first-open slot; failure occurs before pick/ownership creation | `src/server/draft.ts:84`, `:208`, `:223`, `:235`; new cross-sport rejection fixture |
| Rookie draft | Explicit verified rookie evidence and separately labeled temporary rookie overflow; no ordinary bench overflow permission | `src/server/draft.ts:205`, `:232`; existing rookie-draft tests |
| Free-agent addition | Existing compliance, acquisition/waiver restrictions and bounded sport bench placement | `src/server/rosters.ts:75`, `:92`; roster-waivers tests |
| Manual moves/swaps | Ownership, game locks, two-way eligibility, configured destination/shared capacity, salary compliance and compliant-or-strictly-improving result | `src/server/rosters.ts:158`, `:164`, `:218`; roster-recovery and roster-waivers tests |
| Computer moves | Previously missing bounded placement and rejection; corrected here | `src/server/rosters.ts:226`; new pure and isolated integration tests |
| Waiver submission and settlement | Pre-compliance; conditional cut validation; capacity rechecked at settlement before atomic ownership/FAAB writes | `src/server/waivers.ts:40`, `:127`, `:136`; roster-waivers tests |
| Legacy two-party trades | Explicit conditional cuts; bounded destination bench; both franchises must be compliant after settlement | `src/server/trades.ts:175`, `:187`; existing trade tests |
| Revisioned/multi-party trades | Explicit accepted cut assets; legal acquisition placement; all participants checked after atomic settlement | `src/server/advanced-trades.ts:199`, `:234`; advanced trade tests |
| Auction/salary settlement | Compliance before settlement; accepted eligibility and bounded sport/shared capacity; finance settlement remains atomic | `src/server/auctions.ts:113`, `:128`; salary-auctions tests |
| Keeper/season retention | Explicit configured keeper selection; bounded retained sport-bench indices; original entries/history retained | `src/server/league.ts:422`; dynasty/keeper/lifecycle tests |
| Commissioner release and draft undo | Explicit authorized corrective release/undo; append audited history rather than adding bench ownership | `src/server/roster-administration.ts`, `src/server/draft-corrections.ts` |
| Seed/import/fixtures | Current seed creates no roster ownership; historical stats/player imports do not create live roster assignments. Explicit acceptance workers create scoped synthetic/disposable fixtures directly | `prisma/seed.ts`, existing guarded acceptance workers |

Dynamic roster limits are application rules; direct fixture SQL or externally applied data can bypass application placement checks. Unique positive slot constraints alone do not certify configurable capacity. No database migration or new trigger was introduced.

## Verification

Eleven focused planner unit tests cover all four sports, unknown positions, exact/custom capacities, shared and locked reservations, IR/rookie preservation, flexible matching and invalid retained indices. Five integration tests run only through the existing disposable-schema wrapper in `fantasy_evolution_test`:

1. Redraft 14-player NBA roster with unavailable positions rejects an infeasible plan without writing 14 bench rows.
2. The same regression in dynasty.
3. Source-backed legal optimization preserves a locked center and another sport's shared bench occupant, retains ownership and appends only legal move audits.
4. Existing 14/5 computer overflow is refused without silently repairing or releasing players.
5. NFL 14/5 overflow prevents an NBA pick, preserving the draft cursor and leaving no pick, transaction or ownership fragment.

All five passed. Five compliance unit tests also passed, including an explicit cross-sport reason assertion: `Sport roster NFL (nfl-roster) uses 14/5 bench slots.` The existing draft blocked banner renders that reason and offers the commissioner roster-correction link; no new route or database mutation was needed. An initial fixture selected the wrong franchise using zero-based access to a one-based draft cursor; the fixture was corrected, with no assertion or gameplay rule weakened. TypeScript and scoped ESLint passed. The parent milestone verification records the full regression results separately. No dedicated new salary financial scenario was executed here; salary enforcement remains in the unchanged shared compliance service and existing salary-auctions suite.

## Owner-reviewed remediation proposal

**No corrective development write is authorized or prepared for automatic application.** The reviewed state fingerprint is `5fbd8218b5cb33048bb2fe813b730570206195177998a95ab756771183613406`. Exact IDs and complete frozen target states are retained privately, not in Git. There are nine excess sport-bench assignments in the first franchise and five in the second.

Before selecting changes, the owner/commissioner must decide which exact players may move or be released. Starting-slot moves require currently accepted position evidence; missing or synthetic historical positions cannot supply that authority. Shared bench capacity may be used only where a chosen legal open slot exists. Unknown players are not arbitrarily reassigned to make health appear green. No release, pick undo, draft reset, team removal, new eligibility grant or backdated event is proposed implicitly.

A concrete correction should bind exact current entry/configuration fingerprints, chosen old/new slots or expressly chosen cuts, current lock/source checks, commissioner identity and reason. It should append prospective audit events, preserve original draft selections and historical source evidence, validate before/after franchise compliance and replay safely in a disposable copy before a separately approved development application. If valid starting evidence is unavailable, retain the blocker and request exact owner choices; unrelated authorized work can continue. An explicit commissioner draft pause is possible containment, not a roster repair, and has not been performed.

## Catalogue acceptance reconciliation

`APP-ROSTER-001` is implemented and tested as ordinary maintenance: capacity errors now identify the violating sport from the actual roster entries. The existing NBA draft blocked banner and audited-correction navigation render this explanation. Limits, franchise-wide policy, ownership and historical overrides are unchanged. Owner-required manual acceptance remains separate from these automated checks.

`APP-LINEUP-002` is already covered by this correction, not a second executable implementation task. The adversarial flexible/specialist fixture and an independent exhaustive oracle over all 64 three-player/two-position eligibility graphs verify maximum legal starter matching, no duplicate ownership assignment and unique slot occupancy. Locked/shared/IR constraints are covered by pure fixtures; the isolated source-backed integration preserves the actual locked center and other-sport reserve. This verifies the stated matching/constraint acceptance criteria. It does not grant a sport permission to bypass another roster's franchise-wide noncompliance; a catalogue title suggesting that behavior should be narrowed rather than changing established gameplay.
