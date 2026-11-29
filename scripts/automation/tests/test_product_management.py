"""Managed planner tests: synthetic executor only; no actual Codex/account calls."""
import json
from pathlib import Path
import shutil
import sqlite3
from unittest import mock
from test_product_support import ProductFixture
from engine import SafetyError,atomic_json
import product_management as management

class PlannerTests(ProductFixture):
 def setUp(self):super().setUp();self.snapshots=[]
 def tearDown(self):
  for path in self.snapshots:shutil.rmtree(path,ignore_errors=True)
  super().tearDown()
 def executor(self,task,snapshot,files,run_id,*args):
  self.snapshots.append(snapshot)
  value=json.loads((snapshot/'product-request.json').read_text())
  self.assertNotIn('attachments',value);self.assertEqual(task['execution_kind'],'read_only_review')
  self.assertFalse(any(action in task['authorization_scope']['actions'] for action in ['implement','git_commit']))
  result=self.dev.runtime/'runs'/run_id/'last-message.json'
  atomic_json(result,{'summary':'Synthetic bounded plan','findings':['Keep exact current source scope'],'requires_owner_decision':True,'recommended_next_step':'Owner reviews the plan; no execution permission inferred.','reviewed_files':files})
  return {'success':True,'result_path':str(result)}
 def run_planner(self,executor=None):
  with mock.patch('standing_activation.runtime_guard',return_value={'synthetic':True}),mock.patch('development.DevEngine.quota_check'):
   return management.plan_pending(self.dev,executor or self.executor)
 def test_owner_pause_prevents_any_inference_reservation_or_request_claim(self):
  atomic_json(self.dev.control_path,{'version':1,'mode':'paused'})
  atomic_json(self.dev.runtime/'workspace/lifecycle.json',{'ownerPause':True,'drain':False})
  executor=mock.Mock()
  with mock.patch('standing_activation.verify_armed',return_value={'synthetic':True}),mock.patch('development.DevEngine.quota_check')as quota:
   with self.assertRaisesRegex(SafetyError,'Owner pause'):management.plan_pending(self.dev,executor)
  executor.assert_not_called();quota.assert_not_called();self.assertEqual(self.dev.state()['executions'],[])
  with sqlite3.connect(self.store)as db:r=json.loads(db.execute('SELECT record FROM cc_product_requests').fetchone()[0])
  self.assertNotIn('analysisClaimedRevision',r)
 def test_one_explicit_request_creates_one_retained_plan_without_execution_grant(self):
  result=self.run_planner();self.assertEqual(result['executed'],1)
  packet=json.loads((self.dev.runtime/'product-plans'/(self.request_id+'-1.json')).read_text())
  self.assertFalse(packet['executionAuthorityGranted']);self.assertEqual(packet['requestRevision'],1)
  self.assertEqual(len(self.dev.state()['executions']),1)
  self.assertEqual(self.run_planner()['executed'],0);self.assertEqual(len(self.dev.state()['executions']),1)
 def test_context_hash_drift_blocks_before_executor_without_source_or_task_permission_expansion(self):
  self.source.write_text('changed source\n');executor=mock.Mock()
  result=self.run_planner(executor)
  self.assertEqual(result['status'],'blocked');executor.assert_not_called()
  self.assertFalse((self.dev.runtime/'product-plans').exists())
  self.assertEqual(len(self.dev.state()['executions']),1)
  snapshot=list((self.dev.runtime/'snapshots').glob('*.json'))
  self.snapshots.extend(Path(json.loads(p.read_text())['path'])for p in snapshot)
 def test_revision_change_during_analysis_retains_result_without_admission(self):
  def change(*args):
   outcome=self.executor(*args);self.request['revision']=2;self.save_request();return outcome
  result=self.run_planner(change)
  self.assertEqual(result['status'],'blocked');self.assertFalse((self.dev.runtime/'product-plans').exists())
  self.assertTrue(list((self.dev.runtime/'runs').glob('*/last-message.json')))
  self.assertNotIn('product_task_bindings',self.dev.state())
 def test_verification_only_or_unrequested_rows_never_consume_a_model_stage(self):
  for changes in [{'verificationOnly':True},{'verificationOnly':False,'analysisRequested':False}]:
   self.request.update(changes);self.save_request();self.assertEqual(self.run_planner()['executed'],0)
  self.assertEqual(self.dev.state()['executions'],[])
