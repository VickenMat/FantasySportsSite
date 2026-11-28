"""Isolated context/lifecycle fixtures. No model or managed service calls."""
import copy
import datetime as dt
import hashlib
import json
from pathlib import Path
import plistlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/automation'))
# Import the module, not its TestCase class: discovery must not run its tests twice.
import test_development as fixtures
import context_package
from engine import Engine, SafetyError, atomic_json, fingerprint, now, stamp, task_fingerprint
from development import Interrupted
import control_center_v2 as inspections


class V2ContextLifecycleTests(unittest.TestCase):
    setUp = fixtures.DevelopmentTests.setUp
    tearDown = fixtures.DevelopmentTests.tearDown
    git = fixtures.DevelopmentTests.git
    task = fixtures.DevelopmentTests.task
    set_tasks = fixtures.DevelopmentTests.set_tasks

    def instructions(self):
        return [{'path': 'AGENTS.md', 'instructions': 'Full project boundaries Ω\n' * 8000},
                {'path': 'examples/AGENTS.md', 'instructions': 'Narrow instructions must remain complete.'}]

    def package(self, task=None, phase='implementation', run='context-fixture', findings=None):
        return context_package.prepare(self.dev, task or self.task('A'), self.root,
                                       phase, run, self.instructions(), findings or [])

    def lifecycle(self, **changes):
        state = self.dev.state()
        state['tasks']['A'] = {'status': 'running', 'development_workflow': True, 'attempt_count': 1}
        self.dev.save(state)
        value = {'ownerPause': True, 'drain': True, 'deadline': stamp(now() + dt.timedelta(seconds=60)),
                 'previousMode': 'assisted', **changes}
        atomic_json(self.dev.runtime / 'workspace/lifecycle.json', value)
        atomic_json(self.dev.control_path, {'version': 1, 'mode': 'paused'})
        return value

    def test_context_keeps_full_instructions_exact_authority_and_deduplicated_source_hashes(self):
        source = self.root / 'examples/A.py'; source.parent.mkdir(); source.write_text('assert 2 + 2 == 4\n')
        task = self.task('A'); task['description'] = 'Implement exact harmless fixture, without changing authority.'
        value, record = self.package(task)
        self.assertEqual(value['applicable_project_instructions'], self.instructions())
        self.assertEqual(record['instructionBytes'], sum(len(x['instructions'].encode()) for x in self.instructions()))
        self.assertGreater(record['instructionBytes'], 128 * 1024)
        self.assertEqual(value['authorization_boundaries'], context_package.BOUNDARIES)
        for boundary in ['56 V9', 'D1–D6', '$0', 'V10', 'M7', 'credentials', 'independent review']:
            self.assertIn(boundary, value['authorization_boundaries'])
        self.assertEqual(value['taskFingerprint'], task_fingerprint(task))
        self.assertEqual(record['contextFingerprint'], fingerprint(value))
        self.assertEqual(len(value['relevant_sources']), 1)  # output/check same path
        self.assertEqual(value['relevant_sources'][0]['sha256'], hashlib.sha256(source.read_bytes()).hexdigest())
        saved = json.loads((self.dev.runtime / 'context-packages/context-fixture.json').read_text())
        self.assertEqual(saved, record)
        self.assertNotIn('content', saved['sourceFiles'][0])
        self.assertEqual(value['permitted_outputs'], task['development']['writable_paths'])
        self.assertFalse(record['unchangedReviewReused'])

    def test_context_omits_unrelated_memory_and_preserves_large_source_fingerprint_without_embedding(self):
        unrelated = self.root / 'PROJECT_STATUS.md'; unrelated.write_text('UNRELATED_PRIVATE_CONTEXT_SENTINEL')
        source = self.root / 'examples/A.py'; source.parent.mkdir(); body = b'x' * (200 * 1024); source.write_bytes(body)
        # Large-file hashing must stream rather than materialize the archive.
        with mock.patch.object(Path, 'read_bytes', side_effect=AssertionError('Unbounded source read')):
            value, record = self.package()
        item = value['relevant_sources'][0]
        self.assertIsNone(item['content']); self.assertEqual(item['sha256'], hashlib.sha256(body).hexdigest())
        self.assertEqual(item['bytes'], len(body)); self.assertFalse(record['sourceFiles'][0]['embedded'])
        self.assertNotIn('UNRELATED_PRIVATE_CONTEXT_SENTINEL', json.dumps(value))
        again, second = self.package(run='same-context-again')
        self.assertEqual(record['contextFingerprint'], second['contextFingerprint'])
        source.write_bytes(body + b'changed')
        _, changed = self.package(run='changed-context')
        self.assertNotEqual(record['contextFingerprint'], changed['contextFingerprint'])
        self.assertIn('omission never grants authority', again['scope_note'])

    def test_review_preserves_prior_findings_full_instructions_and_separate_reviewer_role(self):
        findings = ['Keep boundary exact', 'Preserve uncertainty']
        value, record = self.package(phase='review', findings=findings)
        self.assertEqual(value['role'], 'independent_reviewer')
        self.assertEqual(value['previous_findings'], findings)
        self.assertEqual(value['applicable_project_instructions'], self.instructions())
        self.assertEqual(record['phase'], 'review')
        self.assertEqual(findings, ['Keep boundary exact', 'Preserve uncertainty'])
        self.assertFalse(record['unchangedReviewReused'])

    def test_m6_context_includes_only_relevant_methodology_evidence(self):
        task = self.task('A', milestone='M6.1')
        source = self.root / 'docs/M6_APPROVED_METHODOLOGY.md'; source.parent.mkdir(exist_ok=True)
        source.write_text('Frozen approved D1–D6; unknown evidence remains unknown.')
        value, _ = self.package(task)
        self.assertEqual([x['path'] for x in value['relevant_sources']], ['docs/M6_APPROVED_METHODOLOGY.md'])
        self.assertEqual(value['read_only_dataset_manifest'], task['development']['datasets'])

    def test_context_symlink_escape_is_rejected(self):
        target = self.root.parent / 'outside.py'; target.write_text('outside fixture')
        source = self.root / 'examples/A.py'; source.parent.mkdir(); source.symlink_to(target)
        with self.assertRaises(SafetyError): self.package()

    def test_only_current_running_development_task_may_drain_before_deadline(self):
        self.lifecycle()
        self.dev.guard(self.task('A'))
        with self.assertRaises(Interrupted): self.dev.guard()  # admission, not ongoing phase
        state = self.dev.state(); state['tasks']['A']['status'] = 'ready'; self.dev.save(state)
        with self.assertRaises(Interrupted): self.dev.guard(self.task('A'))
        self.assertEqual(self.dev.state()['executions'], [])

    def test_drain_cannot_admit_another_task_or_legacy_running_row(self):
        a, b = self.task('A'), self.task('B'); self.set_tasks([a, b]); self.lifecycle()
        with self.assertRaises(Interrupted): self.dev.guard(b)
        state = self.dev.state(); state['tasks']['A']['development_workflow'] = False; self.dev.save(state)
        with self.assertRaises(Interrupted): self.dev.guard(a)

    def test_drain_deadline_is_exclusive_and_emergency_pause_fail_closed(self):
        instant = now(); self.lifecycle(deadline=stamp(instant))
        with mock.patch('development.now', return_value=instant), self.assertRaises(Interrupted):
            self.dev.guard(self.task('A'))
        self.lifecycle()
        for mode in ['emergency_stop', 'approval_required', 'assisted']:
            atomic_json(self.dev.control_path, {'version': 1, 'mode': mode})
            with self.subTest(mode=mode), self.assertRaises(Interrupted): self.dev.guard(self.task('A'))

    def test_explicit_owner_pause_survives_raw_control_resume(self):
        self.lifecycle(drain=False)
        with self.assertRaises(SafetyError):
            self.dev.resume()
        self.assertEqual(self.dev.control()['mode'], 'paused')
        with self.assertRaises(Interrupted): self.dev.guard(self.task('A'))
        self.assertTrue(json.loads((self.dev.runtime / 'workspace/lifecycle.json').read_text())['ownerPause'])
        self.assertEqual(self.dev.state()['executions'], [])

    def test_legacy_engine_cycle_cannot_claim_through_persisted_owner_pause(self):
        task = self.task('A', execution_kind='read_only_review', assigned_role='independent_reviewer')
        task['authorization_scope']['actions'] = ['read_files', 'review_code']; task.pop('development')
        self.set_tasks([task]); self.git('add', '.'); self.git('commit', '-qm', 'legacy read-only fixture')
        atomic_json(self.dev.runtime / 'workspace/lifecycle.json', {'ownerPause': True, 'drain': False})
        atomic_json(self.dev.control_path, {'version': 1, 'mode': 'assisted'})
        called = []
        engine = Engine(self.root)
        result = engine.cycle(execute=True, executor=lambda *args: called.append(args))
        self.assertTrue(result['blocked']); self.assertEqual(result['executed'], 0)
        self.assertEqual(called, []); self.assertEqual(engine.state()['executions'], [])
        self.assertNotIn('A', engine.state()['tasks'])

    def approval_fixture(self):
        cfg = copy.deepcopy(inspections.CONFIGURATION)
        source = {'scripts/automation/engine.py': 'a' * 64}
        plist = {'Label': 'fixture-only-not-installed', 'ProgramArguments': ['/fixture/fixed-command']}
        payload = plistlib.dumps(plist, sort_keys=True)
        schedule = {'path': '.automation/launchd/' + cfg['scheduler_label'] + '.plist', 'sha256': hashlib.sha256(payload).hexdigest()}
        manifest = {'version': 1, 'kind': 'AUTONOMOUS_DEVELOPMENT_PROPOSAL', 'configuration': cfg,
                    'files': source, 'queue_authorizations': [], 'rendered_scheduler': schedule}
        atomic_json(self.root / inspections.MANIFEST, manifest)
        output = self.root / schedule['path']; output.parent.mkdir(parents=True, exist_ok=True); output.write_bytes(payload)
        target = fingerprint(manifest); task = self.task('A')
        task['authorization_scope'] = {**task['authorization_scope'], 'target_fingerprint': target,
                                       'approval_id': inspections.APPROVAL_ID}
        approval = {'id': inspections.APPROVAL_ID, 'status': 'pending', 'target_fingerprint': target,
                    'task_fingerprint': task_fingerprint(task), 'expires_at': stamp(now() + dt.timedelta(hours=1))}
        return source, plist, task, approval

    def test_approval_inspection_distinguishes_exact_current_from_changed_source(self):
        sources, plist, task, approval = self.approval_fixture()
        with mock.patch.object(inspections, '_sources', return_value=sources), mock.patch.object(inspections, '_queue_authorizations', return_value=[]), mock.patch.object(inspections, '_plist', return_value=plist), mock.patch.object(inspections, '_task', return_value=task):
            value = inspections.approval_details(self.dev, approval)
            self.assertFalse(value['stale']); self.assertFalse(value['expired']); self.assertFalse(value['schedulerChanged'])
            self.assertFalse(value['ordinaryApplicationCodeBound']); self.assertEqual(value['sourceFiles'], [])
        changed = {'scripts/automation/engine.py': 'b' * 64}
        with mock.patch.object(inspections, '_sources', return_value=changed), mock.patch.object(inspections, '_queue_authorizations', return_value=[]), mock.patch.object(inspections, '_plist', return_value=plist), mock.patch.object(inspections, '_task', return_value=task):
            value = inspections.approval_details(self.dev, approval)
            self.assertTrue(value['stale']); self.assertEqual(value['sourceFiles'], [{'path': 'scripts/automation/engine.py', 'previous': 'a' * 64, 'current': 'b' * 64}])
            self.assertIsNone(value['permissionsIncreased'])  # hashes do not prove privilege direction

    def test_expired_and_superseded_approvals_stay_separate_from_source_changes(self):
        sources, plist, task, approval = self.approval_fixture()
        approval.update(status='withdrawn', expires_at=stamp(now() - dt.timedelta(seconds=1)))
        with mock.patch.object(inspections, '_sources', return_value=sources), mock.patch.object(inspections, '_queue_authorizations', return_value=[]), mock.patch.object(inspections, '_plist', return_value=plist), mock.patch.object(inspections, '_task', return_value=task):
            value = inspections.approval_details(self.dev, approval)
            self.assertFalse(value['stale']); self.assertTrue(value['expired']); self.assertTrue(value['superseded'])
            self.assertEqual(value['sourceFiles'], [])


if __name__ == '__main__': unittest.main()
