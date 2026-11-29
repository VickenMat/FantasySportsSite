"""Parent requirements are context, not expanded child permissions."""
import copy
from test_product_support import ProductFixture
from engine import SafetyError,task_fingerprint
from context_package import prepare

class ContextTests(ProductFixture):
 def child(self):
  value=copy.deepcopy(self.parent);value.update(id='SUB-A-fixture',description='Narrow child intent',acceptance_criteria=['Child-only added criterion'],subtask={'parent_id':'A'})
  return value
 def test_parent_requirements_and_fingerprint_survive_child_narrowing(self):
  child=self.child();value,receipt=prepare(self.dev,child,self.root,'implementation','context-fixture',[],[])
  parent=value['inherited_parent_requirements']
  self.assertEqual(parent['description'],self.parent['description']);self.assertEqual(parent['acceptance_criteria'],self.parent['acceptance_criteria']);self.assertEqual(parent['fingerprint'],task_fingerprint(self.parent))
  self.assertEqual(value['permitted_outputs'],child['development']['writable_paths'])
  self.assertIn('$0',value['authorization_boundaries']);self.assertIn('56 V9',value['authorization_boundaries'])
  self.assertFalse(receipt['unchangedReviewReused'])
 def test_missing_parent_and_escaped_source_are_rejected(self):
  child=self.child();child['subtask']['parent_id']='not-present'
  with self.assertRaisesRegex(SafetyError,'parent context'):prepare(self.dev,child,self.root,'review','missing',[],[])
  outside=self.root.parent/'outside.py';outside.write_text('private fixture')
  self.source.unlink();self.source.symlink_to(outside)
  with self.assertRaisesRegex(SafetyError,'context source'):prepare(self.dev,self.parent,self.root,'review','symlink',[],[])
