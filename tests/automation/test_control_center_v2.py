import datetime as dt
import json
from pathlib import Path
import sys
import unittest
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts/automation'))
import test_development as fixtures
from engine import atomic_json,now,stamp,SafetyError
from control_center_v2 import local_budget,worktrees,cleanup_proposal,authorization

class V2InspectionTests(unittest.TestCase):
 setUp=fixtures.DevelopmentTests.setUp
 tearDown=fixtures.DevelopmentTests.tearDown
 git=fixtures.DevelopmentTests.git
 task=fixtures.DevelopmentTests.task
 set_tasks=fixtures.DevelopmentTests.set_tasks
 def test_budget_expiration_is_timestamp_based_and_unknown_conservative(self):
  state=self.dev.state();state['executions']=[stamp(now()-dt.timedelta(hours=25)),stamp(now()-dt.timedelta(hours=2))];self.dev.save(state);value=local_budget(self.dev);self.assertEqual(value['used'],1);self.assertEqual(value['available'],15);self.assertEqual(len(self.dev.state()['executions']),2)
  state['executions'].append('unknown');self.dev.save(state);self.assertIsNone(local_budget(self.dev)['available']);self.assertEqual(local_budget(self.dev)['unknownReservationTimestamps'],1)
 def test_current_policy_does_not_activate_proposed_expansion(self):
  value=authorization();self.assertFalse(value['proposed']['active']);self.assertFalse(value['scopeExpanded']);self.assertTrue(any('paid API' in x for x in value['current']['prohibited']))
 def test_worktrees_preserve_dirty_unmerged_or_unreviewed_attempts(self):
  task=self.task('A');tree=self.dev.worktree_create(task,{'attempt_count':1});(tree/'examples/A.py').write_text('unverified')
  items=worktrees(self.dev)['items'];owned=next(x for x in items if x['taskId']=='A');self.assertTrue(owned['dirty']);self.assertFalse(owned['safeToRemove']);self.assertFalse(owned['cleanupExecutionSupported']);self.assertTrue(owned['baseCommit']);self.assertTrue(owned['createdAt'])
  result=cleanup_proposal(self.dev,'A');self.assertFalse(result['removed']);self.assertTrue(tree.exists());self.assertEqual((tree/'examples/A.py').read_text(),'unverified')
 def test_primary_worktree_is_never_cleanup_candidate(self):
  primary=next(x for x in worktrees(self.dev)['items'] if x['primary']);self.assertFalse(primary['safeToRemove'])

 def test_reserving_after_expiration_preserves_history(self):
  state=self.dev.state();old=stamp(now()-dt.timedelta(hours=25));state['executions']=[old];self.dev.save(state)
  self.dev.reserve_model(state)
  retained=self.dev.state()['executions'];self.assertEqual(len(retained),2);self.assertEqual(retained[0],old);self.assertEqual(local_budget(self.dev)['used'],1)
