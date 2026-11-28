# Standing expansion: Control Center review

The existing nine-section V2 dashboard is extended, not replaced. The new panels are observational: no subtask creation, automatic recovery, acquisition, approval or activation control is added. Implementation authority and expanded runtime authority are explicitly separate. Existing owner approval and activation history is not rewritten by UI work.

Before editing, the UI workstream read the canonical control marker: mode `paused`, reason `WORKSPACE_DRAIN`, and no `active-run.json`. The integration owner remains responsible for the host-level quiescence/source/activation audit. The UI does not resume managed execution or downgrade stale autonomous authority.

## Readable views

- **Overview:** proposed-versus-active expansion status, exact separate approval identifier and observed canonical subtask/acquisition/recovery counts. Missing snapshots remain unavailable.
- **Tasks:** parent-child linkage, required/optional status, milestone, lifecycle, attempt count, creation time, inherited actions, exact writable paths, read-only dataset hashes, definition fingerprint and creation provenance/events. The canonical queue remains authoritative. Completed diagnostic code cannot establish scientific acceptance.
- **Infrastructure:** recovery eligibility and reasons, shared attempt budget, cooldown, missing history, intervention flags, immutable outcomes and post-check health. Policy eligibility is not called runtime authorization while expansion is inactive. The view provides no restart button.
- **Acquisition:** exact provider/product/season/purpose boundaries; authorization/license/retained-source status; proposed manifests; request progress, target counts/hashes, bytes, request consumption, quarantine and scientific-review state; external blockers and retained diagnosis coverage. Missing values never become zero. Where aggregate retained bytes are derived, every contributing request must expose a numeric value. A source download or implementation review is never labelled cohort acceptance.
- **Settings:** proposed depth/child/queue/family-resource limits, narrow recovery limits/cooldown, shared acquisition rate bounds and additional-spending authority. All values come from the backend snapshot; existing enforcement remains separate.

Comfortable/Compact/Large typography, responsive tables, escaped React text, local-session authentication, CSRF and existing controls remain intact. Detailed paths/fingerprints are expandable. No new queue, telemetry collector, command endpoint or provider URL is constructed by the frontend.

## Actual observations and rendering fixtures

`control-center/expansion-browser-check.mjs` first reads the actual authenticated backend snapshot and requires owner pause, no verified active managed execution and inactive expanded authority. It checks all nine sections at desktop and mobile widths and captures the new actual views.

A second, explicitly labelled **browser rendering fixture** supplies one synthetic child, a blocked recovery case/outcome and an externally blocked acquisition request. Its banner states that no server task, recovery, evidence or permission record was created. Fixture screenshots have `fixture-` names; actual screenshots have `actual-` names. The fixture exists only in intercepted GET responses in browser memory, not in any canonical queue or runtime file. All `/api/control` requests are intercepted/refused and the test requires their count to stay zero. No model, live recovery, acquisition, lifecycle, host-shutdown or approval action is performed.

Browser errors log only a fixed stage and safe acceptance message/error class. They do not print Playwright fill logs, passwords, session cookies, raw API bodies or account secrets. Screenshots occur only after authentication.

## Validation status

Full Control Center TypeScript, owned UI/browser-script ESLint, script syntax and whitespace checks passed during implementation. **Final assembled host browser execution passed.** [The recorded result](../../reports/expansion-ui-browser.json) covers all nine existing sections at 1536px and 390px widths, without horizontal page overflow or browser runtime errors. Actual backend observations confirmed owner pause, inactive expanded authority, the separate pending `DEV-EXPANSION-001` proposal and preserved Approved status for `DEV-ACTIVATION-001`. The snapshot contained zero actual subtasks/recovery receipts, four acquisition proposals and 29 provider inventory records; these are not live acquisition or recovery claims. Separate labelled browser-memory fixtures exercised nonempty inheritance, recovery outcome and externally blocked acquisition views. Control submissions and model calls both remained zero; explicit logout passed.

Screenshots are separated by provenance: [actual desktop Overview](screenshots/expansion/actual-overview-1536.png), [actual mobile Tasks](screenshots/expansion/actual-tasks-390.png), [synthetic mobile Tasks](screenshots/expansion/fixture-tasks-390.png) and [synthetic desktop recovery](screenshots/expansion/fixture-infrastructure-1536.png), with additional actual/fixture views in the same directory. Initial visual inspection prompted a mobile summary-label spacing correction and a fixture banner immediately below every page heading. The final browser run passed after those changes.

No production/development database operation, network acquisition, model call, service recovery, queue/grant mutation, approval decision, scheduler install or activation was performed by this UI workstream. Owner pause and the prior approval history remain preserved.
