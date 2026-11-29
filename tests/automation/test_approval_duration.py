"""Duration predicates preserve exact authorization and legacy expiry."""
import copy
import datetime as dt
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/automation'))
from approval_duration import approval_current
from engine import approval_valid, authorize

AT = dt.datetime(2026, 11, 28, 12, tzinfo=dt.timezone.utc)


def approved(**changes):
    return {
        'id': 'EXACT-1', 'status': 'approved', 'scope': ['enable_unattended'],
        'target_fingerprint': 'a' * 64, 'task_fingerprint': 'b' * 64,
        'expires_at': (AT + dt.timedelta(hours=1)).isoformat(),
        'decision': {'actor_kind': 'human', 'actor': 'project_owner',
                     'recorded_at': (AT - dt.timedelta(hours=1)).isoformat()},
        **changes,
    }


class ApprovalDurationTests(unittest.TestCase):
    def test_legacy_expiry_is_preserved_and_never_migrated(self):
        a = approved(); before = copy.deepcopy(a)
        self.assertTrue(approval_current(a, AT))
        self.assertFalse(approval_current(a, AT + dt.timedelta(hours=1)))
        self.assertEqual(a, before)
        for expiry in (None, '', 'invalid', '2026-11-28T14:00:00'):
            self.assertFalse(approval_current(approved(expires_at=expiry), AT))

    def test_explicit_temporary_requires_future_expiry(self):
        self.assertTrue(approval_current(approved(duration='temporary'), AT))
        for expiry in (None, AT.isoformat(), (AT - dt.timedelta(seconds=1)).isoformat()):
            self.assertFalse(approval_current(approved(duration='temporary', expires_at=expiry), AT))

    def test_persistent_task_and_product_have_no_time_limit(self):
        for duration in ('until_revoked', 'task', 'product'):
            with self.subTest(duration=duration):
                a = approved(duration=duration, expires_at=None)
                self.assertTrue(approval_current(a, AT + dt.timedelta(days=365)))
                for status in ('revoked', 'completed', 'superseded', 'rejected', 'expired', 'pending', 'withdrawn'):
                    self.assertFalse(approval_current({**a, 'status': status}, AT))
                self.assertFalse(approval_current({**a, 'revoked_at': AT.isoformat()}, AT))

    def test_conflicting_explicit_persistent_expiry_fails_closed(self):
        for duration in ('until_revoked', 'one_time', 'task', 'product'):
            self.assertFalse(approval_current(approved(duration=duration), AT))

    def test_one_time_bound_execution_remains_current_until_consumed(self):
        a = approved(duration='one_time', expires_at=None, one_time_run_id=None)
        self.assertTrue(approval_current(a, AT))
        a['one_time_run_id'] = 'RUN-1'
        self.assertTrue(approval_current(a, AT))
        a['consumed_at'] = AT.isoformat()
        self.assertFalse(approval_current(a, AT))
        a['consumed_at'] = None; a['status'] = 'completed'
        self.assertFalse(approval_current(a, AT))
        for bound in ('', ' ', False, 42, []):
            self.assertFalse(approval_current(approved(duration='one_time', expires_at=None, one_time_run_id=bound), AT))

    def test_unknown_or_null_explicit_duration_never_becomes_legacy(self):
        for duration in (None, '', 'forever', [], {}):
            self.assertFalse(approval_current(approved(duration=duration), AT))

    def test_human_identity_and_valid_recorded_time_always_required(self):
        a = approved(duration='until_revoked', expires_at=None)
        for decision in (None, {}, {'actor_kind': 'agent', 'actor': 'project_owner', 'recorded_at': AT.isoformat()},
                         {'actor_kind': 'human', 'actor': 'other', 'recorded_at': AT.isoformat()},
                         {**a['decision'], 'recorded_at': 'invalid'},
                         {**a['decision'], 'recorded_at': '2026-11-28T12:00:00'},
                         {**a['decision'], 'recorded_at': (AT + dt.timedelta(seconds=1)).isoformat()}):
            self.assertFalse(approval_current({**a, 'decision': decision}, AT))
        self.assertFalse(approval_current(a, AT.replace(tzinfo=None)))

    def test_engine_still_requires_exact_task_target_and_scope(self):
        a = approved(duration='until_revoked', expires_at=None)
        scope = {'approval_id': a['id'], 'target_fingerprint': a['target_fingerprint']}
        records = {'approvals': [a]}
        self.assertTrue(approval_valid(scope, a['task_fingerprint'], ['enable_unattended'], records, AT))
        self.assertFalse(approval_valid(scope, 'c' * 64, ['enable_unattended'], records, AT))
        self.assertFalse(approval_valid({**scope, 'target_fingerprint': 'd' * 64}, a['task_fingerprint'], ['enable_unattended'], records, AT))
        self.assertFalse(approval_valid(scope, a['task_fingerprint'], ['database_write'], records, AT))
        a['status'] = 'revoked'
        self.assertFalse(approval_valid(scope, a['task_fingerprint'], ['enable_unattended'], records, AT))

    def test_database_executor_remains_unavailable(self):
        self.assertEqual(authorize({'authorization_scope': {'actions': ['database_write']}}, {'approvals': [approved(duration='until_revoked', expires_at=None)]}), ('blocked', 'NO_DATABASE_EXECUTOR'))

    def test_schema_exposes_durations_without_requiring_legacy_migration(self):
        path = Path(__file__).resolve().parents[2] / 'scripts/automation/approval_queue.schema.json'
        schema = json.loads(path.read_text())['$defs']['approval']
        self.assertNotIn('duration', schema['required'])
        self.assertEqual(set(schema['properties']['duration']['enum']), {'until_revoked', 'one_time', 'temporary', 'task', 'product'})
        self.assertTrue({'revoked', 'completed', 'superseded'}.issubset(schema['properties']['status']['enum']))


if __name__ == '__main__':
    unittest.main()
