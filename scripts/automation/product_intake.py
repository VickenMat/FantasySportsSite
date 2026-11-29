"""Owner intent handoff to the existing canonical task controller, never a grant."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from engine import SafetyError,atomic_json,read_json,stamp,task_fingerprint
from standing_activation import owner

def safe_path(engine,path):
 if path.resolve()!=path or not path.is_relative_to(engine.owner_root):raise SafetyError('Canonical product paths cannot traverse symlinks.')
 cursor=engine.owner_root
 for part in path.relative_to(engine.owner_root).parts:
  cursor=cursor/part
  if cursor.is_symlink():raise SafetyError('Product path has a symlinked ancestor.')
 return path

UUID=re.compile(r'^[a-f0-9-]{36}$')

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

def verify_task_binding(engine,task):
 binding=engine.state().get('product_task_bindings',{}).get(task['id'])
 if not binding:return
 r=request_record(engine,binding['requestId'])
 if r.get('revision')!=binding['requestRevision'] or r.get('approvedPlanFingerprint')!=binding['planFingerprint']:raise SafetyError('Product requirements changed; preserve the task and review the new revision before execution.')
