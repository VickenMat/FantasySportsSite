"""Owner intent gates; all SQLite/Git/state writes are temporary fixture writes."""
from unittest import mock
import json
import os
import sqlite3
from pathlib import Path
from test_product_support import ProductFixture
from engine import SafetyError,atomic_json
import product_intake as intake

class IntakeTests(ProductFixture):
 def test_review_requires_current_approval_revision_hash_and_unchanged_source(self):
  self.assertEqual(intake.reviewed_plan(self.dev,self.request_id)[1]['fingerprint'],self.request['approvedPlanFingerprint'])
  self.request['revision']=2;self.save_request()
  with self.assertRaises(SafetyError):intake.reviewed_plan(self.dev,self.request_id)
  self.request['revision']=1;self.request['plans'][0]['acceptanceCriteria']=['Changed without owner review'];self.save_request()
  with self.assertRaisesRegex(SafetyError,'contents changed'):intake.reviewed_plan(self.dev,self.request_id)
  self.rebind_plan();self.source.write_text('changed source\n')
  with self.assertRaisesRegex(SafetyError,'source changed'):intake.reviewed_plan(self.dev,self.request_id)
 def test_symlinked_source_ancestor_and_store_are_rejected(self):
  real=self.root/'internal-source';real.mkdir();self.source.rename(real/self.source.name);self.source.parent.rmdir();self.source.parent.symlink_to(real,target_is_directory=True)
  with self.assertRaisesRegex(SafetyError,'symlink'):intake.reviewed_plan(self.dev,self.request_id)
  copied=self.store.with_name('real.sqlite');self.store.rename(copied);self.store.symlink_to(copied)
  with self.assertRaises(SafetyError):intake.request_record(self.dev,self.request_id)
 def test_store_identity_cannot_substitute_another_request(self):
  self.request['id']='0'*36;self.save_request()
  with self.assertRaisesRegex(SafetyError,'identity'):intake.request_record(self.dev,self.request_id)
 def test_publication_is_idempotent_intent_only_and_does_not_commit_or_grant(self):
  before=self.git('rev-parse','HEAD');first=intake.publish_requirements(self.dev,self.request_id);second=intake.publish_requirements(self.dev,self.request_id)
  self.assertTrue(first['created']);self.assertFalse(second['created']);self.assertFalse(first['executionAuthorityGranted'])
  summary=json.loads((self.root/first['path']).read_text());self.assertFalse(summary['productDecisionApproved']);self.assertTrue(summary['restrictedActionsRemainGated'])
  self.assertEqual(self.git('rev-parse','HEAD'),before);self.assertNotIn('derived_tasks',self.dev.state())
 def test_flush_counts_only_actual_nonverification_publications(self):
  self.prepare_metadata_base()
  with mock.patch('standing_activation.runtime_guard',return_value={'synthetic':True}),mock.patch('product_intake._remote_tip',side_effect=lambda engine:self.metadata_tip),mock.patch('product_intake._push_exact_metadata',side_effect=self.fake_exact_metadata_push):
   self.request['verificationOnly']=True;self.save_request();self.assertEqual(intake.flush_approved(self.dev)['published'],0)
   self.request['verificationOnly']=False;self.save_request();self.assertEqual(intake.flush_approved(self.dev)['published'],1);self.assertEqual(intake.flush_approved(self.dev)['published'],0)
 def test_paused_or_unarmed_admission_never_creates_a_task(self):
  atomic_json(self.dev.control_path,{'version':1,'mode':'paused'})
  before=self.dev.state()
  with self.assertRaises(SafetyError):intake.admit(self.dev,self.request_id,self.request['approvedPlanFingerprint'],'A')
  self.assertEqual(self.dev.state(),before)
 def test_synthetic_exact_admission_inherits_scope_and_persists_revision_binding(self):
  with mock.patch('standing_activation.verify_subtasks',return_value={'target_fingerprint':'a'*64}):
   first=intake.admit(self.dev,self.request_id,self.request['approvedPlanFingerprint'],'A')
   second=intake.admit(self.dev,self.request_id,self.request['approvedPlanFingerprint'],'A')
  self.assertTrue(first['admitted']);self.assertTrue(second['deduplicated']);self.assertEqual(first['taskId'],second['taskId'])
  state=self.dev.state();child=state['derived_tasks'][first['taskId']]
  self.assertEqual(child['development']['writable_paths'],[self.source_name]);self.assertEqual(state['executions'],[])
  intake.verify_task_binding(self.dev,child)
  self.request['revision']=2;self.save_request()
  with self.assertRaisesRegex(SafetyError,'requirements changed'):intake.verify_task_binding(self.dev,child)
 def test_restricted_or_expanded_plan_does_not_admit_despite_mocked_scope_verifier(self):
  self.request['plans'][0]['authority']['status']='restricted_owner_decision';self.rebind_plan()
  with mock.patch('standing_activation.verify_subtasks',return_value={'target_fingerprint':'a'*64}):
   with self.assertRaises(SafetyError):intake.admit(self.dev,self.request_id,self.request['approvedPlanFingerprint'],'A')
  self.request['plans'][0]['authority']['status']='within_existing_exact_grant';self.request['plans'][0]['implementationFiles']=['src/server/ungranted.py'];self.rebind_plan()
  with self.assertRaisesRegex(SafetyError,'paths exceed'):intake.admit(self.dev,self.request_id,self.request['approvedPlanFingerprint'],'A')
 def test_specialist_cannot_publish_or_admit(self):
  with mock.patch.dict(os.environ,{'AUTOMATION_AGENT_CONTEXT':'1'}):
   for action in [lambda:intake.publish_requirements(self.dev,self.request_id),lambda:intake.admit(self.dev,self.request_id,self.request['approvedPlanFingerprint'],'A')]:
    with self.assertRaises(SafetyError):action()

 def test_positive_product_workflow_uses_actual_temp_git_integration_and_real_checks(self):
  # Only the exact synthetic authority/model stages are injected. Admission,
  # bindings, inherited context, fixed checks, review hashing and Git integration
  # execute through the real existing development controller in a temporary repo.
  import subprocess
  import sys
  import hashlib
  self.prepare_metadata_base()
  publication=intake.publish_requirements(self.dev,self.request_id)
  with mock.patch('standing_activation.runtime_guard',return_value={'synthetic':True}),mock.patch('product_intake._remote_tip',side_effect=lambda engine:self.metadata_tip),mock.patch('product_intake._push_exact_metadata',side_effect=self.fake_exact_metadata_push):
   checkpoint=intake.flush_approved(self.dev)
  self.assertTrue(checkpoint['checkpointCreated']);self.assertFalse(checkpoint['pushPending'])
  before=self.git('rev-parse','HEAD')
  phases=[];checks=[]
  def executor(task,tree,phase,run_id,timeout,findings):
   phases.append((phase,run_id))
   if phase=='implementation':
    (tree/self.source_name).write_text('def approved_constant():\n    return 42\n\nassert approved_constant() == 42\n')
    return {'task_id':task['id'],'summary':'Synthetic fixture implementation','requires_owner_decision':False,'changed_files':[self.source_name]}
   return {'task_id':task['id'],'summary':'Synthetic distinct review stage','requires_owner_decision':False,'verdict':'accept','findings':[]}
  def checker(task,tree,*args):
   result=subprocess.run([sys.executable,'-I',str(tree/self.source_name)],cwd=tree,capture_output=True,timeout=5,check=True)
   checks.append(result.returncode)
   return [{'exitCode':0,'kind':'python_script','path':self.source_name,'stdoutSha256':hashlib.sha256(result.stdout).hexdigest()}]
  with mock.patch('standing_activation.verify_subtasks',return_value={'target_fingerprint':'a'*64}):
   admitted=intake.admit(self.dev,self.request_id,self.request['approvedPlanFingerprint'],'A')
   result=self.dev.develop(True,max_tasks=1,executor=executor,checker=checker)
  self.assertEqual(result['executed'],1);self.assertEqual(result['results'][0]['id'],admitted['taskId'])
  self.assertNotEqual(self.git('rev-parse','HEAD'),before);self.assertEqual(self.git('status','--porcelain').strip(),b'')
  self.assertIn('return 42',self.source.read_text());self.assertEqual(checks,[0]);self.assertEqual([p[0]for p in phases],['implementation','review'])
  self.assertNotEqual(phases[0][1],phases[1][1])
  state=self.dev.state();self.assertEqual(state['tasks'][admitted['taskId']]['status'],'completed');self.assertTrue(state['tasks'][admitted['taskId']]['verification']['reviewer_distinct'])
  self.assertEqual(len(state['executions']),2);self.assertFalse(self.parent['development']['push'])

 def fake_metadata_push(self,row,state):
  # Explicitly synthetic network boundary; no remote or credential use.
  row['push_pending']=False;self.dev.save(state)

 def test_metadata_checkpoint_preserves_unrelated_or_staged_owner_changes(self):
  self.prepare_metadata_base()
  before=self.git('rev-parse','HEAD');owner=self.root/'owner-notes.txt';owner.write_text('Keep owner changes')
  with mock.patch('standing_activation.runtime_guard',return_value={'synthetic':True}),mock.patch('product_intake._push_exact_metadata')as push:
   self.assertTrue(intake.flush_approved(self.dev)['held']);push.assert_not_called()
   self.git('add','--','owner-notes.txt')
   self.assertTrue(intake.flush_approved(self.dev)['held']);push.assert_not_called()
  self.assertEqual(self.git('rev-parse','HEAD'),before);self.assertEqual(owner.read_text(),'Keep owner changes')
  self.assertFalse((self.root/'docs/product/accepted').exists())

 def test_metadata_push_failure_is_retained_and_retry_does_not_create_another_commit(self):
  self.prepare_metadata_base()
  before_state=self.dev.state()
  with mock.patch('standing_activation.runtime_guard',return_value={'synthetic':True}),mock.patch('product_intake._remote_tip',side_effect=lambda engine:self.metadata_tip),mock.patch('product_intake._push_exact_metadata',side_effect=SafetyError('Synthetic offline remote')):
   first=intake.flush_approved(self.dev)
  self.assertTrue(first['pushPending']);head=self.git('rev-parse','HEAD')
  self.assertTrue(self.dev.state()['product_metadata_checkpoint']['verified'])
  with mock.patch('standing_activation.runtime_guard',return_value={'synthetic':True}),mock.patch('product_intake._remote_tip',side_effect=lambda engine:self.metadata_tip),mock.patch('product_intake._push_exact_metadata',side_effect=self.fake_exact_metadata_push):
   second=intake.flush_approved(self.dev)
  self.assertEqual(self.git('rev-parse','HEAD'),head);self.assertFalse(second['checkpointCreated'])
  self.assertEqual(self.dev.state()['executions'],before_state['executions']);self.assertEqual(self.dev.state()['tasks'],before_state['tasks'])

 def test_paused_metadata_checkpoint_does_not_publish_commit_or_push(self):
  with mock.patch('standing_activation.runtime_guard',side_effect=SafetyError('Owner pause')),mock.patch('product_intake._push_exact_metadata')as push:
   before=self.git('rev-parse','HEAD');result=intake.flush_approved(self.dev)
  self.assertTrue(result['held']);self.assertEqual(self.git('rev-parse','HEAD'),before);push.assert_not_called()
  self.assertFalse((self.root/'docs/product/accepted').exists())

 def test_metadata_checkpoint_does_not_write_on_an_unrelated_branch(self):
  self.git('checkout','-qb','owner-work')
  with mock.patch('standing_activation.runtime_guard',return_value={'synthetic':True}),mock.patch('product_intake._push_exact_metadata')as push:
   result=intake.flush_approved(self.dev)
  self.assertTrue(result['held']);push.assert_not_called()
  self.assertFalse((self.root/'docs/product/accepted').exists())

 def test_metadata_local_ahead_base_holds_without_any_new_export_or_network_push(self):
  self.prepare_metadata_base();note=self.root/'ordinary.txt';note.write_text('Unpublished owner commit')
  self.git('add','--','ordinary.txt');self.git('commit','-qm','Unpublished owner commit')
  before=self.git('rev-parse','HEAD')
  with mock.patch('standing_activation.runtime_guard',return_value={'synthetic':True}),mock.patch('product_intake._push_exact_metadata')as push:
   result=intake.flush_approved(self.dev)
  self.assertTrue(result['held']);push.assert_not_called();self.assertEqual(self.git('rev-parse','HEAD'),before)
  self.assertFalse((self.root/'docs/product/accepted').exists())

 def test_metadata_push_uses_only_exact_verified_commit_refspec(self):
  self.prepare_metadata_base();tip=self.metadata_tip
  original=self.dev.git;calls=[]
  def git(*args,**kwargs):
   if 'push'in args:
    calls.append(args);return b''
   return original(*args,**kwargs)
  with mock.patch('standing_activation.runtime_guard',return_value={'synthetic':True}),mock.patch('product_intake._remote_tip',return_value=tip),mock.patch.object(self.dev,'git',side_effect=git):
   result=intake.flush_approved(self.dev)
  head=self.git('rev-parse','HEAD').decode().strip()
  self.assertFalse(result['pushPending']);self.assertEqual(calls,[('-c','credential.helper=osxkeychain','push','origin',head+':refs/heads/main')])
  self.assertFalse(any('--force'in arg for call in calls for arg in call))
