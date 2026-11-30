"""Disposable exact standing reviews; no real scheduler or model launches."""
import copy,datetime as dt,sys,unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts/automation'))
import test_usability_activation as fixtures
import maintenance_activation as activation
import standing_duration as duration
import standing_activation as standing
from engine import SafetyError,atomic_json,read_json,stamp,now
from approval_duration import approval_current

class StandingDurationTests(unittest.TestCase):
 def setUp(self):
  self.f=fixtures.UsabilityReviewTests();self.f.setUp();self.f.approve();self.e=self.f.e;self.old=copy.deepcopy(self.e.approvals());self.old_state=copy.deepcopy(self.e.state())
  # These legacy duration tests prepare fixture queues directly. Exact Git publication
  # is exercised separately against a disposable repository and local bare remote.
  self.persistence=[mock.patch('authorization_persistence.require_clean_base',return_value='fixture'),mock.patch('authorization_persistence.persist',return_value={'commit':'fixture','pushPending':False})]
  for patch in self.persistence:patch.start()
 def tearDown(self):
  for patch in reversed(self.persistence):patch.stop()
  self.f.tearDown()
 def prepare(self):return activation.prepare(self.e,approval_id=activation.PERSISTENT_APPROVAL_ID)
 def resume_fixture(self,payload):
  original_git=self.e.git
  with mock.patch.object(self.e,'git',side_effect=lambda *args,**kw:b'' if args[:2]==('status','--porcelain=v1') else original_git(*args,**kw)):
   return duration.resume_development(self.e,payload)
 def approve(self,kind='until_revoked',preset=None):
  p=self.prepare();q=self.e.approvals();a=next(a for a in q['approvals'] if a['id']==activation.PERSISTENT_APPROVAL_ID);a.update(status='approved',decision={'actor_kind':'human','actor':'project_owner','recorded_at':stamp()},**duration.duration_fields(kind,preset));atomic_json(self.e.approval_path,q);activation.activate(self.e,approval_id=activation.PERSISTENT_APPROVAL_ID);return next(a for a in q['approvals'] if a['id']==activation.PERSISTENT_APPROVAL_ID)
 def test_fresh_review_defaults_to_persistent_without_converting_prior_decisions(self):
  self.prepare();a=self.e.approvals()['approvals'];self.assertTrue(all(x in a for x in self.old['approvals']));self.assertEqual(a[-1]['duration'],'until_revoked');self.assertIsNone(a[-1]['expires_at']);self.assertEqual(self.e.state(),self.old_state);self.assertNotIn('seven days',' '.join(activation.task(self.e,activation.PERSISTENT_APPROVAL_ID)['acceptance_criteria']))
 def test_unapproved_new_profile_cannot_arm(self):
  self.prepare()
  with self.assertRaises(SafetyError):activation.activate(self.e,approval_id=activation.PERSISTENT_APPROVAL_ID)
 def test_persistent_approval_survives_seven_days_but_not_security_source_changes(self):
  a=self.approve();self.assertTrue(approval_current(a,now()+dt.timedelta(days=3650)));standing.verify_armed(self.e)
  path=self.f.f.fixture.root/'scripts/automation/engine.py';path.write_text('Changed security boundary')
  with self.assertRaises(SafetyError):standing.verify_armed(self.e)
 def test_temporary_presets_and_legacy_expiry_remain_distinct(self):
  a=self.approve('temporary','30d');self.assertGreater((duration.parse_time(a['expires_at'])-now()).total_seconds(),29*86400);standing.verify_armed(self.e)
  for x in self.old['approvals']:self.assertIn(x,self.e.approvals()['approvals'])
  for args in [('temporary','forever'),('until_revoked','1h'),('bad',None)]:
   with self.assertRaises(SafetyError):duration.duration_fields(*args)
 def test_one_time_binds_one_attempt_without_mutating_approval_or_launch_history(self):
  a=self.approve('one_time');q=self.e.approvals();r=duration.claim_once(self.e,'task',1);self.assertEqual(self.e.approvals(),q);self.assertEqual(self.e.state(),self.old_state)
  duration.assert_task_binding(self.e,{'id':'task'},{'tasks':{'task':{'attempt_count':1}}})
  with self.assertRaises(SafetyError):duration.claim_once(self.e,'other',1)
  with self.assertRaises(SafetyError):duration.assert_task_binding(self.e,{'id':'other'},{'tasks':{'other':{'attempt_count':1}}})
  duration.finish_once(self.e,r)
  with self.assertRaises(SafetyError):standing.verify_armed(self.e)
  with self.assertRaises(SafetyError):duration.claim_once(self.e,'task',2)
  self.assertFalse(duration.status(self.e)['active']);self.assertEqual(duration.status(self.e)['status'],'completed')
 def test_one_time_does_not_run_automatic_planning_or_operators(self):
  self.approve('one_time');atomic_json(self.e.control_path,{'version':1,'mode':'development_autonomous'});atomic_json(self.e.runtime/'workspace/lifecycle.json',{'ownerPause':False})
  with mock.patch('product_management.plan_pending',side_effect=AssertionError('No planning permitted')):
   self.assertFalse(standing.automatic_operations(self.e)['performed'])
 def payload(self,a):return {'approvalId':a['id'],'targetFingerprint':a['target_fingerprint'],'taskFingerprint':a['task_fingerprint'],'confirmed':True}
 def test_revoke_is_exact_revocable_during_cycle_and_preserves_decision(self):
  a=self.approve();decision=copy.deepcopy(a['decision'])
  with self.e.lock():result=duration.revoke(self.e,self.payload(a))
  self.assertEqual(result['status'],'revoked');self.assertTrue(result['ownerPause']);self.assertTrue(duration.status(self.e)['sourceValid']);self.assertFalse(duration.status(self.e)['active']);q=self.e.approvals()['approvals'];revoked=next(x for x in q if x['id']==a['id']);self.assertEqual(revoked['decision'],decision);self.assertTrue(all(x in q for x in self.old['approvals']))
  with self.assertRaises(SafetyError):standing.verify_armed(self.e)
 def test_revoke_preserves_emergency_stop(self):
  a=self.approve();atomic_json(self.e.control_path,{'version':1,'mode':'emergency_stop','reason':'OWNER_EMERGENCY_STOP'});duration.revoke(self.e,self.payload(a));self.assertEqual(self.e.control()['mode'],'emergency_stop')
 def test_revoke_reauthorize_resume_revoke_again_preserves_scope_and_history(self):
  from workspace import Workspace
  import hashlib
  a=self.approve();original=copy.deepcopy(a);old_queue=copy.deepcopy(self.e.queue());old_state=copy.deepcopy(self.e.state())
  destination=self.e.runtime/'owned-scheduler.plist';scheduler=(self.e.owner_root/activation.review(a['id'])['manifest']);manifest=read_json(scheduler);payload=(self.e.owner_root/manifest['scheduler']['path']).read_bytes();destination.write_bytes(payload)
  atomic_json(self.e.runtime/'standing-installation.json',{'status':'installed','label':standing.previous.LABEL,'destination':str(destination),'sha256':hashlib.sha256(payload).hexdigest(),'target_fingerprint':a['target_fingerprint']})
  duration.revoke(self.e,self.payload(a))
  with self.assertRaises(SafetyError):self.resume_fixture({**self.payload(a),'confirmed':True})
  with mock.patch.object(standing.previous,'_destination',return_value=destination),mock.patch.object(standing.previous,'_job_loaded',return_value=True):
   prepared=duration.prepare_reauthorization(self.e,{'previousApprovalId':a['id'],'targetFingerprint':a['target_fingerprint'],'taskFingerprint':a['task_fingerprint'],'confirmed':True})
   self.assertEqual(prepared['approvalId'],'DEV-PERSISTENT-002');self.assertFalse(duration.status(self.e)['active'])
   with self.assertRaises(SafetyError):self.resume_fixture({'approvalId':prepared['approvalId'],'targetFingerprint':prepared['targetFingerprint'],'taskFingerprint':prepared['taskFingerprint'],'confirmed':True})
   from pathlib import Path
   import importlib.util
   path=Path(__file__).resolve().parents[2]/'control-center/bridge.py';spec=importlib.util.spec_from_file_location('recovery_bridge',path);bridge=importlib.util.module_from_spec(spec);spec.loader.exec_module(bridge)
   recorded=bridge.control(self.e.owner_root,{'action':'approve','approvalId':prepared['approvalId'],'targetFingerprint':prepared['targetFingerprint'],'taskFingerprint':prepared['taskFingerprint'],'duration':'until_revoked','confirmed':True})
   self.assertFalse(recorded['armed']);self.assertTrue(read_json(self.e.runtime/'workspace/lifecycle.json')['ownerPause'])
   atomic_json(self.e.run_path,{'run_id':'existing-execution'})
   with self.assertRaises(SafetyError):self.resume_fixture({'approvalId':prepared['approvalId'],'targetFingerprint':prepared['targetFingerprint'],'taskFingerprint':prepared['taskFingerprint'],'confirmed':True})
   self.assertEqual(read_json(self.e.runtime/'standing-activation.json')['approval_id'],a['id']);atomic_json(self.e.run_path,{})
   result=self.resume_fixture({'approvalId':prepared['approvalId'],'targetFingerprint':prepared['targetFingerprint'],'taskFingerprint':prepared['taskFingerprint'],'confirmed':True})
   self.assertTrue(result['schedulerReused']);self.assertFalse(read_json(self.e.runtime/'workspace/lifecycle.json')['ownerPause']);self.assertEqual(self.e.control()['mode'],'development_autonomous')
   self.assertTrue(duration.status(self.e)['active'])
   Workspace(self.e.owner_root).action('pause',{'confirmed':True});self.assertTrue(read_json(self.e.runtime/'workspace/lifecycle.json')['ownerPause'])
   Workspace(self.e.owner_root).action('resume',{'confirmed':True});self.assertFalse(read_json(self.e.runtime/'workspace/lifecycle.json')['ownerPause'])
   self.assertEqual(destination.read_bytes(),payload);self.assertEqual(self.e.state(),old_state)
   rows=self.e.approvals()['approvals'];self.assertEqual(next(x for x in rows if x['id']==a['id'])['decision'],original['decision']);self.assertEqual(next(x for x in rows if x['id']==a['id'])['status'],'revoked')
   new=next(x for x in rows if x['id']==prepared['approvalId']);self.assertEqual(new['scope'],original['scope']);self.assertEqual(new['duration'],'until_revoked')
   self.assertEqual(len(self.e.queue()['tasks']),len(old_queue['tasks'])+1)
   duration.revoke(self.e,self.payload(new));self.assertTrue(read_json(self.e.runtime/'workspace/lifecycle.json')['ownerPause'])
   again=duration.prepare_reauthorization(self.e,{'previousApprovalId':new['id'],'targetFingerprint':new['target_fingerprint'],'taskFingerprint':new['task_fingerprint'],'confirmed':True});self.assertEqual(again['approvalId'],'DEV-PERSISTENT-003')
 def test_approve_and_resume_records_both_decisions_and_verifies_activation(self):
  import hashlib,importlib.util
  from engine import Engine
  a=self.approve();manifest=read_json(self.e.owner_root/activation.review(a['id'])['manifest']);scheduler=(self.e.owner_root/manifest['scheduler']['path']).read_bytes();destination=self.e.runtime/'owned-scheduler.plist';destination.write_bytes(scheduler)
  atomic_json(self.e.runtime/'standing-installation.json',{'status':'installed','label':standing.previous.LABEL,'destination':str(destination),'sha256':hashlib.sha256(scheduler).hexdigest(),'target_fingerprint':a['target_fingerprint']})
  duration.revoke(self.e,self.payload(a));prepared=duration.prepare_reauthorization(self.e,{'previousApprovalId':a['id'],'targetFingerprint':a['target_fingerprint'],'taskFingerprint':a['task_fingerprint'],'confirmed':True})
  path=Path(__file__).resolve().parents[2]/'control-center/bridge.py';spec=importlib.util.spec_from_file_location('combined_bridge',path);bridge=importlib.util.module_from_spec(spec);spec.loader.exec_module(bridge)
  payload={'action':'approveAndResumeDevelopment','approvalId':prepared['approvalId'],'targetFingerprint':prepared['targetFingerprint'],'taskFingerprint':prepared['taskFingerprint'],'duration':'until_revoked','confirmed':True,'resumeConfirmed':True}
  with self.assertRaises(SafetyError):bridge.control(self.e.owner_root,{**payload,'resumeConfirmed':False})
  self.assertEqual(next(x for x in self.e.approvals()['approvals'] if x['id']==prepared['approvalId'])['status'],'pending')
  original_git=Engine.git
  def clean_status(engine,*args,**kwargs):return b'' if args[:2]==('status','--porcelain=v1') else original_git(engine,*args,**kwargs)
  with mock.patch.object(Engine,'git',clean_status),mock.patch.object(standing.previous,'_destination',return_value=destination),mock.patch.object(standing.previous,'_job_loaded',return_value=True),mock.patch('authorization_persistence.pending',return_value={'commit':'fixture','approval_id':prepared['approvalId'],'operation':'approve','push_pending':False}):
   result=bridge.control(self.e.owner_root,payload)
  self.assertTrue(result['resumed']);self.assertFalse(result['ownerPause']);self.assertEqual(result['mode'],'development_autonomous');self.assertTrue(duration.status(self.e)['active'])
  recorded=next(x for x in self.e.approvals()['approvals'] if x['id']==prepared['approvalId']);self.assertEqual(recorded['status'],'approved');self.assertEqual(recorded['decision']['actor'],'project_owner')
  self.assertFalse(read_json(self.e.runtime/'workspace/lifecycle.json')['ownerPause'])
 def test_approve_and_resume_reports_recorded_approval_when_resume_cannot_verify(self):
  import importlib.util
  a=self.approve();duration.revoke(self.e,self.payload(a));prepared=duration.prepare_reauthorization(self.e,{'previousApprovalId':a['id'],'targetFingerprint':a['target_fingerprint'],'taskFingerprint':a['task_fingerprint'],'confirmed':True})
  path=Path(__file__).resolve().parents[2]/'control-center/bridge.py';spec=importlib.util.spec_from_file_location('partial_bridge',path);bridge=importlib.util.module_from_spec(spec);spec.loader.exec_module(bridge)
  with mock.patch('authorization_persistence.pending',return_value={'commit':'fixture','approval_id':prepared['approvalId'],'operation':'approve','push_pending':False}):
   result=bridge.control(self.e.owner_root,{'action':'approveAndResumeDevelopment','approvalId':prepared['approvalId'],'targetFingerprint':prepared['targetFingerprint'],'taskFingerprint':prepared['taskFingerprint'],'duration':'until_revoked','confirmed':True,'resumeConfirmed':True})
  self.assertEqual(result['approvalStatus'],'approved');self.assertFalse(result['resumed']);self.assertTrue(result['ownerPause']);self.assertTrue(result['pausedVerified']);self.assertEqual(next(x for x in self.e.approvals()['approvals'] if x['id']==prepared['approvalId'])['status'],'approved');self.assertTrue(read_json(self.e.runtime/'workspace/lifecycle.json')['ownerPause'])
 def test_approve_and_resume_exposes_emergency_when_failed_pause_cannot_be_verified(self):
  import importlib.util
  from workspace import Workspace
  a=self.approve();duration.revoke(self.e,self.payload(a));prepared=duration.prepare_reauthorization(self.e,{'previousApprovalId':a['id'],'targetFingerprint':a['target_fingerprint'],'taskFingerprint':a['task_fingerprint'],'confirmed':True})
  path=Path(__file__).resolve().parents[2]/'control-center/bridge.py';spec=importlib.util.spec_from_file_location('emergency_bridge',path);bridge=importlib.util.module_from_spec(spec);spec.loader.exec_module(bridge)
  def failed_resume(*args):
   atomic_json(self.e.runtime/'workspace/lifecycle.json',{'ownerPause':False})
   atomic_json(self.e.control_path,{'version':1,'mode':'development_autonomous'})
   raise SafetyError('Activation verification failed.')
  with mock.patch.object(duration,'resume_development',side_effect=failed_resume),mock.patch.object(Workspace,'action',side_effect=SafetyError('Pause unavailable.')),mock.patch('authorization_persistence.pending',return_value={'commit':'fixture','approval_id':prepared['approvalId'],'operation':'approve','push_pending':False}):
   result=bridge.control(self.e.owner_root,{'action':'approveAndResumeDevelopment','approvalId':prepared['approvalId'],'targetFingerprint':prepared['targetFingerprint'],'taskFingerprint':prepared['taskFingerprint'],'duration':'until_revoked','confirmed':True,'resumeConfirmed':True})
  self.assertEqual(result['approvalStatus'],'approved');self.assertFalse(result['resumed']);self.assertFalse(result['pausedVerified']);self.assertTrue(result['emergencyActionRequired']);self.assertIn('Emergency Stop',result['reason'])
 def test_approve_and_resume_waits_for_verified_authorization_publication(self):
  import importlib.util
  a=self.approve();duration.revoke(self.e,self.payload(a));prepared=duration.prepare_reauthorization(self.e,{'previousApprovalId':a['id'],'targetFingerprint':a['target_fingerprint'],'taskFingerprint':a['task_fingerprint'],'confirmed':True})
  path=Path(__file__).resolve().parents[2]/'control-center/bridge.py';spec=importlib.util.spec_from_file_location('publication_bridge',path);bridge=importlib.util.module_from_spec(spec);spec.loader.exec_module(bridge)
  with mock.patch('authorization_persistence.pending',return_value={'commit':'fixture','approval_id':prepared['approvalId'],'operation':'approve','push_pending':True}),mock.patch.object(duration,'resume_development',side_effect=AssertionError('No resume before publication')):
   result=bridge.control(self.e.owner_root,{'action':'approveAndResumeDevelopment','approvalId':prepared['approvalId'],'targetFingerprint':prepared['targetFingerprint'],'taskFingerprint':prepared['taskFingerprint'],'duration':'until_revoked','confirmed':True,'resumeConfirmed':True})
  self.assertFalse(result['resumed']);self.assertTrue(result['pausedVerified']);self.assertIn('publication is pending',result['reason']);self.assertEqual(next(x for x in self.e.approvals()['approvals'] if x['id']==prepared['approvalId'])['status'],'approved')
 def test_expired_authorization_can_prepare_successor_without_erasing_expiry(self):
  a=self.approve('temporary','1h');approvals=self.e.approvals();old=next(row for row in approvals['approvals'] if row['id']==a['id']);old['expires_at']=stamp(now()-dt.timedelta(seconds=1));atomic_json(self.e.approval_path,approvals)
  before=copy.deepcopy(old);self.assertEqual(duration.status(self.e)['status'],'expired')
  result=duration.prepare_reauthorization(self.e,{'previousApprovalId':old['id'],'targetFingerprint':old['target_fingerprint'],'taskFingerprint':old['task_fingerprint'],'confirmed':True})
  self.assertEqual(result['approvalId'],'DEV-PERSISTENT-002');self.assertEqual(next(row for row in self.e.approvals()['approvals'] if row['id']==old['id']),before);self.assertTrue(read_json(self.e.runtime/'workspace/lifecycle.json')['ownerPause'])
 def test_consumed_authorization_can_prepare_successor_without_reusing_attempt(self):
  a=self.approve('one_time');receipt=duration.claim_once(self.e,'task',1);duration.finish_once(self.e,receipt);old=copy.deepcopy(next(row for row in self.e.approvals()['approvals'] if row['id']==a['id']));uses=copy.deepcopy(read_json(duration.use_path(self.e)))
  self.assertEqual(duration.status(self.e)['status'],'completed')
  result=duration.prepare_reauthorization(self.e,{'previousApprovalId':a['id'],'targetFingerprint':a['target_fingerprint'],'taskFingerprint':a['task_fingerprint'],'confirmed':True})
  self.assertEqual(result['approvalId'],'DEV-PERSISTENT-002');self.assertEqual(next(row for row in self.e.approvals()['approvals'] if row['id']==a['id']),old);self.assertEqual(read_json(duration.use_path(self.e)),uses)
 def test_inactive_approved_source_can_prepare_successor_and_active_cannot(self):
  a=self.approve()
  atomic_json(self.e.runtime/'standing-installation.json',{'status':'installed','target_fingerprint':a['target_fingerprint']})
  with self.assertRaises(SafetyError):duration.prepare_reauthorization(self.e,{'previousApprovalId':a['id'],'targetFingerprint':a['target_fingerprint'],'taskFingerprint':a['task_fingerprint'],'confirmed':True})
  path=self.e.owner_root/'scripts/automation/engine.py';path.write_text(path.read_text()+'\n# changed source\n')
  result=duration.prepare_reauthorization(self.e,{'previousApprovalId':a['id'],'targetFingerprint':a['target_fingerprint'],'taskFingerprint':a['task_fingerprint'],'confirmed':True})
  self.assertEqual(result['approvalId'],'DEV-PERSISTENT-002');self.assertEqual(next(row for row in self.e.approvals()['approvals'] if row['id']==a['id'])['status'],'approved')
 def test_revoked_stale_source_prepares_new_exact_review_without_granting(self):
  a=self.approve();old=copy.deepcopy(a);duration.revoke(self.e,self.payload(a))
  path=self.e.owner_root/'scripts/automation/engine.py';path.write_text(path.read_text()+'\n# newly reviewed controller source\n')
  self.assertFalse(duration.status(self.e)['sourceValid'])
  result=duration.prepare_reauthorization(self.e,{'previousApprovalId':a['id'],'targetFingerprint':a['target_fingerprint'],'taskFingerprint':a['task_fingerprint'],'confirmed':True})
  self.assertEqual(result['approvalId'],'DEV-PERSISTENT-002');self.assertEqual(result['status'],'pending');self.assertTrue(read_json(self.e.runtime/'workspace/lifecycle.json')['ownerPause'])
  proposal=next(row for row in self.e.approvals()['approvals'] if row['id']==result['approvalId']);self.assertIsNone(proposal['decision']);self.assertEqual(proposal['status'],'pending')
  activation.plan(self.e,approval_id=proposal['id'])
  previous=next(row for row in self.e.approvals()['approvals'] if row['id']==a['id']);self.assertEqual(previous['status'],'revoked');self.assertEqual(previous['decision'],old['decision'])
  self.assertEqual(read_json(self.e.runtime/'standing-activation.json')['approval_id'],a['id'])
 def test_missing_owned_job_is_reinstalled_once_under_resume_confirmation(self):
  import hashlib,importlib.util
  a=self.approve();manifest=read_json(self.e.owner_root/activation.review(a['id'])['manifest']);payload=(self.e.owner_root/manifest['scheduler']['path']).read_bytes();destination=self.e.runtime/'owned-scheduler.plist';destination.write_bytes(payload)
  installed={'status':'installed','label':standing.previous.LABEL,'destination':str(destination),'sha256':hashlib.sha256(payload).hexdigest(),'target_fingerprint':a['target_fingerprint']}
  atomic_json(self.e.runtime/'standing-installation.json',installed);atomic_json(self.e.runtime/'development-installation.json',installed)
  duration.revoke(self.e,self.payload(a));prepared=duration.prepare_reauthorization(self.e,{'previousApprovalId':a['id'],'targetFingerprint':a['target_fingerprint'],'taskFingerprint':a['task_fingerprint'],'confirmed':True})
  path=Path(__file__).resolve().parents[2]/'control-center/bridge.py';spec=importlib.util.spec_from_file_location('reload_bridge',path);bridge=importlib.util.module_from_spec(spec);spec.loader.exec_module(bridge)
  bridge.control(self.e.owner_root,{'action':'approve','approvalId':prepared['approvalId'],'targetFingerprint':prepared['targetFingerprint'],'taskFingerprint':prepared['taskFingerprint'],'duration':'until_revoked','confirmed':True})
  with mock.patch.object(standing.previous,'_destination',return_value=destination),mock.patch.object(standing.previous,'_job_loaded',side_effect=[False,False,True]),mock.patch.object(standing.previous,'_launchctl') as launch:
   result=self.resume_fixture({'approvalId':prepared['approvalId'],'targetFingerprint':prepared['targetFingerprint'],'taskFingerprint':prepared['taskFingerprint'],'confirmed':True})
  self.assertFalse(result['schedulerReused']);self.assertTrue(result['schedulerInstalled']);self.assertEqual(launch.call_count,1);self.assertEqual(launch.call_args.args[0][0],'bootstrap');self.assertEqual(destination.read_bytes(),payload)
 def test_revoke_requires_exact_confirmation_and_cannot_be_overwritten_by_decided_prepare(self):
  a=self.approve();p=self.payload(a);p['targetFingerprint']='0'*64
  with self.assertRaises(SafetyError):duration.revoke(self.e,p)
  self.assertEqual(next(x for x in self.e.approvals()['approvals'] if x['id']==a['id'])['status'],'approved')
  duration.revoke(self.e,self.payload(a))
  with self.assertRaises(SafetyError):self.prepare()
  self.assertEqual(next(x for x in self.e.approvals()['approvals'] if x['id']==a['id'])['status'],'revoked')
 def test_capacity_wait_preserves_unused_one_time_authorization_and_counters(self):
  a=self.approve('one_time');atomic_json(self.e.control_path,{'version':1,'mode':'development_autonomous'});atomic_json(self.e.runtime/'workspace/lifecycle.json',{'ownerPause':False})
  state=self.e.state();state['executions']=[stamp() for _ in range(16)];self.e.save(state);before=copy.deepcopy(state['executions'])
  result=self.e.develop(True);self.assertEqual(result['executed'],0);self.assertEqual(result['reason'],'MODEL_LAUNCH_BUDGET');self.assertEqual(self.e.state()['executions'],before);self.assertEqual(duration.use_record(self.e,a),{})
 def test_one_time_executes_one_real_isolated_workflow_and_refuses_replay(self):
  from test_development import DevelopmentTests
  a=self.approve('one_time');atomic_json(self.e.control_path,{'version':1,'mode':'development_autonomous'});atomic_json(self.e.runtime/'workspace/lifecycle.json',{'ownerPause':False})
  self.f.f.fixture.git('add','.');self.f.f.fixture.git('commit','-qm','Reviewed duration fixture')
  with mock.patch.object(self.e,'quota_check',return_value=None):
   result=self.e.develop(True,max_tasks=2,executor=lambda *args:DevelopmentTests.implement(None,*args),checker=lambda *args:[{'exitCode':0,'kind':'isolated_duration_fixture'}])
  self.assertEqual(result['executed'],1);self.assertEqual(result['results'][0]['status'],'completed');self.assertEqual(len(self.e.state()['executions']),2);self.assertEqual(duration.use_record(self.e,a)['status'],'consumed');self.assertEqual(self.e.control()['mode'],'paused')
  with self.assertRaises(SafetyError):standing.verify_armed(self.e)
  self.assertEqual(self.f.f.fixture.git('status','--porcelain').strip(),b'')
 def test_bridge_records_persistent_approval_without_arming_or_manual_expiry(self):
  import importlib.util
  path=Path(__file__).resolve().parents[2]/'control-center/bridge.py';spec=importlib.util.spec_from_file_location('duration_bridge',path);bridge=importlib.util.module_from_spec(spec);spec.loader.exec_module(bridge)
  p=self.prepare();result=bridge.control(self.e.owner_root,{'action':'approve','approvalId':activation.PERSISTENT_APPROVAL_ID,'targetFingerprint':p['target_fingerprint'],'taskFingerprint':p['task_fingerprint'],'duration':'until_revoked','confirmed':True})
  self.assertFalse(result['armed']);self.assertFalse(result['installed']);a=next(a for a in self.e.approvals()['approvals'] if a['id']==activation.PERSISTENT_APPROVAL_ID);self.assertIsNone(a['expires_at']);self.assertEqual(a['duration'],'until_revoked');activation.plan(self.e,True,approval_id=activation.PERSISTENT_APPROVAL_ID)
 def test_resume_and_revoke_serialize_admission_and_end_paused(self):
  import threading
  from workspace import Workspace
  a=self.approve();workspace=Workspace(self.e.owner_root);verified=threading.Event();release=threading.Event();revoking=threading.Event();errors=[]
  original=standing.verify_armed
  def delayed(engine):
   p=original(engine);verified.set();self.assertTrue(release.wait(3));return p
  def resume():
   try:workspace.action('resume',{'confirmed':True})
   except Exception as error:errors.append(error)
  def revoke():
   revoking.set()
   try:duration.revoke(self.e,self.payload(a))
   except Exception as error:errors.append(error)
  with mock.patch.object(standing,'verify_armed',side_effect=delayed):
   first=threading.Thread(target=resume);first.start();self.assertTrue(verified.wait(3));second=threading.Thread(target=revoke);second.start();self.assertTrue(revoking.wait(3));release.set();first.join(3);second.join(3)
  self.assertFalse(first.is_alive());self.assertFalse(second.is_alive());self.assertEqual(errors,[]);self.assertEqual(self.e.control()['mode'],'paused');self.assertTrue(read_json(self.e.runtime/'workspace/lifecycle.json')['ownerPause'])
 def test_unrelated_approval_write_cannot_restore_revoked_history(self):
  import threading,importlib.util
  from engine import task_fingerprint
  path=Path(__file__).resolve().parents[2]/'control-center/bridge.py';spec=importlib.util.spec_from_file_location('concurrent_duration_bridge',path);bridge=importlib.util.module_from_spec(spec);spec.loader.exec_module(bridge)
  a=self.approve();q=self.e.queue();other=copy.deepcopy(q['tasks'][0]);other['id']='OTHER-APPROVAL-TASK';other['authorization_scope']={'actions':['enable_unattended'],'approval_id':'OTHER-APPROVAL','target_fingerprint':'c'*64};q['tasks'].append(other);atomic_json(self.e.queue_path,q)
  approvals=self.e.approvals();pending=copy.deepcopy(a);pending.update(id='OTHER-APPROVAL',status='pending',decision=None,target_fingerprint='c'*64,task_fingerprint=task_fingerprint(other),scope=['enable_unattended']);pending.pop('duration',None);approvals['approvals'].append(pending);atomic_json(self.e.approval_path,approvals)
  inside=threading.Event();release=threading.Event();revoking=threading.Event();errors=[]
  def plan(*args):inside.set();self.assertTrue(release.wait(3));return {'target_fingerprint':pending['target_fingerprint'],'task_fingerprint':pending['task_fingerprint']}
  def approve():
   try:bridge.control(self.e.owner_root,{'action':'approve','approvalId':pending['id'],'targetFingerprint':pending['target_fingerprint'],'taskFingerprint':pending['task_fingerprint'],'expiresAt':stamp(now()+dt.timedelta(hours=1)),'confirmed':True})
   except Exception as error:errors.append(error)
  def revoke():
   revoking.set()
   try:duration.revoke(self.e,self.payload(a))
   except Exception as error:errors.append(error)
  with mock.patch.object(bridge,'activation_plan',side_effect=plan):
   first=threading.Thread(target=approve);first.start();self.assertTrue(inside.wait(3));second=threading.Thread(target=revoke);second.start();self.assertTrue(revoking.wait(3));release.set();first.join(3);second.join(3)
  self.assertFalse(first.is_alive());self.assertFalse(second.is_alive());self.assertEqual(errors,[]);rows={x['id']:x for x in self.e.approvals()['approvals']};self.assertEqual(rows[a['id']]['status'],'revoked');self.assertEqual(rows[pending['id']]['status'],'approved');self.assertEqual(rows[a['id']]['decision'],a['decision'])
