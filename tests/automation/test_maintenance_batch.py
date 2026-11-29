"""Actual exact registration and supported-profile boundaries, without execution."""
import json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'scripts/automation'))
from engine import Engine,task_fingerprint,RESTRICTED,PROHIBITED
from development import validate_development,safe_output

class RegisteredBatchTests(unittest.TestCase):
 def setUp(self):
  self.batch=json.loads((ROOT/'docs/automation/MAINTENANCE_BATCH.json').read_text());self.queue=json.loads((ROOT/'docs/automation/TASK_QUEUE.json').read_text());self.grants=json.loads((ROOT/'docs/automation/DEVELOPMENT_TASKS.json').read_text())['tasks'];self.items={x['id']:x for x in self.batch['items']};self.tasks={t['id']:t for t in self.queue['tasks'] if t['id'] in self.items}
 def test_all17_registered_with_exactly10_supported_phases(self):
  self.assertEqual(len(self.tasks),17);executable=[t for t in self.tasks.values() if t['execution_kind']=='writable_implementation'];self.assertEqual(len(executable),10)
  for t in executable:
   self.assertEqual(validate_development(t['development']),t['development']);self.assertEqual(self.grants[t['id']],{'task_fingerprint':task_fingerprint(t),'development':t['development']});self.assertEqual(t['dependencies'],[]);self.assertFalse(set(t['authorization_scope']['actions'])&(RESTRICTED|PROHIBITED))
 def test_unsupported_acceptance_is_explicitly_held_not_silently_weakened(self):
  held=[t for t in self.tasks.values() if t['execution_kind']!='writable_implementation'];self.assertEqual(len(held),7)
  for t in held:
   self.assertEqual(t['status'],'blocked');self.assertEqual(t['blocker_classification'],'TRUSTED_DB_BROWSER_EXECUTION_PROFILE_UNAVAILABLE');self.assertNotIn(t['id'],self.grants);self.assertFalse(self.items[t['id']]['newOwnerProductDecisionRequired'])
 def test_fixed_document_checks_are_not_model_writable(self):
  for t in self.tasks.values():
   for check in t.get('development',{}).get('checks',[]):
    self.assertTrue((ROOT/check['path']).is_file() or check['kind']=='vitest_unit')
    if check['path'].startswith('tests/maintenance/'):
     self.assertNotIn(check['path'],t['development']['writable_paths']);self.assertNotIn('tests/maintenance/_document_contracts.py',t['development']['writable_paths'])
 def test_no_data_writes_protected_changes_or_counter_reset_actions(self):
  for t in self.tasks.values():
   for path in t.get('development',{}).get('writable_paths',[]):self.assertEqual(safe_output(path),path);self.assertFalse(path.startswith(('data/','prisma/','src/scoring/','.automation/')))
   self.assertEqual(t['attempt_count'],0) # New definitions only; no private history is touched.
  self.assertEqual(self.batch['additionalSpendingUsd'],0)
 def test_security_and_finance_first_without_historical_dependencies(self):
  tasks=sorted((t for t in self.tasks.values() if t['execution_kind']=='writable_implementation'),key=lambda t:t['priority']);self.assertEqual([t['id'] for t in tasks[:2]],['APP-AUTH-005','APP-FIN-008']);self.assertTrue(all(not t['dependencies'] for t in tasks))
