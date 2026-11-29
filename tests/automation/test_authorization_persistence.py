"""Exact owner authorization publication in disposable local repositories."""
import copy,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts/automation'))
from engine import Engine,SafetyError,BusyError,atomic_json,stamp
import authorization_persistence as persistence

class AuthorizationPersistenceTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.repo=self.root/'repo';self.repo.mkdir();self.remote=self.root/'remote.git'
  subprocess.run(['/usr/bin/git','init','--bare','--quiet',str(self.remote)],check=True)
  subprocess.run(['/usr/bin/git','init','--quiet','-b','main'],cwd=self.repo,check=True)
  self.path=self.repo/persistence.QUEUE;self.path.parent.mkdir(parents=True)
  self.original={'version':1,'approvals':[{'id':'DEV-PERSISTENT-001','status':'pending','decision':None,'scope':['enable_unattended'],'target_fingerprint':'a'*64,'task_fingerprint':'b'*64,'expires_at':None}]}
  atomic_json(self.path,self.original);(self.repo/'.gitignore').write_text('.automation/\n');self.git('add','.');self.git('-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','base');self.git('remote','add','origin',str(self.remote));self.git('push','-q','-u','origin','main');self.engine=Engine(self.repo)
 def tearDown(self):self.temp.cleanup()
 def git(self,*args):return subprocess.run(['/usr/bin/git',*args],cwd=self.repo,check=True,capture_output=True).stdout.decode().strip()
 def approve(self):
  base=persistence.require_clean_base(self.engine);before=copy.deepcopy(self.engine.approvals());after=copy.deepcopy(before);after['approvals'][0].update(status='approved',duration='until_revoked',decision={'actor_kind':'human','actor':'project_owner','recorded_at':stamp()});atomic_json(self.path,after)
  return persistence.persist(self.engine,base,before,'DEV-PERSISTENT-001','approve')
 def test_approval_commits_and_pushes_only_exact_queue_and_keeps_checkout_clean(self):
  result=self.approve();self.assertFalse(result['pushPending']);self.assertEqual(self.git('status','--porcelain'),'');self.assertEqual(self.git('rev-parse','HEAD'),self.git('rev-parse','refs/remotes/origin/main'))
  self.assertEqual(json.loads(self.git('show','HEAD:'+persistence.QUEUE)),self.engine.approvals())
 def test_unrelated_owner_change_prevents_decision_without_commit(self):
  (self.repo/'owner.txt').write_text('retain');before=self.engine.approvals()
  with self.assertRaises(SafetyError):persistence.require_clean_base(self.engine)
  self.assertEqual(self.engine.approvals(),before);self.assertTrue((self.repo/'owner.txt').exists())
 def test_extra_queue_mutation_is_rejected_without_commit(self):
  base=persistence.require_clean_base(self.engine);before=copy.deepcopy(self.engine.approvals());after=copy.deepcopy(before);after['approvals'][0]['status']='approved';after['approvals'][0]['scope']=['expanded'];atomic_json(self.path,after)
  with self.assertRaises(SafetyError):persistence.persist(self.engine,base,before,'DEV-PERSISTENT-001','approve')
  self.assertEqual(self.git('rev-parse','HEAD'),base)
 def test_push_failure_retains_clean_commit_and_exact_retry(self):
  original=self.engine.git
  def fail(*args,**kwargs):
   if 'push' in args:raise SafetyError('offline')
   return original(*args,**kwargs)
  with mock.patch.object(self.engine,'git',side_effect=fail):result=self.approve()
  self.assertTrue(result['pushPending']);self.assertEqual(self.git('status','--porcelain'),'');self.assertEqual(self.engine.state(),{'version':1,'tasks':{},'executions':[]})
  recovered=persistence.retry_push(self.engine);self.assertFalse(recovered['pushPending']);self.assertEqual(self.git('rev-parse','HEAD'),self.git('rev-parse','refs/remotes/origin/main'))
 def test_revocation_preserves_decision_and_history(self):
  self.approve();base=persistence.require_clean_base(self.engine);before=copy.deepcopy(self.engine.approvals());after=copy.deepcopy(before);after['approvals'][0].update(status='revoked',revoked_at=stamp(),revoked_by='project_owner',revocation_reason='Explicit owner revocation');atomic_json(self.path,after)
  result=persistence.persist(self.engine,base,before,'DEV-PERSISTENT-001','revoke');self.assertFalse(result['pushPending']);self.assertEqual(self.engine.approvals()['approvals'][0]['decision'],before['approvals'][0]['decision'])
 def test_successor_proposal_commits_queue_task_and_manifest_without_grant(self):
  base=persistence.require_clean_base(self.engine);before=copy.deepcopy(self.engine.approvals());after=copy.deepcopy(before)
  after['approvals'].append({'id':'DEV-PERSISTENT-002','status':'pending','decision':None,'scope':['enable_unattended'],'target_fingerprint':'c'*64,'task_fingerprint':'d'*64,'expires_at':None})
  atomic_json(self.path,after);task=self.repo/persistence.TASKS;task.write_text('{"version":1,"tasks":[]}')
  manifest='docs/automation/PERSISTENT_ACTIVATION_MANIFEST-002.json';file=self.repo/manifest;file.write_text('{"version":1}')
  result=persistence.persist(self.engine,base,before,'DEV-PERSISTENT-002','prepare',(persistence.QUEUE,persistence.TASKS,manifest))
  self.assertFalse(result['pushPending']);self.assertEqual(self.git('status','--porcelain'),'');self.assertEqual(self.engine.approvals()['approvals'][-1]['status'],'pending')
 def test_commit_failure_is_recoverable_without_manual_git(self):
  original=self.engine.git
  def fail(*args,**kwargs):
   if 'commit' in args:raise SafetyError('synthetic commit failure')
   return original(*args,**kwargs)
  with mock.patch.object(self.engine,'git',side_effect=fail):
   base=persistence.require_clean_base(self.engine);before=copy.deepcopy(self.engine.approvals());after=copy.deepcopy(before);after['approvals'][0].update(status='rejected',decision={'actor_kind':'human','actor':'project_owner','recorded_at':stamp()});atomic_json(self.path,after)
   with self.assertRaises(SafetyError):persistence.persist(self.engine,base,before,'DEV-PERSISTENT-001','reject')
  self.assertIsNone(persistence.pending(self.engine)['commit']);self.assertTrue(persistence.pending(self.engine)['push_pending'])
  recovered=persistence.retry_commit(self.engine);self.assertFalse(recovered['pushPending']);self.assertEqual(self.git('status','--porcelain'),'')
 def test_existing_review_rebinding_preserves_other_decisions(self):
  base=persistence.require_clean_base(self.engine);before=copy.deepcopy(self.engine.approvals());after=copy.deepcopy(before)
  after['approvals'][0]['target_fingerprint']='c'*64;after['approvals'][0]['task_fingerprint']='d'*64
  atomic_json(self.path,after);task=self.repo/persistence.TASKS;task.write_text('{"version":1,"tasks":[]}')
  manifest='docs/automation/PERSISTENT_ACTIVATION_MANIFEST.json';(self.repo/manifest).write_text('{"version":1}')
  result=persistence.persist(self.engine,base,before,'DEV-PERSISTENT-001','prepare_existing',(persistence.QUEUE,persistence.TASKS,manifest))
  self.assertFalse(result['pushPending']);self.assertEqual(self.git('status','--porcelain'),'')
 def test_active_controller_lease_refuses_owner_decision_before_queue_write(self):
  import importlib.util
  bridge_path=Path(__file__).resolve().parents[2]/'control-center/bridge.py';spec=importlib.util.spec_from_file_location('lease_bridge',bridge_path);bridge=importlib.util.module_from_spec(spec);spec.loader.exec_module(bridge)
  before=copy.deepcopy(self.engine.approvals())
  with self.engine.lock():
   with self.assertRaises(BusyError):bridge.control(self.repo,{'action':'reject','approvalId':'DEV-PERSISTENT-001','targetFingerprint':'a'*64,'taskFingerprint':'b'*64,'confirmed':True})
  self.assertEqual(self.engine.approvals(),before);self.assertEqual(self.git('status','--porcelain'),'')

if __name__=='__main__':unittest.main()
