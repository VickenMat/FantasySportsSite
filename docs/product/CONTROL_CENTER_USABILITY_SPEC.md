# Control Center | Major Usability Simplification

Add this to the current implementation request. Complete the executable backlog authorization work already requested.

The owner finds the Control Center unnecessarily complicated and frequently does not understand what to do, what agents are doing, what they are waiting for or which pages to visit.

Redesign the existing interface around the needs of a nontechnical product owner. Do not rebuild the underlying automation architecture.

## 1. Navigation

Move Product Management directly underneath Overview.

Organize navigation into three visual groups:

WORKSPACE
- Overview
- Product Management
- Needs Your Attention

DEVELOPMENT
- Agents
- Tasks
- Activity

SYSTEM
- Token Usage
- Git & Testing
- Infrastructure
- Settings

Needs Your Attention should consolidate access to existing approvals, product decisions, manual testing requests and actionable blockers.

Preserve existing underlying routes and functionality. Do not create duplicate approval or task systems.

## 2. Overview

Make the following information immediately visible:

- Overall development state.
- What the agents are doing right now.
- Why agents are waiting.
- What the owner needs to do next.
- Number of active agents.
- Number of executable tasks.
- Number of proposed tasks awaiting authorization.
- Number of features ready for testing.
- Subscription and local launch availability.
- Next eligible work.
- Overall system health.

Use a prominent plain-language status statement.

Examples:

"Development is running. The Software Engineer is working on draft reliability."

"Development is waiting for your approval of the proposed backlog."

"Development is waiting for launch capacity. No action is required."

"Development is paused. Select Resume when you want work to continue."

"No executable tasks remain. Submit a new request or review proposed work."

Show the actual reason based on controller evidence.

When multiple blockers exist, identify the most actionable one and explain the others.

Do not require the owner to interpret internal status codes.

## 3. Workspace controls

Keep all workspace action buttons at the top of Overview.

Preserve Confirm/Cancel dialogs.

Use simple descriptions that explain what each action actually does.

Display successful actions and failures clearly.

Do not expose routine command-line instructions unless the action cannot be performed through the dashboard.

## 4. Visual design

Apply a consistent color system throughout the entire dashboard:

- Green: healthy, working, completed, successful.
- Blue: ready, scheduled, proposed, informational.
- Amber: waiting, paused, degraded, approval required.
- Red: failed, critical error, emergency stop.
- Purple: testing, reviewing, verification.
- Gray: idle, inactive, unknown.

Use readable text labels and icons alongside color.

Use color selectively for meaningful states, not decorative clutter.

Improve typography, spacing, section hierarchy, contrast, alignment, card layouts and button consistency.

Preserve display-size preferences.

Support accessible contrast, keyboard navigation, desktop, mobile and 200% zoom.

## 5. Product Management

Make Product Management the primary place where the owner requests changes.

Prominently display:

- A natural-language request composer.
- My Requests.
- Backlog.
- Roadmap.
- Ready to Test.

Move detailed requirements, investigations, decision records and release history into a secondary advanced navigation area.

Support conversations with the orchestrator using existing persistent request threads.

Make it obvious whether a request is being analyzed, awaiting clarification, approved, queued, in development, in testing or completed.

## 6. Simplify backlog presentation

Replace dense technical tables with readable task summaries.

Each task should prominently display:

- Human-readable title.
- Short description.
- Priority.
- Current status.
- Why it matters.
- Whether owner action is required.

Move exact task IDs, file grants, hashes, test commands, dependency identifiers and technical evidence into expandable details.

Provide consolidated approval access where supported by the existing exact authorization model.

Do not imply that a proposal is executable when it is not.

## 7. Needs Your Attention

Create one clear owner action inbox using existing records.

Group items by:

- Decisions required.
- Approvals required.
- Ready for testing.
- Critical problems.

Each item must explain:

- What happened.
- Why it matters.
- What the owner needs to do.
- Recommended action.
- Consequences of approving or declining.

Provide direct navigation to the relevant existing action.

Do not make the owner search through multiple pages to discover what is blocking progress.

## 8. Plain-language terminology

Replace unnecessarily technical labels throughout the interface.

Examples:

"Owner pause persists: Yes" becomes "Development paused by you."

"External evidence source permission or facts required" becomes "Waiting for approved historical data."

"Proposed not executable" becomes "Awaiting approval to begin."

"Local reservation exhaustion" becomes "Waiting for AI launch capacity."

Keep technical values accessible in expandable details.

Repair empty headings, blank bullet lists and malformed evidence rendering.

## 9. Live status

Show verified current assignments, execution phases, elapsed time, waiting reasons and recent progress.

Distinguish actual managed AI executions from configured roles and independent Codex processes.

Never fabricate live activity, progress or completion estimates.

Use existing telemetry without additional inference calls for polling.

## 10. Acceptance criteria

The owner should be able to answer these questions within five seconds of opening Overview:

1. Are my agents working?
2. What are they working on?
3. If they are not working, why?
4. Do I need to do anything?
5. What should I do next?

The owner should be able to request a website change, approve an implementation plan and find completed features to test without using Terminal.

Where an existing security-sensitive operation still requires Terminal, clearly explain the exact limitation rather than bypassing it.

## 11. Preserve functionality and safeguards

This is a usability redesign, not a new orchestration platform.

Preserve existing data, task history, worktrees, authorization enforcement, independent review, testing, Git integration, usage limits and zero additional spending.

Do not weaken security controls.

Consolidate any necessary fresh activation review with the currently requested backlog authorization work.

Commit and push verified changes.

Provide screenshots of all redesigned primary pages and report the single next action required from the owner.

Do not deliver another long list of routine administrative commands.
