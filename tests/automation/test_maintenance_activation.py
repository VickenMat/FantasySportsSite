"""Separate batch identity and unchanged previous approval/capacity invariants."""
import copy,datetime as dt,json
from pathlib import Path
import sys,unittest
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts/automation'))
import test_standing_activation as fixtures
import maintenance_activation as batch
import standing_activation as standing
from engine import SafetyError,atomic_json,read_json,stamp,now,task_fingerprint

class MaintenanceReviewTests(unittest.TestCase):
 def setUp(self):
  self.fixture=fixtures.StandingActivationTests();self.fixture.setUp();self.dev=self.fixture.dev
  self.fixture.approve()
  self.original=copy.deepcopy(self.dev.approvals());self.original_task=copy.deepcopy(standing.task(self.dev));self.old_manifest=(self.fixture.root/standing.MANIFEST).read_bytes();self.original_state=copy.deepcopy(self.dev.state())
  atomic_json(self.fixture.root/'docs/automation/MAINTENANCE_BATCH.json',{'registered':17,'executableOfflinePhases':10,'capabilityHeldItems':7})
 def tearDown(self):self.fixture.tearDown()
 def approve_new(self):
  result=batch.prepare(self.dev);a=self.dev.approvals();entry=next(x for x in a['approvals'] if x['id']==batch.APPROVAL_ID);entry.update(status='approved',expires_at=stamp(now()+dt.timedelta(days=1)),decision={'actor_kind':'human','actor':'project_owner','recorded_at':stamp()});atomic_json(self.dev.approval_path,a);return result
 def test_separate_review_preserves_both_prior_identities_records_manifest_and_counters(self):
  result=batch.prepare(self.dev)
  self.assertEqual(standing.APPROVAL_ID,'DEV-EXPANSION-001');self.assertEqual(standing.TASK_ID,'AUTO-EXPANSION-001');self.assertEqual(standing.task(self.dev),self.original_task)
  self.assertEqual((self.fixture.root/standing.MANIFEST).read_bytes(),self.old_manifest)
  for approval in self.original['approvals']:self.assertIn(approval,self.dev.approvals()['approvals'])
  self.assertEqual(self.dev.state(),self.original_state);self.assertEqual(self.dev.control()['mode'],'paused');self.assertFalse(result['armed']);self.assertFalse((self.dev.runtime/'standing-activation.json').exists())
 def test_previous_approved_scope_cannot_arm_maintenance(self):
  batch.prepare(self.dev)
  with self.assertRaises(SafetyError):batch.activate(self.dev)
 def test_preexisting_expanded_arming_and_installation_are_preserved(self):
  standing.activate(self.dev);old=read_json(self.dev.runtime/'standing-activation.json');installed={'status':'installed','target_fingerprint':old['target_fingerprint']};atomic_json(self.dev.runtime/'standing-installation.json',installed)
  batch.prepare(self.dev);self.assertEqual(read_json(self.dev.runtime/'standing-activation.json'),old);self.assertEqual(read_json(self.dev.runtime/'standing-installation.json'),installed)
  a=self.dev.approvals();entry=next(x for x in a['approvals'] if x['id']==batch.APPROVAL_ID);entry.update(status='approved',expires_at=stamp(now()+dt.timedelta(days=1)),decision={'actor_kind':'human','actor':'project_owner','recorded_at':stamp()});atomic_json(self.dev.approval_path,a)
  batch.activate(self.dev);history=[read_json(p) for p in (self.dev.runtime/'approval-history').glob('armed-*.json')];self.assertTrue(any(x['armed']==old and x['installation']==installed for x in history));self.assertEqual(read_json(self.dev.runtime/'standing-installation.json'),installed)
 def test_maintenance_install_cannot_silently_install_an_older_scope(self):
  with mock.patch.object(standing,'verify_armed',return_value={'approval_id':standing.APPROVAL_ID}),mock.patch.object(standing.previous,'_launchctl') as launch:
   with self.assertRaises(SafetyError):batch.install(self.dev)
   launch.assert_not_called()
 def test_exact_new_approval_separately_arms_but_never_resumes(self):
  result=self.approve_new();batch.activate(self.dev);self.assertEqual(standing.verify_armed(self.dev)['approval_id'],batch.APPROVAL_ID);self.assertEqual(batch.plan(self.dev)['target_fingerprint'],result['target_fingerprint'])
  self.assertEqual(self.dev.control()['mode'],'paused');self.assertEqual(self.dev.state(),self.original_state)
  with self.assertRaises(SafetyError):standing.runtime_guard(self.dev)
 def test_changed_batch_or_grant_fails_closed(self):
  self.approve_new();atomic_json(self.fixture.root/'docs/automation/MAINTENANCE_BATCH.json',{'registered':18})
  with self.assertRaises(SafetyError):batch.activate(self.dev)
 def test_cannot_replace_decided_new_review(self):
  self.approve_new()
  with self.assertRaises(SafetyError):batch.prepare(self.dev)
 def test_expiry_and_agent_boundaries_still_apply(self):
  self.approve_new();a=self.dev.approvals();entry=next(x for x in a['approvals'] if x['id']==batch.APPROVAL_ID);entry['expires_at']=stamp(now()+dt.timedelta(days=8));atomic_json(self.dev.approval_path,a)
  with self.assertRaises(SafetyError):batch.activate(self.dev)
  with mock.patch.dict('os.environ',{'AUTOMATION_AGENT_CONTEXT':'1'}):
   with self.assertRaises(SafetyError):batch.activate(self.dev)
