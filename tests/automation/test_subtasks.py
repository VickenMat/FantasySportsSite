"""Isolated inheritance/resource fixtures; no real task creation or model calls."""
import copy
import datetime as dt
import json
from pathlib import Path
import sys
import unittest
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts/automation'))
import test_development as fixtures
from engine import SafetyError,atomic_json,stamp,now,task_fingerprint
import subtasks

class SubtaskTests(unittest.TestCase):
 setUp=fixtures.DevelopmentTests.setUp;tearDown=fixtures.DevelopmentTests.tearDown;git=fixtures.DevelopmentTests.git;task=fixtures.DevelopmentTests.task;set_tasks=fixtures.DevelopmentTests.set_tasks
 def spec(self,**changes):
  t=self.task('A');return {'title':'Bounded implementation','description':'Exact inherited harmless implementation','assigned_role':t['assigned_role'],'expected_deliverable':'Reviewed ordinary code','acceptance_criteria':['No evidence acceptance'],'dependencies':[],'actions':t['authorization_scope']['actions'],'development':copy.deepcopy(t['development']),'required':True,**changes}
 def create(self,spec=None):
  with mock.patch('standing_activation.verify_subtasks',return_value={'target_fingerprint':'a'*64}):return subtasks.create(self.dev,'A',spec or self.spec())['task']
 def test_default_is_inactive_and_never_changes_canonical_state(self):
  before=self.dev.state()
  with self.assertRaises(SafetyError):subtasks.create(self.dev,'A',self.spec())
  self.assertEqual(self.dev.state(),before)
 def test_create_deduplicates_in_existing_state_not_second_queue(self):
  first=self.create();second=self.create();self.assertEqual(first,second);self.assertEqual(len(self.dev.queue()['tasks']),2);self.assertEqual(len(self.dev.state()['subtask_events']),3);self.assertNotIn('derived_tasks',json.loads(self.queue.read_text()))
  with mock.patch('standing_activation.verify_subtasks',return_value={}):self.assertEqual(subtasks.authorize_child(self.dev,first),first['development'])
 def test_path_dataset_action_check_role_budget_expansion_rejected(self):
  for kind in ['path','dataset','action','check','role','model','local','product']:
   spec=self.spec()
   if kind=='path':spec['development']['writable_paths']=['examples/outside.py']
   elif kind=='dataset':spec['development']['datasets']=[{'path':'data/new.parquet','sha256':'a'*64}]
   elif kind=='action':spec['actions']+=['restricted_provider']
   elif kind=='check':spec['development']['checks']=[{'kind':'python_script','path':'examples/new.py'}]
   elif kind=='role':spec['assigned_role']='operations_engineer'
   elif kind=='model':spec['development']['model_seconds']+=1
   elif kind=='local':spec['development']['test_seconds']+=1
   else:spec['actions']+=['change_gameplay']
   with self.subTest(kind=kind),self.assertRaises(SafetyError):self.create(spec)
 def test_depth_and_exhausted_parent_do_not_allow_replacements(self):
  child=self.create()
  with self.assertRaises(SafetyError):subtasks.validate_child(self.dev,child,self.spec())
  state=self.dev.state();state['tasks']['A']={'status':'ready','attempt_count':3};self.dev.save(state)
  with self.assertRaises(SafetyError):self.create(self.spec(title='Replacement'))
 def test_inherited_blocked_dependency_cannot_be_omitted(self):
  a=self.task('A',dependencies=['B']);b=self.task('B',status='blocked');self.set_tasks([a,b])
  with self.assertRaises(SafetyError):self.create()
  child=self.create(self.spec(dependencies=['B']));self.assertEqual(child['dependencies'],['B']);self.assertNotIn(child['id'],[x['id'] for x in self.dev.ready(self.dev.queue(),self.dev.state())])
 def test_failed_child_and_global_count_do_not_allow_unbounded_growth(self):
  c=self.create();state=self.dev.state();state['tasks'][c['id']]={'status':'failed','attempt_count':1};self.dev.save(state)
  with self.assertRaises(SafetyError):self.create(self.spec(title='Evade'))
  state['tasks'].clear();self.dev.save(state)
  for i in range(3):self.create(self.spec(title='Part '+str(i)))
  with self.assertRaises(SafetyError):self.create(self.spec(title='Fifth'))
 def test_cycle_is_rejected_before_any_persistence(self):
  child=self.create();state=self.dev.state();second=copy.deepcopy(child);second['id']='cycle';second['dependencies']=[child['id']];state['derived_tasks']['cycle']=second;state['derived_tasks'][child['id']]['dependencies']=['cycle']
  self.dev.save(state)
  with self.assertRaises(SafetyError):self.dev.queue()
 def test_definition_parent_and_receipt_tampering_rejected(self):
  child=self.create();changed=copy.deepcopy(child);changed['description']='Changed authority'
  with mock.patch('standing_activation.verify_subtasks',return_value={}),self.assertRaises(SafetyError):subtasks.authorize_child(self.dev,changed)
 def test_required_acceptance_blocks_parent_optional_does_not(self):
  child=self.create();self.assertFalse(subtasks.required_complete(self.dev,'A'));state=self.dev.state();state['tasks'][child['id']]={'status':'completed','verification':{'reviewer_distinct':True}};self.dev.save(state);self.assertTrue(subtasks.required_complete(self.dev,'A'))
  self.create(self.spec(title='Optional',required=False));self.assertTrue(subtasks.required_complete(self.dev,'A'))
 def test_family_attempts_include_parent_and_siblings(self):
  c=self.create();state=self.dev.state();state['tasks']['A']={'attempt_count':2,'status':'ready'};state['tasks'][c['id']]={'attempt_count':1,'status':'completed'};self.dev.save(state)
  with self.assertRaises(SafetyError):subtasks.assert_admission(self.dev,self.task('A'))
 def test_shared_launch_and_seconds_cap_is_reserved_before_execution(self):
  c=self.create();state=self.dev.state();parent=self.task('A');cap=subtasks.envelope(parent);state['family_resource_reservations']={'A':[{'runId':'used','model':True,'seconds':cap['modelSeconds']}]}
  with self.assertRaises(SafetyError):subtasks.reserve_resources(self.dev,c,state,'implementation','new')
  state['family_resource_reservations']={'A':[{'runId':'used','model':False,'seconds':cap['localSeconds']}]}
  with self.assertRaises(SafetyError):subtasks.reserve_resources(self.dev,c,state,'testing','new')
 def test_previous_attempts_and_expired_reservations_remain_untouched(self):
  state=self.dev.state();state['executions']=[stamp(now()-dt.timedelta(days=2))];state['tasks']['A']={'status':'ready','attempt_count':1,'execution_history':[{'run_id':'old','phase':'implementation'}]};self.dev.save(state);self.create();after=self.dev.state();self.assertEqual(after['executions'],state['executions']);self.assertEqual(after['tasks'],state['tasks']);self.assertEqual(after['family_local_baselines']['A'],60)

 def test_first_child_cannot_evade_exhausted_root(self):
  state=self.dev.state();state['tasks']['A']={'status':'ready','attempt_count':3};self.dev.save(state)
  with self.assertRaises(SafetyError):self.create()
  self.assertFalse(self.dev.state().get('derived_tasks'))

 def test_marked_specialists_cannot_create_even_if_runtime_verifier_were_mocked(self):
  with mock.patch.dict('os.environ',{'AUTOMATION_AGENT_CONTEXT':'1'}),mock.patch('standing_activation.verify_subtasks',return_value={'target_fingerprint':'a'*64}),self.assertRaises(SafetyError):subtasks.create(self.dev,'A',self.spec())
  self.assertFalse(self.dev.state().get('derived_tasks'))

 def test_equivalent_whitespace_and_criteria_order_deduplicate_locally(self):
  first=self.create(self.spec(acceptance_criteria=['One','Two']))
  second=self.create(self.spec(title='Bounded   implementation',acceptance_criteria=['Two','One']))
  self.assertEqual(first['id'],second['id']);self.assertEqual(len(self.dev.state()['derived_tasks']),1)

 def test_bounded_json_and_explicit_criteria_lists_required(self):
  for spec in [self.spec(acceptance_criteria='Not a list'),self.spec(description='x'*70000),self.spec(actions='implement')]:
   with self.assertRaises(SafetyError):self.create(spec)
  self.assertFalse(self.dev.state().get('derived_tasks'))
