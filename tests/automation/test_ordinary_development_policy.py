"""Bounded project policy never grants transaction, security or scoring files."""
import sys
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts/automation'))
from development import ORDINARY_DEVELOPMENT_POLICY,ordinary_project_path,verify_project_new_files_absent
from engine import SafetyError,fingerprint,task_fingerprint,review_output_schema,validate_review_result
from engine import Engine,read_json
from maintenance_activation import candidate,review
from standing_activation import recover_consented_build


class OrdinaryDevelopmentPolicyTests(unittest.TestCase):
 def test_exact_ordinary_files_and_unit_checks_are_eligible(self):
  for path in ('src/app/dashboard/page.tsx','src/app/leagues/[id]/players/page.tsx',
               'src/components/player-card.tsx','src/server/current-player-evidence.ts',
               'tests/unit/player-browser.test.ts'):
   self.assertTrue(ordinary_project_path(path),path)

 def test_sensitive_files_and_migrations_are_excluded(self):
  for path in ('src/app/actions/leagues.ts','src/app/api/auth/[...all]/route.ts',
               'src/server/league-administration.ts','src/components/delete-league-form.tsx',
               'src/components/trade-form.tsx','src/workers/recalculate-score.ts',
               'prisma/schema.prisma','control-center/server.ts','control-center/bridge.py',
               'src/server/auth.ts','src/server/transaction.ts','src/app/api/league/route.ts',
               'src/components/league-deletion.tsx','src/components/remove-player.tsx','src/components/purge-history.tsx',
               'tests/unit/auth.test.ts','tests/unit/roster.test.ts'):
   try:self.assertFalse(ordinary_project_path(path),path)
   except SafetyError:pass
  self.assertEqual(ORDINARY_DEVELOPMENT_POLICY['additionalSpendingUsd'],0)
  self.assertEqual(ORDINARY_DEVELOPMENT_POLICY['datasets'],[])

 def test_policy_binding_changes_task_fingerprint_without_changing_legacy_tasks(self):
  task={'id':'APP-PRODUCT-TEST','title':'Test','description':'Test','milestone':'MAINTENANCE',
        'dependencies':[],'assigned_role':'software_engineer','authorization_scope':{'actions':['read_files','implement','run_tests','git_commit','git_push'],'target_fingerprint':None,'approval_id':None},
        'execution_kind':'writable_implementation','expected_deliverable':'Test','acceptance_criteria':['Test']}
  original=task_fingerprint(task)
  task['project_policy']={'policy_fingerprint':fingerprint(ORDINARY_DEVELOPMENT_POLICY),'request_id':'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa','request_revision':1,'plan_fingerprint':'a'*64,'proposal_fingerprint':'b'*64}
  bound=task_fingerprint(task)
  self.assertNotEqual(original,bound)
  task['project_policy']['proposal_fingerprint']='c'*64
  self.assertNotEqual(bound,task_fingerprint(task))

 def test_exact_successor_preserves_prior_grants_and_sixty_four_reservations(self):
  repo=Path(__file__).resolve().parents[2];engine=Engine(repo)
  prior=read_json(repo/review('DEV-PERSISTENT-010')['manifest'])
  proposed=candidate(engine,'DEV-PERSISTENT-011')
  self.assertEqual(proposed['configuration']['daily_model_launch_limit'],64)
  self.assertEqual(proposed['parentGrants'],prior['parentGrants'])
  self.assertEqual(proposed['policy']['ordinaryDevelopment'],ORDINARY_DEVELOPMENT_POLICY)
  self.assertEqual(proposed['scheduler']['sha256'],prior['scheduler']['sha256'])

 def test_product_phases_require_reviewed_sources_and_earlier_dependencies(self):
  task='PMPLAN-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-1';files=['product-request.json','src/app/dashboard/page.tsx']
  self.assertIn('phases',review_output_schema(files,task)['required'])
  phase={'title':'Improve dashboard','kind':'ordinary_application','sourceFiles':['src/app/dashboard/page.tsx'],'newFiles':['src/components/league-summary.tsx'],'testFiles':['tests/unit/dashboard.test.ts'],'dependsOn':[],'existingTaskIds':[],'acceptanceCriteria':['Dashboard loads current league information']}
  result={'task_id':task,'summary':'Plan','reviewed_files':files,'findings':[],'requires_owner_decision':False,'recommended_next_step':'Build','phases':[phase]}
  validate_review_result(result,task,files)
  bad=json.loads(json.dumps(result));bad['phases'][0]['sourceFiles']=['src/app/api/admin/route.ts']
  with self.assertRaises(SafetyError):validate_review_result(bad,task,files)
  bad=json.loads(json.dumps(result));bad['phases'][0]['dependsOn']=[0]
  with self.assertRaises(SafetyError):validate_review_result(bad,task,files)
  bad=json.loads(json.dumps(result));bad['phases'][0]['newFiles']=['src/components/league-deletion.tsx']
  with self.assertRaises(SafetyError):validate_review_result(bad,task,files)
  bad=json.loads(json.dumps(result));bad['phases'][0]['newFiles']=['src/app/api/league/route.ts']
  with self.assertRaises(SafetyError):validate_review_result(bad,task,files)
  bad=json.loads(json.dumps(result));bad['phases'][0]['testFiles']=['tests/unit/nested/dashboard.test.ts']
  with self.assertRaises(SafetyError):validate_review_result(bad,task,files)

 def test_new_file_absence_is_rechecked_before_first_checkout(self):
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory).resolve();name='src/components/league-summary.tsx';target=root/name
   binding={'request_id':'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa','plan_fingerprint':'a'*64,'proposal_fingerprint':'b'*64}
   task={'id':'APP-PRODUCT-CHECK','title':'New component','description':'New component','milestone':'MAINTENANCE','dependencies':[],'assigned_role':'software_engineer','authorization_scope':{'actions':['read_files','implement','run_tests','git_commit','git_push'],'target_fingerprint':None,'approval_id':None},'execution_kind':'writable_implementation','expected_deliverable':'Component','acceptance_criteria':['Check'],'development':{'writable_paths':[name,'tests/unit/league-summary.test.ts']},'project_policy':binding}
   receipt={'taskIds':[task['id']],'projectTaskFingerprints':{task['id']:task_fingerprint(task)}}
   plan={'phases':[{'newFiles':[name]}]}
   class FakeEngine:
    owner_root=root
    def state(self):return {'tasks':{}}
   with patch('product_intake._approved_receipt',return_value=({},plan,receipt)):
    verify_project_new_files_absent(FakeEngine(),task)
    target.parent.mkdir(parents=True);target.write_text('created by another task')
    with self.assertRaises(SafetyError):verify_project_new_files_absent(FakeEngine(),task)

 def test_consented_standing_recovery_replays_pending_decision_with_finite_retries(self):
  import standing_activation as standing
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory);runtime=root/'runtime';(runtime/'workspace').mkdir(parents=True)
   (runtime/'workspace/lifecycle.json').write_text(json.dumps({'ownerPause':True,'purpose':'approved_build_recovery','requestedAt':'2026-03-01T00:00:00+00:00'}))
   receipt={'requestId':'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa','proposalFingerprint':'a'*64,'approvedBuildAt':'2026-02-01T00:00:00+00:00','standingApprovalId':'DEV-PERSISTENT-011','standingTargetFingerprint':'b'*64,'standingTaskFingerprint':'c'*64}
   class FakeEngine:
    owner_root=root
    run_path=runtime/'run.json'
    def __init__(self):self.runtime=runtime;self.events=[]
    def control(self):return {'mode':'paused'}
    def approvals(self):return {'approvals':[{'id':'DEV-PERSISTENT-011','status':'pending','target_fingerprint':'b'*64,'task_fingerprint':'c'*64}]}
    def event(self,*args,**kwargs):self.events.append((args,kwargs))
   engine=FakeEngine()
   with patch('product_intake.pending_approved_builds',return_value=[receipt]),patch('maintenance_activation.plan',return_value={'target_fingerprint':'b'*64,'task_fingerprint':'c'*64}),patch('standing_activation.replay_exact_build_consent',side_effect=[OSError('transient'),{'status':'approved'}]) as replay,patch('authorization_persistence.pending',return_value={}),patch('standing_duration.status',return_value={'active':False}),patch('standing_duration.resume_development',return_value={'resumed':True}) as resume:
    first=recover_consented_build(engine)
    self.assertFalse(first['resumed']);self.assertEqual(replay.call_count,1);resume.assert_not_called()
    second=recover_consented_build(engine)
    self.assertFalse(second['attempted']);self.assertEqual(replay.call_count,1)
    state=read_json(runtime/'consented-build-recovery.json');state['a'*64]['at']='2026-01-01T00:00:00+00:00';(runtime/'consented-build-recovery.json').write_text(json.dumps(state))
    third=recover_consented_build(engine)
    self.assertTrue(third['attempted']);self.assertEqual(replay.call_count,2);resume.assert_called_once()
    state=read_json(runtime/'consented-build-recovery.json');state['a'*64]['at']='2026-01-01T00:00:00+00:00';(runtime/'consented-build-recovery.json').write_text(json.dumps(state))
    (runtime/'workspace/lifecycle.json').write_text(json.dumps({'ownerPause':True,'purpose':'pause','requestedAt':'2026-04-01T00:00:00+00:00'}))
    fourth=recover_consented_build(engine)
    self.assertFalse(fourth['attempted']);self.assertEqual(replay.call_count,2)


if __name__=='__main__':unittest.main()
