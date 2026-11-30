"""Owner intent handoff to the existing canonical task controller, never a grant."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from engine import SafetyError,atomic_json,read_json,stamp,task_fingerprint,fingerprint,validate_queue
from standing_activation import owner

def safe_path(engine,path):
 if path.resolve()!=path or not path.is_relative_to(engine.owner_root):raise SafetyError('Canonical product paths cannot traverse symlinks.')
 cursor=engine.owner_root
 for part in path.relative_to(engine.owner_root).parts:
  cursor=cursor/part
  if cursor.is_symlink():raise SafetyError('Product path has a symlinked ancestor.')
 return path

UUID=re.compile(r'^[a-f0-9-]{36}$')
SENSITIVE_INTENT=re.compile(r'\b(?:delet(?:e|ed|ion|ing)|remov(?:e|ed|al|ing)|purg(?:e|ed|ing)|destroy|erase|drop|truncate|migrat(?:e|ion)|backfill|deploy|production|provider|data rights?|new data source|credential|secret|privileg(?:e|es)|security permissions?|spending|billing|purchase|paid api|top.?up|force.push|v10|m7)\b',re.I)

def request_record(engine,request_id):
 if not isinstance(request_id,str) or not UUID.fullmatch(request_id):raise SafetyError('A valid product request identifier is required.')
 path=safe_path(engine,engine.runtime/'control-center/control.sqlite')
 if path.is_symlink() or not path.is_file():raise SafetyError('Product request store unavailable.')
 with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=3) as db:
  row=db.execute('SELECT record FROM cc_product_requests WHERE id=?',(request_id,)).fetchone()
 if not row or len(row[0].encode())>8*1024*1024:raise SafetyError('Bounded persistent product request required.')
 value=json.loads(row[0])
 if not isinstance(value,dict) or value.get("id")!=request_id:raise SafetyError("Persistent product request identity changed.")
 return value

def reviewed_plan(engine,request_id,plan_fingerprint=None):
 r=request_record(engine,request_id);fp=plan_fingerprint or r.get('approvedPlanFingerprint')
 p=next((p for p in r.get('plans',[]) if p.get('fingerprint')==fp),None)
 if not p or r.get('approvedPlanFingerprint')!=fp or p.get('requestRevision')!=r.get('revision'):raise SafetyError('The exact current owner-reviewed plan is required.')
 try:actual_plan=hashlib.sha256(json.dumps({key:value for key,value in p.items() if key not in {'id','fingerprint'}},sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
 except (TypeError,ValueError,UnicodeError):raise SafetyError('Product plan must have a canonical JSON fingerprint.') from None
 if actual_plan!=fp:raise SafetyError('Product plan contents changed; exact owner review is required.')
 for source in p.get('contextFiles',[]):
  name=source.get('path','');path=safe_path(engine,engine.owner_root/name)
  if not name.startswith(('src/','tests/','control-center/ui/')) or '..' in Path(name).parts or path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(engine.owner_root) or path.stat().st_size>128*1024:raise SafetyError('Planning context escaped its reviewed source scope.')
  with path.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
  if actual!=source['sha256']:raise SafetyError('Affected source changed; prepare a fresh plan.')
 return r,p

def _requirement_summary(r,p):
 return {'version':1,'kind':'OWNER_REQUIREMENTS_PLANNING_REVIEW','requestId':r['id'],'planFingerprint':p['fingerprint'],'requestRevision':r['revision'],'title':r['title'],'category':r['category'],'expectedBehavior':r['expectedBehavior'],'acceptanceCriteria':p['acceptanceCriteria'],'contextFiles':p['contextFiles'],'authorityStatus':p['authority']['status'],'productDecisionApproved':False,'executionAuthorityGranted':False,'restrictedActionsRemainGated':True,'provenance':'Explicit authenticated local owner review of a requirements/design plan; private conversation and attachments excluded.'}

def _publication(engine,request_id):
 r,p=reviewed_plan(engine,request_id)
 if r.get('verificationOnly'):return None
 name='docs/product/accepted/'+r['id']+'-'+p['fingerprint'][:16]+'.json'
 path=safe_path(engine,engine.owner_root/name)
 return name,path,_requirement_summary(r,p)

def _publish_locked(engine,request_id):
 publication=_publication(engine,request_id)
 if not publication:return {'published':False,'verificationOnly':True,'executionAuthorityGranted':False}
 name,path,record=publication;old=read_json(path,{})
 if old and old!=record:raise SafetyError('Prior canonical owner requirement cannot be overwritten.')
 if not old:
  atomic_json(path,record)
  engine.event('product_requirements_published',request_id=request_id,plan_fingerprint=record['planFingerprint'],path=name)
 return {'published':True,'created':not bool(old),'path':name,'executionAuthorityGranted':False}

def publish_requirements(engine,request_id):
 owner()
 with engine.lock():return _publish_locked(engine,request_id)

def _admit_locked(engine,request_id,plan_fingerprint,parent_task_id):
 owner();r,p=reviewed_plan(engine,request_id,plan_fingerprint)
 if r.get('verificationOnly'):raise SafetyError('Verification-only requests never create production execution tasks.')
 if p['authority']['status']!='within_existing_exact_grant' or parent_task_id not in p['authority']['parentTaskIds']:raise SafetyError('A new exact execution scope or restricted product decision must be reviewed first.')
 parent=next((t for t in engine.queue()['tasks'] if t['id']==parent_task_id),None)
 if not parent or parent.get('subtask'):raise SafetyError('An unchanged owner-granted root task is required.')
 paths=p['implementationFiles'];d=parent['development'];allowed=set(d['writable_paths'])
 if not paths or not set(paths).issubset(allowed):raise SafetyError('Request paths exceed the existing exact grant.')
 outputs=sorted(set(paths)|{c['path'] for c in d['checks']})
 if not set(outputs).issubset(allowed):raise SafetyError('Check output authority is not inherited.')
 spec={'title':r['title'],'description':'Owner-reviewed product request '+r['id']+'; exact plan '+p['fingerprint']+'. Preserve the original parent requirements. '+r['expectedBehavior'],'assigned_role':parent['assigned_role'],'expected_deliverable':'Verified implementation of the exact owner-reviewed request, independent review and owner acceptance packet; no scientific or restricted acceptance.','acceptance_criteria':p['acceptanceCriteria'],'dependencies':parent['dependencies'],'actions':parent['authorization_scope']['actions'],'development':{**d,'writable_paths':outputs},'required':True}
 from subtasks import _create_locked
 result=_create_locked(engine,parent_task_id,spec,{'requestId':request_id,'planFingerprint':plan_fingerprint,'requestRevision':r['revision']})
 engine.event('product_task_admitted',request_id=request_id,task_id=result['task']['id'],plan_fingerprint=p['fingerprint'])
 return {'admitted':True,'taskId':result['task']['id'],'status':'queued','deduplicated':result['deduplicated'],'requestId':request_id,'planFingerprint':plan_fingerprint,'requestRevision':r['revision']}

def _approved_receipt(engine,request_id,plan_fingerprint,proposal_fingerprint):
 r,p=reviewed_plan(engine,request_id,plan_fingerprint)
 receipt=r.get('approvedBuildReceipt')
 if not isinstance(receipt,dict) or r.get('approvedBuildFingerprint')!=proposal_fingerprint or receipt.get('proposalFingerprint')!=proposal_fingerprint or receipt.get('requestId')!=request_id or receipt.get('requestRevision')!=r['revision'] or receipt.get('planFingerprint')!=plan_fingerprint or not r.get('approvedBuildAt'):
  raise SafetyError('Exact authenticated Approve & Build consent is required.')
 base={key:value for key,value in receipt.items() if key not in {'proposalFingerprint','projectTaskFingerprint','projectTaskFingerprints'}}
 if fingerprint(base)!=proposal_fingerprint or receipt.get('ready') is not True:raise SafetyError('Prepared product proposal changed after owner consent.')
 return r,p,receipt

def _admit_project_policy_locked(engine,request_id,plan_fingerprint,proposal_fingerprint):
 owner();r,p,receipt=_approved_receipt(engine,request_id,plan_fingerprint,proposal_fingerprint)
 if r.get('verificationOnly') or p.get('method')!='managed_orchestrator' or p['authority']['status'] not in {'within_existing_exact_grant','requires_scope_review'} or p.get('questions') or SENSITIVE_INTENT.search(' '.join(str(r.get(k,'')) for k in ('title','description','expectedBehavior'))):
  raise SafetyError('Project policy cannot admit verification-only, unresolved or sensitive requests.')
 from development import ORDINARY_DEVELOPMENT_POLICY,ordinary_project_path,validate_development,DevEngine
 from standing_activation import verify_armed
 current=verify_armed(engine)
 if receipt.get('standingApprovalId')!=current['approval_id'] or receipt.get('standingTargetFingerprint')!=current['target_fingerprint'] or receipt.get('standingTaskFingerprint')!=current['task_fingerprint'] or current['manifest']['policy'].get('ordinaryDevelopment')!=ORDINARY_DEVELOPMENT_POLICY or receipt.get('policyFingerprint')!=fingerprint(ORDINARY_DEVELOPMENT_POLICY):
  raise SafetyError('Current exact reviewed project policy differs from the owner-approved proposal.')
 phases=p.get('phases')
 binding={'policy_fingerprint':receipt['policyFingerprint'],'request_id':request_id,'request_revision':r['revision'],'plan_fingerprint':plan_fingerprint,'proposal_fingerprint':proposal_fingerprint}
 specs=receipt.get('projectTasks')
 if not isinstance(phases,list) or not 1<=len(phases)<=6 or not isinstance(specs,list):raise SafetyError('Exact bounded project phases required.')
 ids=[phase['existingTaskIds'][0] if isinstance(phase,dict) and isinstance(phase.get('existingTaskIds'),list) and len(phase['existingTaskIds'])==1 else 'APP-PRODUCT-'+request_id.replace('-','')[:12].upper()+'-R'+str(r['revision'])+'-P'+str(i+1) for i,phase in enumerate(phases)]
 derived_ids=[ids[i] for i,phase in enumerate(phases) if isinstance(phase,dict) and phase.get('existingTaskIds')==[]]
 if len(set(ids))!=len(ids) or not derived_ids or len(specs)!=len(derived_ids) or receipt.get('taskIds')!=ids or not isinstance(receipt.get('projectTaskFingerprints'),dict) or set(receipt['projectTaskFingerprints'])!=set(derived_ids):raise SafetyError('Exact prepared phase identifiers required.')
 tasks=[]
 fields={'id','title','description','milestone','priority','dependencies','assigned_role','authorization_scope','execution_kind','expected_deliverable','acceptance_criteria','development','status','attempt_count','last_execution_time','associated_commit','blocker_classification'}
 spec_index=0
 for index,phase in enumerate(phases):
  if not isinstance(phase,dict) or phase.get('kind')!='ordinary_application' or not isinstance(phase.get('existingTaskIds'),list) or len(phase['existingTaskIds'])>1 or not isinstance(phase.get('dependsOn'),list) or any(type(i) is not int or i<0 or i>=index for i in phase['dependsOn']):raise SafetyError('Project phase requires separate reconciliation or owner decision.')
  tests=phase.get('testFiles');sources=phase.get('sourceFiles');new_files=phase.get('newFiles')
  if not isinstance(tests,list) or len(tests)!=1 or not isinstance(sources,list) or not isinstance(new_files,list) or not (sources or new_files) or len(new_files)>4 or not all(any(f.get('path')==path for f in p.get('contextFiles',[])) for path in sources):raise SafetyError('Project phase paths differ from reviewed context.')
  for name in new_files:
   if not isinstance(name,str) or not re.fullmatch(r'src/components/[A-Za-z0-9_-]+\.(?:tsx|css)',name) or not ordinary_project_path(name):raise SafetyError('New component path exceeds ordinary scope.')
   target=safe_path(engine,engine.owner_root/name)
   if target.exists() or target.is_symlink():raise SafetyError('Proposed new component already exists or is linked.')
  if any(set(new_files)&set(prior.get('newFiles',[])) for prior in phases[:index]):raise SafetyError('A new component may be created by only one phase.')
  if any(set([*sources,*new_files,*tests])&set([*prior.get('sourceFiles',[]),*prior.get('newFiles',[]),*prior.get('testFiles',[])]) and prior_index not in phase['dependsOn'] for prior_index,prior in enumerate(phases[:index])):raise SafetyError('Overlapping phase files require an explicit predecessor dependency.')
  if phase['existingTaskIds']:
   canonical=next((t for t in engine.queue()['tasks'] if t['id']==ids[index] and not t.get('project_policy')),None)
   grant=read_json(engine.owner_root/'docs/automation/DEVELOPMENT_TASKS.json',{}).get('tasks',{}).get(ids[index],{})
   if new_files or not canonical or canonical.get('execution_kind')!='writable_implementation' or canonical.get('status') not in {'ready','running','verification','completed'} or grant.get('task_fingerprint')!=task_fingerprint(canonical) or receipt.get('taskFingerprints',{}).get(ids[index])!=grant['task_fingerprint'] or not set([*sources,*tests]).issubset(set(canonical['development']['writable_paths'])):raise SafetyError('Existing phase task lacks exact current canonical grant.')
   continue
  spec=specs[spec_index];spec_index+=1
  if not isinstance(spec,dict) or set(spec)!=fields:raise SafetyError('Complete exact project phase task required.')
  test_path=tests[0];expected_paths=sorted(set([*sources,*new_files,test_path]))
  development=validate_development(spec['development'])
  if len(expected_paths)>ORDINARY_DEVELOPMENT_POLICY['maxFiles'] or development!={'writable_paths':expected_paths,'datasets':[],'checks':[{'kind':'vitest_unit','path':test_path}],'budget_kind':'implementation','model_seconds':min(900,ORDINARY_DEVELOPMENT_POLICY['maxModelSeconds']),'test_seconds':min(600,ORDINARY_DEVELOPMENT_POLICY['maxTestSeconds']),'push':True} or not all(ordinary_project_path(path) for path in expected_paths):raise SafetyError('Project phase exceeds the reviewed ordinary development envelope.')
  if spec['id']!=ids[index] or spec['title']!=phase['title'] or spec['priority']!=r['priority'] or spec['dependencies']!=[ids[i] for i in phase['dependsOn']] or spec['assigned_role']!='software_engineer' or spec['milestone']!='MAINTENANCE' or spec['execution_kind']!='writable_implementation' or spec['authorization_scope']!={'actions':ORDINARY_DEVELOPMENT_POLICY['actions'],'target_fingerprint':None,'approval_id':None} or spec['acceptance_criteria']!=phase['acceptanceCriteria'] or any(spec.get(key)!=value for key,value in {'status':'ready','attempt_count':0,'last_execution_time':None,'associated_commit':None,'blocker_classification':None}.items()):raise SafetyError('Project task identity, role, dependencies or owner criteria changed.')
  task={**spec,'project_policy':binding}
  if task_fingerprint(task)!=receipt['projectTaskFingerprints'][ids[index]]:raise SafetyError('Owner-reviewed exact project task fingerprint changed.')
  tasks.append(task)
 state=engine.state();derived=state.setdefault('derived_tasks',{});bindings=state.setdefault('product_task_bindings',{})
 expected_binding={'requestId':request_id,'requestRevision':r['revision'],'planFingerprint':plan_fingerprint,'proposalFingerprint':proposal_fingerprint}
 existing=[task['id'] for task in tasks if task['id'] in derived]
 for task in tasks:
  if task['id'] in derived and (task_fingerprint(derived[task['id']])!=task_fingerprint(task) or bindings.get(task['id'])!=expected_binding):raise SafetyError('Existing project task conflicts with exact owner consent.')
 if sum(bool(t.get('project_policy')) for t in derived.values())+len(tasks)-len(existing)>ORDINARY_DEVELOPMENT_POLICY['maxDerivedTasks']:raise SafetyError('Reviewed project task limit reached.')
 queue=engine.queue()
 if any(t['id'] in derived_ids and t['id'] not in existing for t in queue['tasks']):raise SafetyError('Project task identity already exists outside this exact proposal.')
 validate_queue({**queue,'tasks':[*queue['tasks'],*(task for task in tasks if task['id'] not in existing)]})
 for task in tasks:derived[task['id']]=task;bindings[task['id']]=expected_binding
 engine.save(state)
 try:
  for task in tasks:DevEngine(engine.owner_root).policy(task,validate_data=False)
 except Exception:
  for task in tasks:
   if task['id'] not in existing:derived.pop(task['id'],None);bindings.pop(task['id'],None)
  engine.save(state);raise
 engine.event('product_project_tasks_admitted',request_id=request_id,task_ids=ids,plan_fingerprint=plan_fingerprint,proposal_fingerprint=proposal_fingerprint)
 return {'admitted':True,'taskId':derived_ids[0],'taskIds':ids,'status':'queued','deduplicated':len(existing)==len(derived_ids),'requestId':request_id,'planFingerprint':plan_fingerprint,'requestRevision':r['revision']}

def _dirty_paths(engine):
 raw=engine.git('status','--porcelain','-z','--untracked-files=all')
 paths=[]
 for item in raw.split(b'\0'):
  if not item:continue
  # Renames and other complex index states are intervention, never normalized.
  if len(item)<4 or item[2:3]!=b' ' or item[:2] not in {b'??',b' M',b'A '}:
   raise SafetyError('Complex or staged unrelated Git state requires owner review.')
  paths.append(item[3:].decode())
 return set(paths)

def _configured_metadata_remote(engine):
 if engine.git('branch','--show-current').decode().strip()!='main' or engine.git('remote','get-url','origin').decode().strip() not in {'https://github.com/VickenMat/FantasySportsSite.git','git@github.com:VickenMat/FantasySportsSite.git'}:
  raise SafetyError('Requirements publication requires the configured authorized main/upstream.')

def _remote_tip(engine):
 _configured_metadata_remote(engine)
 result=engine.git('-c','credential.helper=osxkeychain','ls-remote','--exit-code','origin','refs/heads/main').decode().strip()
 if not re.fullmatch(r'[0-9a-f]{40}\s+refs/heads/main',result):raise SafetyError('Exact upstream main tip unavailable.')
 return result.split()[0]

def _push_exact_metadata(engine,commit):
 engine.git('-c','credential.helper=osxkeychain','push','origin',commit+':refs/heads/main')

def _retry_metadata_push(engine,state):
 row=state.get('product_metadata_checkpoint')
 if not row or not row.get('push_pending'):return False
 if not row.get('verified'):raise SafetyError('Unverified metadata checkpoint requires owner review.')
 commit=row.get('associated_commit')
 if not isinstance(commit,str) or not re.fullmatch(r'[0-9a-f]{40}',commit) or engine.git('rev-parse','HEAD').decode().strip()!=commit or _dirty_paths(engine):
  raise SafetyError('Retained metadata push checkpoint changed; no automatic overwrite or unrelated push.')
 from standing_activation import runtime_guard
 with engine.lock('control',True):
  runtime_guard(engine);_configured_metadata_remote(engine)
  tip=_remote_tip(engine)
  if tip not in {row.get('base_commit'),commit}:raise SafetyError('Upstream advanced beyond the exact metadata base; retain for review.')
  if engine.git('rev-parse','HEAD').decode().strip()!=commit or _dirty_paths(engine):raise SafetyError('Metadata checkout changed before exact publication.')
  runtime_guard(engine);_configured_metadata_remote(engine)
  if tip!=commit:_push_exact_metadata(engine,commit)
 row['push_pending']=False;engine.save(state)
 return True

def flush_approved(engine):
 """Exact clean-checkpoint metadata only; never commit source/user changes."""
 owner()
 from standing_activation import runtime_guard
 try:runtime_guard(engine)
 except (SafetyError,OSError,ValueError):return {'published':0,'held':True,'reason':'Current expanded owner admission is required.'}
 path=safe_path(engine,engine.runtime/'control-center/control.sqlite')
 if not path.is_file():return {'published':0}
 with engine.lock():
  if engine.git('branch','--show-current').decode().strip()!='main':return {'published':0,'held':True,'reason':'Requirements checkpoint requires the configured main branch.'}
  state=engine.state()
  try:_retry_metadata_push(engine,state)
  except (SafetyError,OSError):return {'published':0,'held':True,'pushPending':True,'reason':'Verified metadata push retained for review/retry.'}
  with sqlite3.connect(path,timeout=3) as db:
   # Freeze owner plan/revision changes until the exact metadata checkpoint ends.
   db.execute('BEGIN IMMEDIATE')
   rows=db.execute('SELECT id FROM cc_product_requests ORDER BY rowid DESC LIMIT 100').fetchall()
   candidates={}
   for (key,) in rows:
    try:
     item=_publication(engine,key)
     if item:candidates[item[0]]=(key,item[2])
    except (SafetyError,ValueError,OSError):continue
   if engine.git('diff','--cached','--name-only','-z').strip(b'\0'):
    return {'published':0,'held':True,'reason':'Existing staged work is preserved.'}
   try:dirty=_dirty_paths(engine)
   except SafetyError:return {'published':0,'held':True,'reason':'Existing complex Git work is preserved.'}
   if not dirty.issubset(candidates):return {'published':0,'held':True,'reason':'Unrelated checkout changes are preserved; metadata stays pending.'}
   if not dirty and all(read_json(safe_path(engine,engine.owner_root/name),{})==expected for name,(_,expected) in candidates.items()):return {'published':0,'checkpointCreated':False}
   before=engine.git('rev-parse','HEAD').decode().strip()
   try:
    _configured_metadata_remote(engine)
    tracking=engine.git('rev-parse','--verify','refs/remotes/origin/main').decode().strip()
    if tracking!=before or _remote_tip(engine)!=before:raise SafetyError('Local metadata base differs from exact upstream main.')
   except (SafetyError,OSError):return {'published':0,'held':True,'reason':'Requirements checkpoint awaits exact synchronized main/upstream base.'}
   count=0
   for key,expected in candidates.values():
    item=_publish_locked(engine,key)
    if item.get('created'):count+=1
   names=sorted(_dirty_paths(engine))
   if not names:return {'published':count,'checkpointCreated':False}
   if not set(names).issubset(candidates):raise SafetyError('Checkout changed during metadata publication; retained for review.')
   with engine.lock('control',True):
    runtime_guard(engine)
    if engine.git('rev-parse','HEAD').decode().strip()!=before:raise SafetyError('Metadata base changed; no unrelated commit.')
    for name in names:
     key,expected=candidates[name];current=_publication(engine,key)
     if not current or current[2]!=expected or read_json(safe_path(engine,engine.owner_root/name))!=expected:
      raise SafetyError('Reviewed metadata changed before checkpoint.')
    engine.git('add','--',*names)
    staged=set(engine.git('diff','--cached','--name-only','-z').decode().strip('\0').split('\0'))
    if staged!=set(names) or _dirty_paths(engine)!=set(names):raise SafetyError('Only exact verified metadata may be committed.')
    engine.git('diff','--cached','--check')
    engine.git('-c','commit.gpgsign=false','-c','user.name=Fantasy Evolution Automation','-c','user.email=automation@fantasyevolution.invalid','commit','-m','docs(product): checkpoint exact owner-reviewed requirements','--',*names)
   commit=engine.git('rev-parse','HEAD').decode().strip()
   state=engine.state();state['product_metadata_checkpoint']={'associated_commit':commit,'base_commit':before,'paths':names,'push_pending':True,'verified':False,'at':stamp(),'scope':'REVIEWED_REQUIREMENTS_METADATA_ONLY'};engine.save(state)
   if engine.git('rev-parse',commit+'^').decode().strip()!=before or set(engine.git('diff','--name-only','-z',before,commit).decode().strip('\0').split('\0'))!=set(names):raise SafetyError('Metadata commit changed unexpected history or paths; no push permitted.')
   for name in names:
    if json.loads(engine.git('show',commit+':'+name))!=candidates[name][1]:raise SafetyError('Committed metadata differs from reviewed summary; no push permitted.')
   state['product_metadata_checkpoint']['verified']=True;engine.save(state)
  try:_retry_metadata_push(engine,state)
  except (SafetyError,OSError):return {'published':count,'checkpointCreated':True,'pushPending':True,'commit':commit,'reason':'Verified metadata committed; normal allowed push awaits retry.'}
  return {'published':count,'checkpointCreated':True,'pushPending':False,'commit':commit,'executionAuthorityGranted':False}


def admit(engine,request_id,plan_fingerprint,parent_task_id):
 owner()
 with engine.lock():
  path=safe_path(engine,engine.runtime/'control-center/control.sqlite')
  if path.is_symlink() or not path.is_file():raise SafetyError('Product store unavailable.')
  with sqlite3.connect(path,timeout=3) as db:
   db.execute('BEGIN IMMEDIATE')
   return _admit_locked(engine,request_id,plan_fingerprint,parent_task_id)

def admit_project_policy(engine,request_id,plan_fingerprint,proposal_fingerprint):
 owner()
 with engine.lock():
  path=safe_path(engine,engine.runtime/'control-center/control.sqlite')
  if path.is_symlink() or not path.is_file():raise SafetyError('Product store unavailable.')
  with sqlite3.connect(path,timeout=3) as db:
   db.execute('BEGIN IMMEDIATE')
   return _admit_project_policy_locked(engine,request_id,plan_fingerprint,proposal_fingerprint)

def pending_approved_builds(engine):
 """Bounded immutable owner-consent receipts for trusted internal recovery only."""
 owner();path=safe_path(engine,engine.runtime/'control-center/control.sqlite')
 if path.is_symlink() or not path.is_file():return []
 with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=3) as db:
  rows=db.execute("SELECT record FROM cc_product_requests WHERE json_extract(record,'$.approvedBuildFingerprint') IS NOT NULL ORDER BY rowid DESC LIMIT 100").fetchall()
 result=[]
 for (body,) in rows:
  if len(body.encode())>8*1024*1024:continue
  r=json.loads(body);receipt=r.get('approvedBuildReceipt')
  if not isinstance(receipt,dict) or r.get('approvedBuildFingerprint')!=receipt.get('proposalFingerprint') or receipt.get('requestId')!=r.get('id') or receipt.get('requestRevision')!=r.get('revision') or not isinstance(r.get('approvedBuildAt'),str):continue
  base={key:value for key,value in receipt.items() if key not in {'proposalFingerprint','projectTaskFingerprint'}}
  if fingerprint(base)!=receipt['proposalFingerprint']:continue
  result.append({'requestId':r['id'],'proposalFingerprint':receipt['proposalFingerprint'],'approvedBuildAt':r['approvedBuildAt'],'standingApprovalId':receipt.get('standingApprovalId'),'standingTargetFingerprint':receipt.get('standingTargetFingerprint'),'standingTaskFingerprint':receipt.get('standingTaskFingerprint'),'planFingerprint':receipt.get('planFingerprint'),'status':r.get('status')})
 return result

def _record_build_progress(engine,request_id,proposal_fingerprint,task_id=None,task_ids=None,error=None):
 path=safe_path(engine,engine.runtime/'control-center/control.sqlite')
 with sqlite3.connect(path,timeout=3) as db:
  db.execute('BEGIN IMMEDIATE')
  row=db.execute('SELECT record FROM cc_product_requests WHERE id=?',(request_id,)).fetchone()
  if not row:return
  r=json.loads(row[0]);receipt=r.get('approvedBuildReceipt')
  if not isinstance(receipt,dict) or r.get('approvedBuildFingerprint')!=proposal_fingerprint or receipt.get('requestRevision')!=r.get('revision'):return
  if task_id:
   r['taskIds']=[*dict.fromkeys([*r.get('taskIds',[]),*(task_ids or [task_id])])]
   r['status']='queued';r['internalBuildRetryCount']=0
   kind='task_admitted';text='Exact approved build task admitted to the existing canonical controller.'
  else:
   r['internalBuildRetryCount']=min(3,int(r.get('internalBuildRetryCount',0))+1)
   exhausted=r['internalBuildRetryCount']>=3
   r['status']='internal_recovery_exhausted' if exhausted else 'awaiting_internal_recovery'
   kind='internal_recovery_exhausted' if exhausted else 'internal_recovery'
   text=('Internal admission retry limit reached; operations investigation is pending. ' if exhausted else 'Automatic admission remains pending: ')+str(error)[:300]
  r.setdefault('thread',[]).append({'id':__import__('uuid').uuid4().hex,'at':stamp(),'actor':'orchestrator','kind':kind,'text':text})
  r['updatedAt']=stamp();db.execute('UPDATE cc_product_requests SET record=? WHERE id=?',(json.dumps(r,ensure_ascii=False),request_id))

def reconcile_approved_builds(engine):
 """Retry exact consented admission and requirements publication under current runtime guard."""
 owner()
 from standing_activation import runtime_guard
 runtime_guard(engine)
 receipts=pending_approved_builds(engine)
 admitted=0;held=0
 eligible=[item for item in receipts if item.get('status') in {'admission_validation_required','awaiting_internal_recovery'}]
 for item in eligible[:12]:
  r=request_record(engine,item['requestId']);receipt=r.get('approvedBuildReceipt',{})
  if r.get('internalBuildRetryCount',0)>=3 or r.get('status') not in {'admission_validation_required','awaiting_internal_recovery'}:continue
  try:
   if receipt.get('projectTasks'):
    result=admit_project_policy(engine,r['id'],item['planFingerprint'],item['proposalFingerprint'])
   elif receipt.get('parentTaskId'):
    result=admit(engine,r['id'],item['planFingerprint'],receipt['parentTaskId'])
   else:continue
   if result.get('admitted'):
    _record_build_progress(engine,r['id'],item['proposalFingerprint'],result['taskId'],result.get('taskIds'));admitted+=1
  except (SafetyError,OSError,ValueError) as error:
   _record_build_progress(engine,r['id'],item['proposalFingerprint'],error=type(error).__name__);held+=1
 publication=flush_approved(engine)
 return {'admitted':admitted,'held':held,'published':publication.get('published',0),'publicationHeld':publication.get('held',False)}

def verify_task_binding(engine,task):
 binding=engine.state().get('product_task_bindings',{}).get(task['id'])
 if not binding:return
 r=request_record(engine,binding['requestId'])
 if r.get('revision')!=binding['requestRevision'] or r.get('approvedPlanFingerprint')!=binding['planFingerprint']:raise SafetyError('Product requirements changed; preserve the task and review the new revision before execution.')
 if task.get('project_policy') and (r.get('approvedBuildFingerprint')!=binding.get('proposalFingerprint') or r.get('approvedBuildReceipt',{}).get('proposalFingerprint')!=binding.get('proposalFingerprint')):raise SafetyError('Project task no longer has exact recorded Approve & Build consent.')
