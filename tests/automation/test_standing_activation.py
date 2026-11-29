"""Exact expansion review/activation tests, never real launchd or services."""
import copy
import datetime as dt
import json
from pathlib import Path
import sys
import unittest
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts/automation'))
import test_development as fixtures
from engine import SafetyError,atomic_json,read_json,stamp,now
import standing_activation as standing
import development_activation as old
ROOT=Path(__file__).resolve().parents[2]

class StandingActivationTests(unittest.TestCase):
 setUpBase=fixtures.DevelopmentTests.setUp;tearDown=fixtures.DevelopmentTests.tearDown;git=fixtures.DevelopmentTests.git;task=fixtures.DevelopmentTests.task;set_tasks=fixtures.DevelopmentTests.set_tasks
 def setUp(self):
  self.setUpBase()
  for name in old.CRITICAL:
   p=self.root/name
   if not p.exists():p.parent.mkdir(parents=True,exist_ok=True);p.write_text('Bounded fixture')
  p=self.root/standing.POLICY;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((ROOT/standing.POLICY).read_bytes())
  for name in ['docs/product/PRODUCT_OWNER_CONTINUATION_SPEC.md','reports/historical-acquisition-catalogue.json','reports/historical-acquisition-manifests.json','reports/historical-acquisition-target-proposals.json']:
   p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('[]')
  p=self.root/'src/ingestion/request-budget.ts';p.parent.mkdir(parents=True,exist_ok=True);p.write_text('Fixture request budget')
  atomic_json(self.dev.runtime/'workspace/lifecycle.json',{'ownerPause':True,'drain':False,'previousMode':'development_autonomous'})
  atomic_json(self.dev.control_path,{'version':1,'mode':'paused','reason':'OWNER_PAUSE'})
  self.prior={'id':'DEV-ACTIVATION-001','status':'approved','scope':['enable_unattended','enable_writable_execution'],'target_fingerprint':'a'*64,'task_fingerprint':'b'*64,'expires_at':stamp(now()+dt.timedelta(days=1)),'decision':{'actor_kind':'human','actor':'project_owner','recorded_at':stamp()}}
  atomic_json(self.approvals,{'version':1,'approvals':[self.prior]});atomic_json(self.dev.runtime/'development-activation.json',{'status':'armed','target_fingerprint':'a'*64})
 def prepare(self):return standing.prepare(self.dev)
 def approve(self):
  p=self.prepare();a=self.dev.approvals();entry=next(x for x in a['approvals'] if x['id']==standing.APPROVAL_ID);entry.update(status='approved',expires_at=stamp(now()+dt.timedelta(days=7)),decision={'actor_kind':'human','actor':'project_owner','recorded_at':stamp()});atomic_json(self.approvals,a);return p
 def test_old_approval_history_and_pause_are_preserved(self):
  before=self.dev.control();p=self.prepare();self.assertEqual(self.dev.approvals()['approvals'][0],self.prior);self.assertEqual(self.dev.control(),before);self.assertFalse(p['armed']);self.assertFalse(p['installed']);self.assertFalse((self.dev.runtime/'standing-activation.json').exists());self.assertEqual(read_json(self.dev.runtime/'development-activation.json')['target_fingerprint'],'a'*64)
 def test_old_approval_never_grants_new_sources_or_expansions(self):
  self.prepare()
  for method in [standing.verify_armed,standing.verify_subtasks]:
   with self.assertRaises(SafetyError):method(self.dev)
  with self.assertRaises(SafetyError):standing.verify_acquisition(self.dev,'a'*64)
 def test_exact_human_approval_and_separate_arming_still_leave_owner_paused(self):
  self.approve();result=standing.activate(self.dev);self.assertTrue(result['armed']);self.assertFalse(result['resumed']);self.assertEqual(self.dev.control()['mode'],'paused');self.assertTrue(standing.verify_armed(self.dev));
  with self.assertRaises(SafetyError):standing.verify_subtasks(self.dev)
 def test_security_source_policy_or_parent_drift_invalidates_approval(self):
  self.approve();standing.activate(self.dev);(self.root/'AGENTS.md').write_text('Changed boundary')
  with self.assertRaises(SafetyError):standing.verify_armed(self.dev)
  with self.assertRaises(SafetyError):standing.prepare(self.dev)
 def test_pending_fresh_review_archives_and_never_replaces_approved(self):
  first=self.prepare();(self.root/'AGENTS.md').write_text('Changed fixture');second=self.prepare();self.assertNotEqual(first['target_fingerprint'],second['target_fingerprint']);self.assertTrue((self.dev.runtime/'approval-history'/(first['target_fingerprint']+'.json')).exists())
 def test_expired_owner_decision_cannot_arm(self):
  self.approve();a=self.dev.approvals();a['approvals'][-1]['expires_at']=stamp(now()-dt.timedelta(seconds=1));atomic_json(self.approvals,a)
  with self.assertRaises(SafetyError):standing.activate(self.dev)
 def test_specialists_cannot_prepare_or_arm(self):
  self.prepare()
  with mock.patch.dict('os.environ',{'AUTOMATION_AGENT_CONTEXT':'1'}):
   for method in [standing.prepare,standing.activate,standing.install]:
    with self.assertRaises(SafetyError):method(self.dev)
 def test_owner_pause_required_and_no_stale_assisted_downgrade(self):
  self.prepare()
  with self.assertRaises(SafetyError):self.dev.resume()
  self.assertEqual(self.dev.control()['mode'],'paused')
 def test_empty_exact_acquisition_allowlist_denies_even_approved_policy(self):
  self.approve();standing.activate(self.dev);atomic_json(self.dev.control_path,{'version':1,'mode':'development_autonomous'});atomic_json(self.dev.runtime/'workspace/lifecycle.json',{'ownerPause':False,'drain':False})
  with self.assertRaises(SafetyError):standing.verify_acquisition(self.dev,'c'*64)

 def test_rejected_decision_cannot_be_reset_to_pending_on_same_target(self):
  self.prepare();a=self.dev.approvals();a['approvals'][-1].update(status='rejected',decision={'actor_kind':'human','actor':'project_owner','recorded_at':stamp()});atomic_json(self.approvals,a)
  with self.assertRaises(SafetyError):standing.prepare(self.dev)
  self.assertEqual(self.dev.approvals()['approvals'][-1],a['approvals'][-1])

 def test_expansion_expiry_cannot_exceed_reviewed_seven_day_envelope(self):
  self.approve();a=self.dev.approvals();a['approvals'][-1]['expires_at']=stamp(now()+dt.timedelta(days=8));atomic_json(self.approvals,a)
  with self.assertRaises(SafetyError):standing.activate(self.dev)

 def test_availability_recovery_never_clears_owner_pause_or_probes_subscription(self):
  atomic_json(self.dev.control_path,{'version':1,'mode':'paused','reason':'MODEL_LAUNCH_BUDGET','resume_mode':'development_autonomous'})
  with mock.patch.object(self.dev,'quota_check') as quota:
   self.assertFalse(self.dev.maybe_resume_managed_pause(self.dev.state()));quota.assert_not_called()
  self.assertTrue(read_json(self.dev.runtime/'workspace/lifecycle.json')['ownerPause'])

 def test_pending_scope_extension_archives_old_review_without_changing_human_approval(self):
  self.prepare();q=read_json(self.dev.queue_path);t=next(t for t in q['tasks'] if t['id']==standing.TASK_ID);t['authorization_scope']['actions']=standing.SCOPES[:-1];atomic_json(self.dev.queue_path,q)
  approvals=self.dev.approvals();a=next(a for a in approvals['approvals'] if a['id']==standing.APPROVAL_ID);a['scope']=standing.SCOPES[:-1];atomic_json(self.approvals,approvals)
  self.prepare();self.assertEqual(standing.task(self.dev)['authorization_scope']['actions'],standing.SCOPES);self.assertEqual(self.dev.approvals()['approvals'][0],self.prior);self.assertTrue(list((self.dev.runtime/'approval-history').glob('pending-scope-*.json')))
 def test_product_planner_policy_drift_requires_review(self):
  self.prepare();policy=read_json(self.root/standing.POLICY);policy['productManagement']['maxPlanAttemptsPerRequest']=4;atomic_json(self.root/standing.POLICY,policy)
  with self.assertRaises(SafetyError):standing.candidate(self.dev)
