> Historical5e04f06 review: this prior exact scope was subsequently approved by the owner and installed. Current modified sources are owner-paused and require the separate [expanded review](STANDING_ACTIVATION_REVIEW.md). Statements below describe the original proposal-time observation, not the current installation state.

# Exact unattended development activation review

This is the sole pending activation request, **DEV-ACTIVATION-001**, for task **AUTO-DEVELOPMENT-001**. It supersedes the withdrawn read-only request. No approval, arming or installation has been performed. The later user instruction explicitly withholds persistent scheduling until this new exact writable scope is reviewed and approved.

Target fingerprint: `1095ff87f55bd03a83b1f0b0c95d6d2e2eb99cc43d977c945ecd0b06aa224e6c`

Task fingerprint: `43aa55fe9460adbba93043b3b73a4d0942718061d945ecc435c0f0d5798c0531`

Required scopes: **enable_unattended** and **enable_writable_execution**, together. An authenticated owner decision must bind both exact fingerprints and a future timezone-qualified expiration. Queue text, an agent-generated verdict or the old read-only approval cannot supply that authority. Recording approval alone cannot arm or install a job.

## Exact proposed operation

- Existing ChatGPT authentication only; additional spending authorization **$0**. No API fallback, purchasing or top-ups.
- macOS user job `com.fantasyevolution.development`; interval **900 seconds**, `RunAtLoad=false`, no KeepAlive or extra triggers.
- Fixed absolute Python/controller command: `orchestrator.py develop --max-tasks 2` in the permanent repository. Local eligibility checks make no model call while idle.
- At most **two** task continuations per cycle, **three** specialist ceiling, currently **one active model stage** at a time.
- At most **three lifecycle attempts** per task and **one supported revision** per attempt.
- At most **16 shared rolling model-launch reservations per 24 hours**, retaining all prior timestamps. At the V2 snapshot all16 reservations remain in-window; first eligibility is2026-11-29T03:07:43.691869Z. No counter reset makes activation immediately execute.
- Maximum budgets: review **300s**, research **900s**, implementation **1,800s**, local processing/checks **7,200s**. Exact task grants can be lower.
- Only exact owner-granted writable worktree outputs and fingerprint-bound read-only data. Testing, separate native review and pinned hashes precede sole-authority fast-forward integration and normal main/origin push. No force-push, destructive rollback or user-change overwrite.
- Fixed Python, Node and unit-only Vitest check dispatch; no arbitrary shell endpoint, operational database credentials or unrestricted database runner.
- Only controller-origin usage/local-budget pauses may recover automatically after supported availability; explicit owner pause/emergency stop remains authoritative. Resuming autonomous mode rechecks the exact armed receipt and unexpired approval.

This does **not** authorize gameplay/scoring changes, V10, contract automation, M7, reserved campaigns, scientific acceptance without evidence, migrations/backfills, production deployment, provider purchases or public dashboard access. Historical acceptance dependencies stay gated. Optional DEV-DEMO-002 remains review-blocked and cannot be merged by this approval.

## Evidence and limitations

[Completion report](DEVELOPMENT_COMPLETION_REPORT.md), [actual implementation/continuation and rejected follow-on](../../reports/development-demo.json), [94 controller/49 dashboard/394 project checks](../../reports/development-verification.json), [actual isolated Node/Vitest checks](../../reports/development-unit-runner.json), [data preservation](../../reports/development-preservation.json), [frozen artifacts](../../reports/development-frozen-artifacts.json), [no loaded job observation](../../reports/development-scheduler-observation.json), [source manifest](DEVELOPMENT_ACTIVATION_MANIFEST.json).

The accepted full lifecycle pushed312d5d3. The next task was selected automatically but its independent quality gate correctly prevented integration. Specialist execution is serial, external historical evidence remains unavailable, and the command sandbox is not separate-OS-user isolation. Host reboot/provider exhaustion tests are fixtures; actual dashboard restart, sandbox enforcement, implementation, tests, review, integration and push are observed.

After a separately recorded exact owner approval and verified checkpoint, the gated commands `activate-development` and `install-development` may arm/load only this reviewed job. They have not been run. `uninstall-development` removes only the exact owned installation. Revoked, expired or changed approvals/source/grants prevent further execution.


## V2 exact review supplement — inactive

This freshly prepared target supersedes the earlier pending d505d991… target. The old manifest/approval are privately archived under `.automation/approval-history/`; no past evidence or reservation was reset. The complete source manifest includes V2 owner-control UI (`V2.tsx`), server/bridge, context preparation and lifecycle modules. Ordinary application source stays outside this security-source set. All task grants remain unchanged.

Current enforced policy and inactive proposed expansion: [policy review](V2_AUTHORIZATION_POLICY_REVIEW.md). Separate free-source acquisition proposal: [evidence review](V2_EVIDENCE_ACQUISITION_REVIEW.md). **Neither standing-scope expansion is included in this activation.** No new provider product, specialist network, automatic subtasks, service recovery authority, migration or backfill is granted.

Recovery/shutdown: persisted owner pause/travel prevents admission after restart. Graceful drain admits only an already claimed writable task before its bounded deadline, then preserves/interrupts its owned execution. New claims are barred; stale armed authority never downgrades to assisted. Independent tools/deployment locks/unknown DB activity prevent shutdown readiness. Worktree cleanup is proposal-only; no unverified change is committed/discarded. Starting services does not resume AI.

**Proposed expiration for owner consideration: 2026-12-06T07:59:59Z (December5,2026,11:59:59PM Pacific).** This is a proposed end time, not a recorded approval. The actual pending record deliberately has `expires_at: null` and `decision: null`; the owner must explicitly choose a future expiration when approving the exact fingerprints. Null does not authorize execution. No activation or launchd installation has run.

V2 actual/synthetic verification and known limits: [completion report](V2_COMPLETION_REPORT.md), [browser/screenshots](../../reports/control-center-v2-browser.json), [no-model profile checks](../../reports/v2-profile-verification.json), [database preservation](../../reports/v2-preservation.json). The historical stale badge was not reproducible in the clean base; V2 critical-source changes are known and this fresh target reflects them.
