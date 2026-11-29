"""A presentation refresh has a separate exact review, without widening runtime."""
import datetime as dt,json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts/automation'))
import test_maintenance_activation as fixtures
import maintenance_activation as activation
import standing_activation as standing
from engine import SafetyError,atomic_json,read_json,stamp,now
class UsabilityReviewTests(unittest.TestCase):
 def setUp(self):
  self.f=fixtures.MaintenanceReviewTests();self.f.setUp();self.e=self.f.dev;self.f.approve_new();self.old_approvals=self.e.approvals();self.old_manifest=(self.f.fixture.root/activation.MANIFEST).read_bytes();self.before=self.e.state()
  path=self.f.fixture.root/'docs/product/CONTROL_CENTER_USABILITY_SPEC.md';path.parent.mkdir(parents=True,exist_ok=True);path.write_text('Explicit owner request for clearer navigation and interface; no new runtime privileges.')
 def tearDown(self):self.f.tearDown()
 def prepare(self):return activation.prepare(self.e,approval_id=activation.USABILITY_APPROVAL_ID)
 def approve(self,extend=False):
  p=self.prepare();a=self.e.approvals();old=next(x for x in a['approvals'] if x['id']==activation.APPROVAL_ID);r=next(x for x in a['approvals'] if x['id']==activation.USABILITY_APPROVAL_ID);r.update(status='approved',expires_at=stamp(now()+dt.timedelta(days=2)) if extend else old['expires_at'],decision={'actor_kind':'human','actor':'project_owner','recorded_at':stamp()});atomic_json(self.e.approval_path,a);return p
 def test_preserves_previous_records_constants_and_manifest(self):
  self.prepare();self.assertEqual(activation.APPROVAL_ID,'DEV-MAINTENANCE-001');self.assertEqual((self.f.fixture.root/activation.MANIFEST).read_bytes(),self.old_manifest);self.assertTrue(all(x in self.e.approvals()['approvals'] for x in self.old_approvals['approvals']));self.assertEqual(self.e.state(),self.before)
 def test_previous_maintenance_approval_does_not_approve_new_interface(self):
  self.prepare()
  with self.assertRaises(SafetyError):activation.activate(self.e,approval_id=activation.USABILITY_APPROVAL_ID)
 def test_exact_new_approval_arms_without_resuming_or_resetting(self):
  self.approve();activation.activate(self.e,approval_id=activation.USABILITY_APPROVAL_ID);self.assertEqual(standing.verify_armed(self.e)['approval_id'],activation.USABILITY_APPROVAL_ID);self.assertEqual(self.e.control()['mode'],'paused');self.assertEqual(self.e.state(),self.before)
 def test_cannot_extend_existing_expiry(self):
  self.approve(extend=True)
  with self.assertRaises(SafetyError):activation.activate(self.e,approval_id=activation.USABILITY_APPROVAL_ID)
 def test_changed_request_fails_closed_without_replacing_approval(self):
  self.approve();(self.f.fixture.root/'docs/product/CONTROL_CENTER_USABILITY_SPEC.md').write_text('Changed request')
  with self.assertRaises(SafetyError):activation.plan(self.e,approval_id=activation.USABILITY_APPROVAL_ID)
  with self.assertRaises(SafetyError):self.prepare()
 def test_unknown_profiles_cannot_choose_arbitrary_ids_or_paths(self):
  with self.assertRaises(SafetyError):activation.prepare(self.e,approval_id='../../unreviewed')

 def test_changed_maintenance_grant_cannot_be_disguised_as_ui_refresh(self):
  q=self.e.queue();t=next(t for t in q['tasks'] if t.get('development'));t['development']['writable_paths'].append('new-scope.ts');atomic_json(self.e.queue_path,q)
  with self.assertRaises(SafetyError):self.prepare()
 def test_changed_maintenance_manifest_cannot_replace_approved_target(self):
  p=self.f.fixture.root/activation.MANIFEST;m=read_json(p);m['configuration']['max_tasks']=999;atomic_json(p,m)
  with self.assertRaises(SafetyError):self.prepare()
