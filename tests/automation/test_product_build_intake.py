"""Exact consent and replay checks for bounded product-policy phases."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts/automation'))
import product_intake
from development import ORDINARY_DEVELOPMENT_POLICY
from engine import SafetyError,fingerprint,task_fingerprint


class FakeEngine:
 def __init__(self):self.owner_root=Path(__file__).resolve().parents[2];self.data={'derived_tasks':{},'product_task_bindings':{}};self.events=[];self.canonical=[]
 def state(self):return self.data
 def save(self,state):self.data=state
 def queue(self):return {'version':1,'tasks':[*self.canonical,*self.data['derived_tasks'].values()]}
 def event(self,*args,**kwargs):self.events.append((args,kwargs))


class ProductBuildIntakeTests(unittest.TestCase):
 def receipt(self):
  request_id='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa';plan_fp='b'*64;proposal_fp='c'*64
  phases=[{'title':'Improve dashboard','kind':'ordinary_application','sourceFiles':['src/app/dashboard/page.tsx'],'newFiles':[],'testFiles':['tests/unit/dashboard.test.ts'],'dependsOn':[],'existingTaskIds':[],'acceptanceCriteria':['Dashboard shows current league']},
          {'title':'Improve player card','kind':'ordinary_application','sourceFiles':['src/components/player-card.tsx'],'newFiles':[],'testFiles':['tests/unit/player-card.test.ts'],'dependsOn':[0],'existingTaskIds':[],'acceptanceCriteria':['Player card is responsive']}]
  r={'id':request_id,'title':'Dashboard and card','priority':10,'revision':2,'expectedBehavior':'Both views work','approvedPlanFingerprint':plan_fp,'approvedBuildFingerprint':proposal_fp,'approvedBuildAt':'2026-01-01T00:00:00Z'}
  p={'fingerprint':plan_fp,'method':'managed_orchestrator','authority':{'status':'requires_scope_review'},'questions':[],'contextFiles':[{'path':path,'sha256':'d'*64} for phase in phases for path in phase['sourceFiles']],'phases':phases}
  ids=['APP-PRODUCT-'+request_id.replace('-','')[:12].upper()+'-R2-P'+str(i+1) for i in range(2)]
  specs=[];hashes={}
  binding={'policy_fingerprint':fingerprint(ORDINARY_DEVELOPMENT_POLICY),'request_id':request_id,'request_revision':2,'plan_fingerprint':plan_fp,'proposal_fingerprint':proposal_fp}
  for index,phase in enumerate(phases):
   spec={'id':ids[index],'title':phase['title'],'description':'Exact reviewed phase','milestone':'MAINTENANCE','priority':10,'dependencies':[ids[i] for i in phase['dependsOn']],'assigned_role':'software_engineer','authorization_scope':{'actions':ORDINARY_DEVELOPMENT_POLICY['actions'],'target_fingerprint':None,'approval_id':None},'execution_kind':'writable_implementation','expected_deliverable':'Reviewed application change','acceptance_criteria':phase['acceptanceCriteria'],'development':{'writable_paths':sorted([*phase['sourceFiles'],*phase['testFiles']]),'datasets':[],'checks':[{'kind':'vitest_unit','path':phase['testFiles'][0]}],'budget_kind':'implementation','model_seconds':min(900,ORDINARY_DEVELOPMENT_POLICY['maxModelSeconds']),'test_seconds':min(600,ORDINARY_DEVELOPMENT_POLICY['maxTestSeconds']),'push':True},'status':'ready','attempt_count':0,'last_execution_time':None,'associated_commit':None,'blocker_classification':None}
   specs.append(spec);hashes[spec['id']]=task_fingerprint({**spec,'project_policy':binding})
  receipt={'requestId':request_id,'requestRevision':2,'planFingerprint':plan_fp,'proposalFingerprint':proposal_fp,'taskIds':ids,'projectTasks':specs,'projectTaskFingerprints':hashes,'policyFingerprint':binding['policy_fingerprint'],'standingApprovalId':'DEV-PERSISTENT-011','standingTargetFingerprint':'e'*64,'standingTaskFingerprint':'f'*64,'ready':True}
  r['approvedBuildReceipt']=receipt
  current={'approval_id':'DEV-PERSISTENT-011','target_fingerprint':'e'*64,'task_fingerprint':'f'*64,'manifest':{'policy':{'ordinaryDevelopment':ORDINARY_DEVELOPMENT_POLICY}}}
  return r,p,receipt,current

 def test_unconsented_receipt_is_denied(self):
  r,p,receipt,_=self.receipt();r.pop('approvedBuildFingerprint')
  with patch('product_intake.reviewed_plan',return_value=(r,p)):
   with self.assertRaisesRegex(SafetyError,'authenticated Approve & Build'):
    product_intake._approved_receipt(None,r['id'],p['fingerprint'],receipt['proposalFingerprint'])

 def test_two_exact_phases_admit_once_and_replay_without_duplicates(self):
  r,p,receipt,current=self.receipt();engine=FakeEngine()
  with patch('product_intake._approved_receipt',return_value=(r,p,receipt)),patch('standing_activation.verify_armed',return_value=current),patch('product_intake.validate_queue'),patch('development.DevEngine.policy'):
   first=product_intake._admit_project_policy_locked(engine,r['id'],p['fingerprint'],receipt['proposalFingerprint'])
   self.assertEqual(first['taskIds'],receipt['taskIds']);self.assertFalse(first['deduplicated'])
   self.assertEqual(engine.data['derived_tasks'][receipt['taskIds'][1]]['dependencies'],[receipt['taskIds'][0]])
   second=product_intake._admit_project_policy_locked(engine,r['id'],p['fingerprint'],receipt['proposalFingerprint'])
   self.assertTrue(second['deduplicated']);self.assertEqual(len(engine.data['derived_tasks']),2)

 def test_changed_phase_fingerprint_or_scope_is_denied(self):
  r,p,receipt,current=self.receipt();engine=FakeEngine()
  receipt['projectTasks'][0]['development']['writable_paths'].append('src/app/actions/leagues.ts')
  with patch('product_intake._approved_receipt',return_value=(r,p,receipt)),patch('standing_activation.verify_armed',return_value=current),patch('product_intake.validate_queue'),patch('development.DevEngine.policy'):
   with self.assertRaises(SafetyError):product_intake._admit_project_policy_locked(engine,r['id'],p['fingerprint'],receipt['proposalFingerprint'])
   self.assertEqual(engine.data['derived_tasks'],{})

 def test_mixed_existing_and_new_phase_uses_exact_canonical_grant(self):
  r,p,receipt,current=self.receipt();engine=FakeEngine();canonical=receipt['projectTasks'][0].copy();canonical['id']='APP-BATCH-B1-003';canonical.pop('project_policy',None)
  engine.canonical=[canonical];canonical_fp=task_fingerprint(canonical)
  p['phases'][0]['existingTaskIds']=[canonical['id']]
  receipt['projectTasks']=receipt['projectTasks'][1:]
  receipt['projectTaskFingerprints'].pop(receipt['taskIds'][0]);receipt['taskIds'][0]=canonical['id']
  receipt['projectTasks'][0]['dependencies']=[canonical['id']]
  binding={'policy_fingerprint':receipt['policyFingerprint'],'request_id':r['id'],'request_revision':r['revision'],'plan_fingerprint':p['fingerprint'],'proposal_fingerprint':receipt['proposalFingerprint']}
  receipt['projectTaskFingerprints'][receipt['taskIds'][1]]=task_fingerprint({**receipt['projectTasks'][0],'project_policy':binding})
  receipt['taskFingerprints']={canonical['id']:canonical_fp}
  grant={'tasks':{canonical['id']:{'task_fingerprint':canonical_fp,'development':canonical['development']}}}
  with patch('product_intake._approved_receipt',return_value=(r,p,receipt)),patch('standing_activation.verify_armed',return_value=current),patch('product_intake.validate_queue'),patch('product_intake.read_json',return_value=grant),patch('development.DevEngine.policy'):
   result=product_intake._admit_project_policy_locked(engine,r['id'],p['fingerprint'],receipt['proposalFingerprint'])
   self.assertEqual(result['taskIds'],receipt['taskIds']);self.assertEqual(len(engine.data['derived_tasks']),1)
   self.assertEqual(engine.data['derived_tasks'][receipt['taskIds'][1]]['dependencies'],[canonical['id']])
   replay=product_intake._admit_project_policy_locked(engine,r['id'],p['fingerprint'],receipt['proposalFingerprint'])
   self.assertTrue(replay['deduplicated'])

 def test_new_component_is_bound_and_existing_component_cannot_be_reclaimed_as_new(self):
  r,p,receipt,current=self.receipt();engine=FakeEngine();name='src/components/product-phase-fixture.tsx'
  self.assertFalse((engine.owner_root/name).exists())
  phase=p['phases'][1];phase['sourceFiles']=[];phase['newFiles']=[name]
  spec=receipt['projectTasks'][1];spec['development']['writable_paths']=sorted([name,phase['testFiles'][0]])
  binding={'policy_fingerprint':receipt['policyFingerprint'],'request_id':r['id'],'request_revision':r['revision'],'plan_fingerprint':p['fingerprint'],'proposal_fingerprint':receipt['proposalFingerprint']}
  receipt['projectTaskFingerprints'][spec['id']]=task_fingerprint({**spec,'project_policy':binding})
  with patch('product_intake._approved_receipt',return_value=(r,p,receipt)),patch('standing_activation.verify_armed',return_value=current),patch('product_intake.validate_queue'),patch('development.DevEngine.policy'):
   result=product_intake._admit_project_policy_locked(engine,r['id'],p['fingerprint'],receipt['proposalFingerprint'])
   self.assertEqual(result['taskIds'],receipt['taskIds'])
   phase['newFiles']=['src/components/league-sport-tabs.tsx']
   with self.assertRaisesRegex(SafetyError,'already exists'):
    product_intake._admit_project_policy_locked(FakeEngine(),r['id'],p['fingerprint'],receipt['proposalFingerprint'])


if __name__=='__main__':unittest.main()
