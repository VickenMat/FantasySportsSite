"""Shared isolated fixtures; importing this module creates no runtime records."""
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import uuid
import unittest
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/automation'))
sys.path.insert(0,str(ROOT/'tests/automation'))
import test_development as base
from engine import atomic_json

class ProductFixture(unittest.TestCase):
 setUpBase=base.DevelopmentTests.setUp
 tearDown=base.DevelopmentTests.tearDown
 git=base.DevelopmentTests.git
 task=base.DevelopmentTests.task
 set_tasks=base.DevelopmentTests.set_tasks
 def setUp(self):
  self.setUpBase()
  self.source_name='src/server/product_fixture.py';self.source=self.root/self.source_name
  self.source.parent.mkdir(parents=True);self.source.write_text('assert True\n')
  parent=self.task('A');parent['description']='Original parent requirements must survive.'
  parent['acceptance_criteria']=['Retain original acceptance requirement']
  parent['development']['writable_paths']=[self.source_name];parent['development']['checks']=[{'kind':'python_script','path':self.source_name}]
  self.set_tasks([parent]);self.parent=parent
  self.store=self.dev.runtime/'control-center/control.sqlite';self.store.parent.mkdir(parents=True)
  with sqlite3.connect(self.store)as db:db.execute('CREATE TABLE cc_product_requests(id TEXT PRIMARY KEY,record TEXT NOT NULL)')
  self.request_id=str(uuid.uuid4());self.request=self.record();self.save_request()
 def prepare_metadata_base(self):
  self.git('add','--',self.source_name,'docs/automation');self.git('commit','-qm','Fixture synchronized base')
  self.git('remote','add','origin','https://github.com/VickenMat/FantasySportsSite.git')
  self.git('update-ref','refs/remotes/origin/main','HEAD')
  self.metadata_tip=self.git('rev-parse','HEAD').decode().strip()
 def fake_exact_metadata_push(self,engine,commit):
  self.assertEqual(commit,self.git('rev-parse','HEAD').decode().strip())
  self.metadata_tip=commit
  self.git('update-ref','refs/remotes/origin/main',commit)
 def record(self):
  p={'id':str(uuid.uuid4()),'requestRevision':1,'method':'synthetic_repository_fixture','implementationFiles':[self.source_name],
     'contextFiles':[{'path':self.source_name,'sha256':hashlib.sha256(self.source.read_bytes()).hexdigest()}],
     'acceptanceCriteria':['Retain café and Unicode content without changing authority.'],
     'authority':{'status':'within_existing_exact_grant','parentTaskIds':['A'],'reason':'SYNTHETIC fixture authority only'}}
  p['fingerprint']=self.plan_hash(p)
  return {'id':self.request_id,'revision':1,'title':'Scoped synthetic fixture','category':'minor_change','expectedBehavior':'A harmless constant remains tested.',
          'description':'Synthetic request; no real owner or model authorization.', 'plans':[p],'approvedPlanFingerprint':p['fingerprint'],'thread':[],'analysisRequested':True}
 def plan_hash(self,p):return hashlib.sha256(json.dumps({k:v for k,v in p.items()if k not in {'id','fingerprint'}},sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
 def rebind_plan(self):
  p=self.request['plans'][0];p['fingerprint']=self.plan_hash(p);self.request['approvedPlanFingerprint']=p['fingerprint'];self.save_request();return p
 def save_request(self):
  with sqlite3.connect(self.store)as db:db.execute('INSERT OR REPLACE INTO cc_product_requests VALUES(?,?)',(self.request_id,json.dumps(self.request)))
