"""Synthetic validator tests, not claimed source/owner acceptance of pending artifacts."""
import copy
import json
import unittest
from _document_contracts import (ROOT, DATA_HASHES, CLOCK_FACTS, digest, public_path, load,
    validate_onboarding, validate_traceability, validate_clock_review,
    validate_source_proposal, validate_release_packet)


def base():
    return {'version': 1, 'developmentDatabaseWrites': False, 'ownerAcceptance': 'PENDING',
            'scientificAcceptanceGranted': False, 'additionalSpendingUsd': 0}


def ref(path):
    return {'path': path, 'sha256': digest(public_path(path))}


def journey(name):
    return {'id': name, 'preconditions': ['Use the guarded disposable test schema and synthetic accounts only.'],
            'steps': [{'route': '/dashboard', 'routeSource': 'src/app/dashboard/page.tsx',
                       'action': 'Open the dashboard with the synthetic authenticated fixture.',
                       'expected': 'The expected navigation and readable actions appear.'},
                      {'route': '/leagues/{leagueId}/draft', 'routeSource': 'src/app/leagues/[id]/draft/page.tsx',
                       'action': 'Open the disposable league draft through its visible navigation.',
                       'expected': 'The persisted fixture draft and source-pending state are shown.'}],
            'edgeCases': ['A missing source remains unknown and no operational record is reset.']}


def onboarding():
    return {**base(), 'baseUrl': 'http://localhost:3101', 'fixtureScope': 'DISPOSABLE_TEST_SCHEMA',
            'behaviorRules': dict.fromkeys(['brandKeepsAuthenticatedSession', 'signOutRequiresExplicitAction', 'unknownDatesRemainPending', 'upcomingAndFollowingDistinct'], True),
            'journeys': [journey(x) for x in ['public_join', 'private_invitation', 'normal_and_historical', 'first_draft', 'authenticated_navigation']],
            'sourceReferences': [ref('src/app/dashboard/page.tsx'), ref('src/app/leagues/[id]/draft/page.tsx')]}


def traceability():
    # Repeated dummy mappings test reference mechanics only, not semantic clause coverage.
    rows = [x for x in load('docs/product/requirements.json')['requirements'] if x.get('kind') == 'SOURCE_CLAUSE']
    test_path = 'tests/unit/auth-validation.test.ts'
    name = 'normalizes email and validates its format'
    lines = public_path(test_path).read_text().splitlines()
    line = next(i + 1 for i, s in enumerate(lines) if name in s)
    result = {**base(), 'requirementsSha256': digest(public_path('docs/product/requirements.json')), 'clauses': []}
    for i, row in enumerate(rows):
        item = {'requirementId': row['id'], 'rationale': 'Synthetic contract fixture does not claim real semantic clause acceptance.',
                'status': 'MAPPED_ASSERTIONS' if i < 5 else 'MISSING_ASSERTION', 'assertions': []}
        if i < 5:
            item['assertions'] = [{**ref(test_path), 'line': line, 'name': name}]
        else:
            item['missingTest'] = 'Synthetic validator fixture intentionally records an explicit missing named assertion.'
        result['clauses'].append(item)
    return result


def clock_review():
    originals = {}
    from _document_contracts import DATA_ROOT, RECONCILIATION, path_in
    with path_in(DATA_ROOT, RECONCILIATION).open() as handle:
        for line in handle:
            r = json.loads(line)
            if r.get('sport') == 'NFL' and r.get('gameId') in CLOCK_FACTS:
                originals[r['gameId']] = r['completion']
    return {**base(), 'sourceDownloads': 0, 'acceptedOriginalsPreserved': True,
            'acceptedCompletionDayCountUnchanged': 3710, 'independentScientificReviewRequired': True,
            'immutableInputs': [{'path': k, 'sha256': v} for k, v in DATA_HASHES.items()],
            'games': [{'gameId': k, 'terminalEvidence': copy.deepcopy(v), 'acceptedOriginal': originals[k],
                       'semantics': {'endClockValueHasExplicitUtcSuffix': True, 'dictionaryAloneProvesPhysicalGameEnd': False,
                                     'officialPhysicalWhistleIndependentlyVerified': False},
                       'proposedAcceptedReplacement': None,
                       'conclusion': 'The retained last-play clock is UTC-formatted; independent physical-whistle semantics remain a separate review.'}
                      for k, v in CLOCK_FACTS.items()]}


def source_proposal():
    value = load('docs/product/historical-source-proposals.json')
    retro = next(x for x in value['proposals'] if x['id'] == 'SRC-RETRO-2023')
    targets = load('reports/historical-acquisition-target-proposals.json')['proposals']
    retro['offlineMaintenanceReview'] = {'externalFetchPerformed': False, 'retrievalPermissionGranted': False,
        'localCompletionDateProvesUtcDay': False, 'nameOnlyCanonicalMatchingAllowed': False,
        'canonicalIdBridgePlan': 'Review an explicit publisher/player-ID bridge with team and season corroboration; names alone are insufficient.',
        'proposedMetadataBudget': {'maxHttpRequests': 10, 'maxBytes': 2621440, 'annualZipDownloadAllowed': False},
        'targetBindings': [{k: x[k] for k in ['id', 'targetFingerprint', 'targetCount']}
                           for x in targets if x['id'] in {'HIST-INVENTORY-2023', 'HIST-PARTICIPATION-2023'}]}
    return value


def release_packet():
    return {**base(), 'baseUrl': 'http://localhost:3101', 'fixtureScope': 'DISPOSABLE_TEST_SCHEMA',
            'releaseAuthorized': False, 'm7Authorized': False,
            'journeys': [journey(x) for x in ['authentication', 'normal_league', 'historical_league', 'role_access', 'draft', 'waivers', 'finance_and_trades', 'corrections', 'mobile_accessibility', 'data_limits']],
            'cleanup': {'useGuardedSchemaDisposal': True, 'developmentResetAllowed': False,
                        'instructions': ['Let the guarded wrapper dispose only its UUID-scoped test schema.']},
            'automatedEvidence': [{**ref('reports/product-verification.json'), 'scope': 'EXISTING_CHECKPOINT_NOT_NEW_MANUAL_ACCEPTANCE'}],
            'signoff': {'decision': 'PENDING', 'actor': None, 'at': None}}


class OfflineContracts(unittest.TestCase):
    def reject(self, validator, value, mutation):
        changed = copy.deepcopy(value)
        mutation(changed)
        with self.assertRaises(AssertionError):
            validator(changed)

    def test_onboarding_routes_session_rules_and_fixture_boundaries(self):
        v = onboarding(); self.assertTrue(validate_onboarding(v))
        self.reject(validate_onboarding, v, lambda x: x.update(developmentDatabaseWrites=True))
        self.reject(validate_onboarding, v, lambda x: x['journeys'][0]['steps'][0].update(route='/does-not-exist'))
        self.reject(validate_onboarding, v, lambda x: x['behaviorRules'].update(brandKeepsAuthenticatedSession=False))
        self.reject(validate_onboarding, v, lambda x: x['sourceReferences'][0].update(sha256='0'*64))

    def test_traceability_requires_every_clause_named_real_assertions_and_hashes(self):
        v = traceability(); self.assertTrue(validate_traceability(v))
        self.reject(validate_traceability, v, lambda x: x['clauses'].pop())
        self.reject(validate_traceability, v, lambda x: x['clauses'][0]['assertions'][0].update(line=1))
        self.reject(validate_traceability, v, lambda x: x['clauses'][0]['assertions'][0].update(name='invented test name'))
        self.reject(validate_traceability, v, lambda x: x['clauses'][0]['assertions'][0].update(sha256='0'*64))
        self.reject(validate_traceability, v, lambda x: x.update(scientificAcceptanceGranted=True))

    def test_retained_clock_values_preserve_accepted_records_without_utc_inference(self):
        v = clock_review(); self.assertTrue(validate_clock_review(v))
        self.reject(validate_clock_review, v, lambda x: x['games'][0]['terminalEvidence'].update(endClockTime='23:44:21'))
        self.reject(validate_clock_review, v, lambda x: x['games'][0]['semantics'].update(officialPhysicalWhistleIndependentlyVerified=True))
        self.reject(validate_clock_review, v, lambda x: x.update(acceptedCompletionDayCountUnchanged=3712))
        self.reject(validate_clock_review, v, lambda x: x['games'][0].update(proposedAcceptedReplacement={'completionUtcDay':'2023-09-18'}))

    def test_source_plan_preserves_rights_targets_and_network_gate(self):
        v = source_proposal(); self.assertTrue(validate_source_proposal(v))
        retro = lambda x: next(p for p in x['proposals'] if p['id'] == 'SRC-RETRO-2023')
        self.reject(validate_source_proposal, v, lambda x: retro(x)['offlineMaintenanceReview'].update(retrievalPermissionGranted=True))
        self.reject(validate_source_proposal, v, lambda x: retro(x)['offlineMaintenanceReview']['targetBindings'][0].update(targetFingerprint='0'*64))
        self.reject(validate_source_proposal, v, lambda x: retro(x)['rights'].update(license='CC BY 4.0'))
        self.reject(validate_source_proposal, v, lambda x: retro(x)['offlineMaintenanceReview'].update(localCompletionDateProvesUtcDay=True))

    def test_release_packet_cannot_invent_signoff_release_or_real_data_writes(self):
        v = release_packet(); self.assertTrue(validate_release_packet(v))
        self.reject(validate_release_packet, v, lambda x: x['signoff'].update(decision='PASS'))
        self.reject(validate_release_packet, v, lambda x: x.update(releaseAuthorized=True))
        self.reject(validate_release_packet, v, lambda x: x['cleanup'].update(developmentResetAllowed=True))
        self.reject(validate_release_packet, v, lambda x: x['automatedEvidence'][0].update(scope='NEW_OWNER_ACCEPTANCE'))
        self.reject(validate_release_packet, v, lambda x: x['journeys'].pop())


if __name__ == '__main__':
    unittest.main()
