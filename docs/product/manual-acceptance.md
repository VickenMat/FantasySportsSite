# Existing-application manual acceptance packet

This packet proposes an isolated acceptance session. It does not authorize development reseeding, changing a legacy roster, new provider acquisition, migrations, unattended controller activation or public deployment. Existing detailed journeys remain in `docs/M4_ACCEPTANCE_GUIDE.md` and the current real-source reports.

| Journey | Expected behavior | Evidence to record |
| --- | --- | --- |
| Public landing and account | Brand returns to landing with authenticated Dashboard/Account; explicit sign-out clears session | Navigation screenshots; session remains valid between pages |
| Fresh normal league |2/4/6/8/10/12 and supported odd sizes; selected sports/format/competition retained; calendar uncertainty explicit | Created league/cycle IDs in disposable schema; no orphans on rejected configuration |
| Invitations and role permissions | Private invitation works; nonmember cannot mutate; commissioner-only settings enforced server-side | Two-account walkthrough, denied request and unchanged row counts |
| Draft and recovery | Queues, saved timezone/DST schedule, pause/reconnect and reversible correction work; actual roster blocker names responsible sport | Pick/queue state before/after restart, exact diagnostic, no destructive cleanup |
| Lineup and acquisition | Legal slots, shared capacities and individual game locks preserved; claim preview private/write-free; cancellation releases reservation | Pending and settled claim evidence; no forced unknown eligibility grant |
| Salary and trades | Vickrey second-price/floors, dead cap, multi-party revisions/review and mixed assets conserve balances | Audit/revision IDs and before/after balances; rival bids remain sealed |
| Competition correction | Eligible captured starters only; original postponed week retained; provisional correction before clock; finalized awards protected | Snapshot/ledger/clock/result chain, clear fixture chronology labeling |
| Lifecycle | Independent sport rollover idempotent; finalized placement orders rookies; retired identity remains owned | Synthetic evidence explicitly labeled; repeated worker adds nothing |
| Accessibility and mobile | Keyboard navigation/dialog focus, visible errors,320/390px and zoom preserve actions | Screen sizes, keyboard path, observed failures and retest receipt |
| Operational data limits | Unknown versus zero, unsupported versus unknown position, source freshness and observed clock labeled truthfully | Four-sport pages; no live SLA or scientific balance claim from fixture |

Owner signoff is separate from automated fixture results. Capture version, isolated fixture identity, scenario, expected/observed behavior, screenshot/report path, issue owner, retest result and signoff date. A blocker in one legacy league does not establish a defect in every sport; record the exact cross-sport compliance reason. Accepted app journeys do not close M6 scientific evidence or authorize M7.
