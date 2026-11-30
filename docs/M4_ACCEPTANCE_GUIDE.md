# M4 acceptance guide

Use the permanent workspace `~/Developer/FantasySportsSite`. Existing development records must not be reset or reseeded. All 26 approved development migrations are applied; there is no pending deployment or backfill approval.

## Start the local website

```sh
cd ~/Developer/FantasySportsSite
npm run dev:all
```

Open <http://localhost:3000>. One supervisor starts Webpack, the draft timer and minute gameplay processing. Stop its terminal with Ctrl+C before starting another supervisor. The existing Docker Compose project and PostgreSQL volume remain in use. Production compilation is `npm run build`; `npm run start` runs that build without installing a production worker scheduler.

## Development smoke checks

1. Register a new account. Click the Fantasy Evolution brand to return to the public landing page; Dashboard and Account remain available and the session persists. Sign out only through the explicit action.
2. Create a two-franchise NFL redraft H2H league, select Upcoming or Following and review the actual sport labels. League creation and Waivers must load without a runtime exception. Larger and odd capacities are covered by PostgreSQL regression.
3. Copy a private invitation from Overview, or use Public visibility and join from a second account. Confirm both members see the same draft schedule.
4. Open Draft. Save snake or auction configuration, order, UTC instant, displayed timezone, rounds and timer. Salary dynasty requires explicit salary policy and an auction. Review the saved configuration from both accounts.
5. The room opens exactly one hour before the scheduled instant. Search/filter players and prepare queues; actual selection and auction actions remain disabled until server activation. Random order persists; custom order includes every participant once.
6. Review Waivers with All, Free Agents, Waivers and Rostered filters, position/search and available points. Rostered players cannot be acquired. Unknown scores remain N/A rather than zero. My Team, Draft and Waivers share canonical identities and the selected sport season.
7. After the draft is complete, review immutable selections on Draft Board and Draft Results. Review current ownership on My Team. Later renames and trades cannot rewrite captured labels/prices. Legacy selections without name evidence identify the original franchise ID and explain the missing historical label.
8. Use Trades for revisioned player/pick/FAAB/cap/cut proposals. Every participant accepts identical terms. Check the saved review interval, deadline guards, veto, execution and history. Salary follows transferred players; cap/FAAB is conserved.
9. Commissioner controls are in Settings, Matchups and paused Draft rooms. Read their exact guards. Offseason removal archives history and requires every included sport offseason, completed championships and resolved assets/obligations. Reversible draft corrections preserve original snapshots; score corrections preserve V9 sources and use compensating adjustments.

Current development data lacks independently verified future boundaries, official rookie/availability evidence and score publication/completion instants. A normal draft or lifecycle action may therefore remain explicitly pending. The testing shortcut does not bypass these requirements. Do not fabricate development evidence to finish a manual scenario. At the November 29 checkpoint, the original League1 roster violation could cause a health 503 while workers remained healthy. See the disposable walkthrough for the later recreation and pending replay.

## Disposable two-manager onboarding

Use <http://localhost:3101> for a separately authorized owner walkthrough. Before opening the site, have the acceptance operator provide an isolated application and gameplay workers backed by a fresh disposable test schema. Use synthetic fixture data with the roster, player and calendar prerequisites below. Keep the two manager sessions separate. Replace `{leagueId}` with the league created or supplied for that run and open the invitation from the copied URL.

Run the normal redraft and traditional dynasty journeys through both sport tabs. Repeat downstream checks for a prepared historical fixture where available. Report which modes and sports were actually observed. The [structured checklist](product/onboarding-checklist.json) tracks this offline documentation phase. Manual owner acceptance remains pending. Scientific cohort acceptance follows its separate evidence gates.

### Account and navigation

Use two fresh disposable managers in separate browser contexts.

1. `/` On the public landing page choose Register. Signed-out navigation shows Register and Sign in.
2. `/sign-up` Fill Name, Email and Password and choose Create account in each context. Both managers reach their own dashboards.
3. `/dashboard` Click the Fantasy Evolution brand and choose Dashboard on the landing page. Dashboard and Account remain visible and the session persists.
4. `/account` Open Account and check Your profile. The signed-in manager sees their own profile.

Keep passwords and session details out of evidence.

### Public league

Leave the second franchise vacant and use a unique league name.

1. `/leagues/new` Enter a unique League name. Under Included sports deselect MLB and NHL, leaving NFL and NBA selected. Set Teams to 2, Format to Redraft, Competition to Head-to-head and Visibility to Public · discoverable and open. Choose Create league. Overview shows the new league and the selected sports.
2. `/leagues/discover` As the second manager, choose Discover and click Join league beside the unique league name. Both accounts see the two franchises on Overview.

A full league offers no additional public seat.

### Private invitation

Use a separate league with two registered managers.

1. `/leagues/new` Enter a unique League name. Under Included sports deselect MLB and NHL, leaving NFL and NBA selected. Set Teams to 2, Format to Dynasty, Competition to Head-to-head and Visibility to Private · invitation only. Choose Create league. The private league opens on Overview.
2. `/leagues/{leagueId}` In Invite managers leave Email (optional) blank and choose Create secure link, then Copy Invite Link. The Invitation URL is available for the second context.
3. `/join/{inviteToken}` Open the copied link in the signed-in second context and choose Join league. Both managers see two franchises on Overview.

Links expire in seven days and can be accepted once. Keep the URL and token out of evidence.

### Normal seasons and historical replay

Use separate normal leagues for each offset. For replay use a prepared disposable historical league with an explicit year, two memberships and sport-specific fixture pools for the format under review.

1. `/leagues/new` Compare Upcoming and Following in Season and record the labels of the included sports. Create separate normal leagues to check both offsets. Each sport retains its selected season. Unknown dates remain schedule pending.
2. `/leagues/{leagueId}` Open the prepared historical league from the fixture manager’s Dashboard. Overview opens the historical fixture.
3. `/leagues/{leagueId}/team?sport=NFL` Check the My Team sport tabs and season and data status for each fixture sport. The season matches the fixture and data status identifies historical replay.

Create league submits normal mode. Upcoming and Following are normal season offsets. Leave replay pending if the disposable fixture is unavailable.

### First draft

Use two participating franchises, compliant rosters, eligible player pools and supported season windows. Use separate sport-specific snake drafts in redraft and traditional dynasty.

1. `/leagues/{leagueId}/draft?sport=NFL` As commissioner set Draft type to Snake, choose the date, time, timezone, order, rounds and timer, and select Save Draft Schedule. Both accounts see the same schedule and initial order. Custom order includes each participant once.
2. `/leagues/{leagueId}/draft?sport=NFL` In the hour before the scheduled instant, open Player Pool and choose Queue for a player. After activation each manager selects Draft on their turn. Both managers complete every round before opening Draft Results. Queues stay private. Picks require activation and turn. Once the draft is complete, Draft Results is available and both Draft Board and Draft Results show the completed picks.
3. `/leagues/{leagueId}/draft?sport=NBA` Switch to NBA and repeat with its own schedule and draft. NBA selections are separate and the NFL season and board persist.

Start Draft Now (testing), when exposed, bypasses only waiting. Record blockers and leave dependent steps pending. Before League1 recreation, the NBA draft at pick 11 exposed a legacy NFL bench at 14 of 5 slots. Capture the responsible sport if a similar blocker appears. The direct NBA replay after recreation remains unobserved.

### Lineup and waivers

Use a completed fixture draft, an unlocked player with supported eligibility and a legal destination. Provide an unowned waiver-held candidate, open space or an eligible conditional cut, and sufficient FAAB when applicable.

1. `/leagues/{leagueId}/team?sport=NFL` On My Team click the player’s current position button and choose a highlighted legal destination. The move persists after refresh and the other sport roster is unaffected.
2. `/leagues/{leagueId}/waivers?sport=NFL` Use Acquisition status and search to find the candidate. Expand the player, choose Claim, enter Bid if prompted and select Submit. My Team shows the claim preview and Conditional cut. Rostered players offer no claim, and unknown points show N/A.
3. `/leagues/{leagueId}/team?sport=NFL` Choose a legal Conditional cut if required or No cut when offered, then select Submit Claim. The claim is submitted for the selected sport. The cut depends on successful acquisition.
4. `/leagues/{leagueId}/waivers?sport=NFL` In My claims verify the pending claim and choose Cancel claim before it comes due. Repeat lineup and claim checks in the other sport. The claim leaves pending status and any reserved FAAB is released.

Locked players cannot move. Unknown eligibility or completion evidence retains its gate. Standard claims cover redraft and traditional dynasty. Salary dynasty uses auction nomination and has its own journey.

### Sign out

Finish the walkthrough before ending both disposable sessions.

1. `/account` Choose Sign out in each context. The public landing page again offers Register and Sign in. A sign-out error offers a retry.
2. `/sign-in` Revisit Account while signed out, then use Sign in if resuming. Account requires authentication. Signing back in restores Dashboard and Account.

Returning to the landing page using the brand preserves the session.

Record the build, disposable fixture identifier, sport and mode, expected and observed results, and any exact blocker. Keep invitation URLs, credentials and session material out of screenshots and notes. After sign-out, have the acceptance operator stop the isolated stack and use guarded disposal of its test schema.

The [legacy roster diagnosis](product/NBA_ROSTER_DIAGNOSIS.md) and [November 30 recreation record](product/FEATURE_FIRST_TRANSITION.md) describe the two League1 checkpoints.

## Complete isolated gameplay acceptance

These commands use a fresh uniquely named schema in the authorized `fantasy_evolution_test` database. They do not write fixture data to development.

```sh
npm run test
npm run test:integration
npm run test:integration -- --sequence.shuffle --sequence.seed=20261129
npm run build
npm run test:e2e
npm run test:e2e:restart
npm run typecheck
npm run lint
npx prisma validate --config prisma7.config.ts
npm audit --audit-level=low
```

The six required journeys are:

| Journey | Browser evidence |
| --- | --- |
| NFL redraft H2H snake | `playable-workflow.spec.ts` REDRAFT; fresh registration/join, completed draft, opponent schedule, revisioned trade, waivers |
| Four-sport traditional dynasty H2H snake | `playable-workflow.spec.ts` DYNASTY; independent drafts, season pointers, trade and waiver persistence |
| Traditional dynasty cumulative auction | `auction-workflows.spec.ts`; fresh accounts, public bids, settlement, FAAB/player trade and conserved balances |
| Salary dynasty auction | `auction-workflows.spec.ts`; fresh accounts, salaries/payroll, salary-following player/cap trade and immutable prices |
| Redraft keeper transition | `keeper-workflow.spec.ts`; isolated league/player fixture, website keeper selection and independent transition, exact next-draft round cost |
| Traditional dynasty rookie and competitive rollover | `rookie-workflow.spec.ts`; isolated authoritative-boundary/placement/rookie fixtures, website competitive assignment/activation, other sport unchanged, scheduled reverse-placement draft and consumed entitlements |

Separate draft-center and correction browser tests cover member-visible UTC schedules, custom order, hour-boundary preparation, queues, worker activation and audited replacement. Integration tests cover persisted random order, universal snake/auction scopes, concurrency, the exact source-backed 24-hour finalization boundary, expiry, conflicts and idempotence. Actual restart acceptance interrupts/restarts both server and workers and verifies persisted sessions, drafts, trades and waivers.

Browser screenshots go to disposable Playwright output directories. The three preexisting user screenshot modifications remain unstaged and preserved. The optional development-writing browser test is intentionally skipped in the normal suite.
