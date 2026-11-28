# Bounded derived-task review — inactive

The owner approved implementation of subtask creation; expanded execution is separately gated by DEV-EXPANSION-001. The old approved development target cannot authorize these changed sources. All operations preserve owner pause, prior approvals, reservations, attempts and worktrees.

Derived definitions live in the existing canonical `.automation/state.json` under `derived_tasks`. `Engine.queue()` materializes those definitions with the owner-maintained root queue; this is not a second scheduler or task queue. Only the trusted controller can create definitions; marked specialists are rejected explicitly and the OS profile denies controller/state/Git writes. Original root grants remain owner-maintained and exact-bound. Runtime derived definitions never get written into or silently change those root grants.

Each definition contains a deterministic parent/specification ID, parent/root/milestone, assigned role, requirements, deliverable, criteria, inherited dependencies/actions, exact output paths, data path/SHA pairs, checks, budgets, retry limit, required/optional flag, creation time, authorization provenance and fingerprints. Set-like fields and text whitespace normalize locally to deduplicate equivalent proposals without inference. Identifier collisions fail closed. Every admission revalidates the parent fingerprint and the exact canonical child definition.

## Proposed limits

- One child depth; no recursive children.
- Four lifetime children per root and128 total materialized tasks.
- Three lifecycle attempts shared by the original parent and every child. Existing failed parent attempts count; a child has at most one attempt and one supported revision.
- At most12 model stages per family, still within the unchanged shared16 launches per rolling24 hours.
- The family's model-seconds ceiling is the parent's original three-attempt envelope: `3 × (2 × parentModelSeconds + 2 × min(parentModelSeconds,300))`.
- Its local-check ceiling is `3 × 2 × parentTestSeconds`. Existing attempts consume a conservative baseline; subsequent stages reserve their full timeout before execution. Splitting never increases those totals or refunds failed/reserved stages.

These values are proposed exact policy, not currently active authority. Child budgets may be lower, never higher. Protected paths, extra data/hash access, commands/checks, provider/network/product/methodology/milestone powers and roles cannot expand. Inherited dependencies cannot be omitted. Whole-graph cycle validation runs before persistence. Failed children require review rather than replacement tasks; exhausted parents cannot create a first child either.

Creation persists proposed→validated→ready events and an exact authorized definition atomically in the existing state. The existing runner supplies running/verification/completed/blocked/failed/interrupted/approval-required states and immutable review/checkpoint receipts. Required children need actual accepted independent implementation review before the parent can execute or be accepted; optional children do not gate parent completion. Implementation acceptance does not establish scientific evidence closure: the M6 parent acceptance gates remain separate.

## Operator and verification

After a future exact approval, arming and explicit owner resume, a trusted orchestrator can invoke `python3 scripts/automation/orchestrator.py create-subtask --parent-task EXACT_PARENT --spec EXACT_BOUNDED_JSON`. The command accepts only the fixed specification schema, performs deterministic local validation and requires active expanded authority. No model can approve its own scope or call this through its restricted command profile. No live child was created during implementation; synthetic fixtures exercise the full mechanism.

Tests cover default inactivity, exact deduplication including formatting/order, inherited action/path/data/check/role/budget limits, blocked dependencies, graph cycles, recursive/count limits, first-child retry evasion, failed replacement holds, tampered definitions, required/optional acceptance, existing attempt/history retention, shared model/check ceilings and marked-specialist rejection. No reservation or attempt counter is reset.
