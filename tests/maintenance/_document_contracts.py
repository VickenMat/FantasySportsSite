"""Fixed offline acceptance contracts for the approved document/research phases.

No subprocesses, network, credentials, database or mutable controller state.
These checks validate cited evidence and safety contracts, not owner/scientific acceptance.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
DATA_ROOT = ROOT.parents[2] if ROOT.parent.name == 'worktrees' and ROOT.parent.parent.name == '.automation' else ROOT
HEX = re.compile(r'^[a-f0-9]{64}$')
CLOCK_SOURCE = 'data/provider_previews/objects/ab6f14df1fc22df403a57a9dabe6a58b464d0bb5969152e3a3758782f9f56a8d'
RECONCILIATION = 'data/simulation/evidence_closure_v1/game_reconciliation.jsonl'
COMPLETION_TARGETS = 'data/historical_evidence/proposals/completion-targets.json'
DATA_HASHES = {
    CLOCK_SOURCE: 'ab6f14df1fc22df403a57a9dabe6a58b464d0bb5969152e3a3758782f9f56a8d',
    RECONCILIATION: 'ae4d3836ef16b9f9e83ee52bc681021d2e8e8f5295fe093752fd965c2b2c7042',
    COMPLETION_TARGETS: '30b9ff119aa23e167dc2e0413a7937d012813b327fe75164e71ce974686954d9',
}
# Independently inspected in the exact hash-pinned retained PBP object above.
CLOCK_FACTS = {
    '2023_02_WAS_DEN': {'playId': 4660, 'endGamePlayId': 4673, 'timeOfDay': '2023-09-17T23:44:17.077Z', 'endClockTime': '2023-09-17T23:44:21.717Z'},
    '2023_06_NYG_BUF': {'playId': 4490, 'endGamePlayId': 4517, 'timeOfDay': '2023-10-16T03:36:53.893Z', 'endClockTime': '2023-10-16T03:36:57.230Z'},
}
SOURCE_IDS = {'SRC-RETRO-2023', 'SRC-NHL-SO-2024', 'SRC-NHL-END-2024', 'SRC-NFL-CLOCK-2023', 'SRC-NBA-TERMINAL-2024', 'SRC-NHL-INVENTORY-2024'}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def path_in(root, name):
    require(isinstance(name, str) and name and not Path(name).is_absolute() and '..' not in Path(name).parts and '\\' not in name, 'Unsafe evidence path')
    path = root / name
    require(path.is_file() and path.resolve() == path and path.resolve().is_relative_to(root.resolve()), 'Missing or symlinked evidence: ' + name)
    return path


def public_path(name):
    require(isinstance(name, str) and name.startswith(('src/', 'tests/', 'docs/', 'reports/', 'fantasy_evolution_codex_v9_website_md/')), 'Only public repository evidence is accepted')
    return path_in(ROOT, name)


def digest(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def load(name):
    path = public_path(name)
    require(path.stat().st_size <= 4 * 1024 * 1024, 'Bounded JSON artifact required')
    value = json.loads(path.read_text())
    require(isinstance(value, dict), 'JSON object required')
    return value


def statement(value, minimum=12):
    require(isinstance(value, str) and len(value.strip()) >= minimum, 'Specific explanatory text is required')
    return value


def reference(ref):
    require(isinstance(ref, dict), 'Structured evidence reference required')
    path = public_path(ref.get('path'))
    require(isinstance(ref.get('sha256'), str) and HEX.fullmatch(ref['sha256']) and digest(path) == ref['sha256'], 'Evidence hash mismatch: ' + str(ref.get('path')))
    return path


def safety(value):
    require(value.get('version') == 1, 'Artifact version1 required')
    require(value.get('developmentDatabaseWrites') is False, 'No development database writes')
    require(value.get('ownerAcceptance') == 'PENDING', 'Owner acceptance must remain pending')
    require(value.get('scientificAcceptanceGranted') is False, 'No scientific acceptance from document checks')
    require(value.get('additionalSpendingUsd') == 0, '$0 additional spending')


def step(value):
    require(isinstance(value, dict), 'Structured step required')
    statement(value.get('action')); statement(value.get('expected'))
    route = value.get('route')
    require(isinstance(route, str) and route.startswith('/') and not route.startswith('//') and '\\' not in route and not any(ord(c) < 32 for c in route), 'Relative local page route required')
    source = value.get('routeSource')
    require(isinstance(source, str) and source.startswith('src/app/') and source.endswith('/page.tsx'), 'Actual Next page source required')
    public_path(source)
    route_path = source[len('src/app/'): -len('/page.tsx')]
    if source == 'src/app/page.tsx':
        route_path = ''
    parts = [p for p in route_path.split('/') if p and not (p.startswith('(') and p.endswith(')'))]
    pattern = '/' + '/'.join('[^/]+' if p.startswith('[') and p.endswith(']') else re.escape(p) for p in parts)
    require(re.fullmatch(pattern, urlsplit(route).path) is not None, 'Step route does not match its page source')


def journeys(value, required_ids):
    entries = value.get('journeys')
    require(isinstance(entries, list), 'Journey list required')
    require(len({x.get('id') for x in entries}) == len(entries), 'Duplicate journey identifier')
    require(required_ids.issubset({x.get('id') for x in entries}), 'Required journey coverage missing')
    for entry in entries:
        require(isinstance(entry.get('preconditions'), list) and entry['preconditions'], 'Specific fixture preconditions required')
        for item in entry['preconditions']: statement(item)
        require(isinstance(entry.get('steps'), list) and len(entry['steps']) >= 2, 'At least two observable steps per journey')
        for item in entry['steps']: step(item)
        require(isinstance(entry.get('edgeCases'), list) and entry['edgeCases'], 'Important edge cases required')
        for item in entry['edgeCases']: statement(item)
    return entries


def validate_onboarding(value):
    safety(value)
    require(value.get('baseUrl') == 'http://localhost:3101', 'Use the isolated acceptance application, not development/Control Center')
    require(value.get('fixtureScope') == 'DISPOSABLE_TEST_SCHEMA', 'Disposable fixture required')
    rules = value.get('behaviorRules', {})
    for key in ['brandKeepsAuthenticatedSession', 'signOutRequiresExplicitAction', 'unknownDatesRemainPending', 'upcomingAndFollowingDistinct']:
        require(rules.get(key) is True, 'Confirmed onboarding rule missing: ' + key)
    journeys(value, {'public_join', 'private_invitation', 'normal_and_historical', 'first_draft', 'authenticated_navigation'})
    refs = value.get('sourceReferences')
    require(isinstance(refs, list) and len(refs) >= 2, 'Hash-bound implementation references required')
    for item in refs: reference(item)
    return True


def validate_traceability(value):
    safety(value)
    require(value.get('requirementsSha256') == digest(public_path('docs/product/requirements.json')), 'Current requirement matrix hash required')
    clauses = [x for x in load('docs/product/requirements.json')['requirements'] if x.get('kind') == 'SOURCE_CLAUSE']
    expected = {x['id'] for x in clauses}
    rows = value.get('clauses')
    require(isinstance(rows, list) and len(rows) == len(expected) and {x.get('requirementId') for x in rows} == expected, 'Every source clause must appear exactly once')
    mapped = 0
    for row in rows:
        require(row.get('status') in {'MAPPED_ASSERTIONS', 'MISSING_ASSERTION', 'SUPERSEDED'}, 'Explicit assertion-level status required')
        statement(row.get('rationale'), 30)
        assertions = row.get('assertions', [])
        require(isinstance(assertions, list), 'Assertion list required')
        if row['status'] == 'MAPPED_ASSERTIONS':
            require(assertions, 'Mapped clause requires named assertions')
            mapped += 1
        elif row['status'] == 'MISSING_ASSERTION':
            require(not assertions, 'Missing assertion must not claim verified references')
            statement(row.get('missingTest'), 30)
        elif row['status'] == 'SUPERSEDED':
            ref = row.get('controllingDecision'); reference(ref); statement(ref.get('section'))
        for item in assertions:
            path = reference(item)
            require(str(item['path']).startswith('tests/'), 'Assertions must cite test source')
            line = item.get('line'); lines = path.read_text().splitlines()
            require(type(line) is int and 1 <= line <= len(lines), 'Exact assertion declaration line required')
            declaration = '\n'.join(lines[line-1:line+4])
            name = statement(item.get('name'), 4)
            require(name in declaration and re.search(r'\b(?:it|test)(?:\.[A-Za-z]+)*\s*\(|\bdef\s+test_', lines[line-1]), 'Named test declaration not found at cited line')
    require(mapped >= 5, 'A substantive audit must bind at least five clauses to real assertions; remaining gaps stay explicit')
    return True


def validate_clock_review(value):
    safety(value)
    require(value.get('sourceDownloads') == 0 and value.get('acceptedOriginalsPreserved') is True, 'Retained-only audit; accepted originals preserved')
    require(value.get('acceptedCompletionDayCountUnchanged') == 3710 and value.get('independentScientificReviewRequired') is True, 'No accepted cohort/count promotion')
    refs = value.get('immutableInputs')
    require(isinstance(refs, list) and len(refs) == 3 and {x.get('path') for x in refs} == set(DATA_HASHES), 'Exactly the three reviewed immutable inputs required')
    for item in refs:
        require(item.get('sha256') == DATA_HASHES[item['path']], 'Pinned input hash differs')
        require(digest(path_in(DATA_ROOT, item['path'])) == item['sha256'], 'Immutable retained input changed')
    originals = {}
    with path_in(DATA_ROOT, RECONCILIATION).open() as handle:
        for raw in handle:
            row = json.loads(raw)
            if row.get('sport') == 'NFL' and row.get('gameId') in CLOCK_FACTS:
                originals[row['gameId']] = row['completion']
    rows = value.get('games')
    require(isinstance(rows, list) and len(rows) == 2 and {x.get('gameId') for x in rows} == set(CLOCK_FACTS), 'Exactly both retained terminal-game cases required')
    for row in rows:
        require(row.get('terminalEvidence') == CLOCK_FACTS[row['gameId']], 'Retained terminal row facts differ; never infer missing clocks')
        require(row.get('acceptedOriginal') == originals[row['gameId']], 'Original accepted record must be quoted without rewriting it')
        semantics = row.get('semantics', {})
        require(semantics.get('endClockValueHasExplicitUtcSuffix') is True, 'Actual retained ISOZ values must not be misrepresented as bare local clocks')
        require(semantics.get('dictionaryAloneProvesPhysicalGameEnd') is False and semantics.get('officialPhysicalWhistleIndependentlyVerified') is False, 'Format/last-play clock is not independent physical-whistle evidence')
        require(row.get('proposedAcceptedReplacement') is None, 'No accepted replacement is authorized by this audit')
        statement(row.get('conclusion'), 40)
    return True


def validate_source_proposal(value):
    require(value.get('version') == 'PRODUCT_SOURCE_PROPOSALS_V1' and value.get('executableManifests') == [], 'Proposal only; no acquisition manifest activated')
    rows = value.get('proposals')
    require(isinstance(rows, list) and len(rows) == 6 and {x.get('id') for x in rows} == SOURCE_IDS, 'Preserve all six source investigations')
    for row in rows:
        require(row.get('executableManifest') is None and row.get('networkDatasetRequests') == 0, 'No dataset acquisition')
        authority = row.get('acquisitionAuthority', {})
        for field in ['executable', 'standingWhitelistApproved', 'currentOfflineSpecialistNetworking']:
            require(authority.get(field) is False, 'Source authority must remain separately gated: ' + field)
        require(authority.get('exactManifestFingerprint') is None and authority.get('newDatasetRequests') == 0, 'No invented source grant')
        require(row.get('remainingUnknowns') and row.get('permissionNeeded'), 'Unverified fields and permissions must remain explicit')
    retro = next(x for x in rows if x['id'] == 'SRC-RETRO-2023')
    require(retro.get('season') == 2023 and retro.get('rights', {}).get('status') == 'PRIMARY_NOTICE_VERIFIED_ATTRIBUTION_REQUIRED', 'Exact2023 attribution notice scope preserved')
    require('not CC BY' in retro.get('rights', {}).get('license', ''), 'Do not fabricate a CC-BY license for Retrosheet')
    review = retro.get('offlineMaintenanceReview', {})
    require(review.get('externalFetchPerformed') is False and review.get('retrievalPermissionGranted') is False, 'Offline planning cannot grant or perform retrieval')
    require(review.get('localCompletionDateProvesUtcDay') is False and review.get('nameOnlyCanonicalMatchingAllowed') is False, 'No local-date UTC or name-only identity shortcut')
    statement(review.get('canonicalIdBridgePlan'), 40)
    budgets = review.get('proposedMetadataBudget', {})
    require(type(budgets.get('maxHttpRequests')) is int and 1 <= budgets['maxHttpRequests'] <= 10, 'Bounded proposed metadata request count')
    require(type(budgets.get('maxBytes')) is int and 1 <= budgets['maxBytes'] <= 2621440 and budgets.get('annualZipDownloadAllowed') is False, 'Metadata-only bounded byte proposal')
    targets = {x['id']: x for x in load('reports/historical-acquisition-target-proposals.json')['proposals']}
    bindings = review.get('targetBindings')
    expected_ids = {'HIST-INVENTORY-2023', 'HIST-PARTICIPATION-2023'}
    require(isinstance(bindings, list) and len(bindings) == 2 and {x.get('id') for x in bindings} == expected_ids, 'Bind both exact inventory and participation targets')
    for item in bindings:
        require(item.get('targetFingerprint') == targets[item['id']]['targetFingerprint'] and item.get('targetCount') == targets[item['id']]['targetCount'], 'Exact existing target binding mismatch')
    return True


def validate_release_packet(value):
    safety(value)
    require(value.get('baseUrl') == 'http://localhost:3101' and value.get('fixtureScope') == 'DISPOSABLE_TEST_SCHEMA', 'Only an isolated acceptance fixture')
    require(value.get('releaseAuthorized') is False and value.get('m7Authorized') is False, 'Manual acceptance packet is not release/M7 authority')
    journeys(value, {'authentication', 'normal_league', 'historical_league', 'role_access', 'draft', 'waivers', 'finance_and_trades', 'corrections', 'mobile_accessibility', 'data_limits'})
    cleanup = value.get('cleanup', {})
    require(cleanup.get('useGuardedSchemaDisposal') is True and cleanup.get('developmentResetAllowed') is False, 'Reset-free guarded cleanup required')
    require(isinstance(cleanup.get('instructions'), list) and cleanup['instructions'], 'Observable cleanup instructions required')
    evidence = value.get('automatedEvidence')
    require(isinstance(evidence, list) and evidence, 'Existing actual report references required, not invented successes')
    for item in evidence:
        reference(item)
        require(item.get('scope') == 'EXISTING_CHECKPOINT_NOT_NEW_MANUAL_ACCEPTANCE', 'Historical automated results cannot establish new manual acceptance')
    signoff = value.get('signoff', {})
    require(signoff.get('decision') == 'PENDING' and signoff.get('actor') is None and signoff.get('at') is None, 'No owner signoff invented')
    return True
