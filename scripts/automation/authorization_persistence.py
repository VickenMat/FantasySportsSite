"""Exact owner authorization Git checkpoint. Called only by trusted owner controls."""
import json
import re

from engine import SafetyError, atomic_json, read_json, stamp

QUEUE = 'docs/automation/APPROVAL_QUEUE.json'
TASKS = 'docs/automation/TASK_QUEUE.json'
SHA = re.compile(r'[0-9a-f]{40}\Z')


def checkpoint_path(engine):
 return engine.runtime / 'authorization-persistence.json'


def pending(engine):
 return read_json(checkpoint_path(engine), {})


def require_clean_base(engine):
 if pending(engine).get('push_pending'):
  raise SafetyError('Authorization commit awaits publication. Retry the exact pending push before another owner decision.')
 if engine.git('status', '--porcelain=v1', '-z', '--untracked-files=all').strip():
  raise SafetyError('Primary checkout has changes. Authorization decision was not recorded; review the checkout before retrying.')
 head=engine.git('rev-parse', 'HEAD').decode().strip()
 if not SHA.fullmatch(head):raise SafetyError('A committed primary checkout is required.')
 if engine.git('rev-parse','refs/remotes/origin/main').decode().strip()!=head:
  raise SafetyError('Primary HEAD must equal the tracked upstream before an owner authorization commit; no unrelated local commits may be published.')
 return head


def _verify_queue(before, after, approval_id, operation):
 if not isinstance(before, dict) or not isinstance(after, dict) or before.get('version')!=after.get('version') or set(before)!={'version','approvals'} or set(after)!={'version','approvals'}:
  raise SafetyError('Authorization queue shape changed.')
 old=before['approvals'];new=after['approvals']
 if not isinstance(old,list) or not isinstance(new,list):raise SafetyError('Invalid authorization history.')
 old_ids=[a.get('id') for a in old];new_ids=[a.get('id') for a in new]
 if len(set(old_ids))!=len(old_ids) or len(set(new_ids))!=len(new_ids):raise SafetyError('Duplicate authorization identities.')
 if operation in {'prepare','prepare_existing'}:
  if operation=='prepare':
   if new_ids!=old_ids+[approval_id] or new[-1].get('status')!='pending' or new[-1].get('decision') is not None:
    raise SafetyError('Successor proposal changed existing authorization history.')
   if new[:-1]!=old:raise SafetyError('Successor proposal changed existing authorization history.')
  else:
   if new_ids not in (old_ids,old_ids+[approval_id]):raise SafetyError('Prepared review changed historical authorization identities.')
   previous={a['id']:a for a in old};current={a['id']:a for a in new}
   if any(previous[name]!=current[name] for name in old_ids if name!=approval_id):raise SafetyError('Prepared review changed another authorization.')
   a=previous.get(approval_id);b=current.get(approval_id)
   if not b or b.get('status')!='pending' or b.get('decision') is not None or a and (a.get('status')!='pending' or a.get('decision') is not None):raise SafetyError('Prepared review replaced a decided authorization.')
   if a and {key for key in set(a)|set(b) if a.get(key)!=b.get(key)}-{'target_fingerprint','task_fingerprint','scope','exact_proposed_action','status','decision','expires_at'}:raise SafetyError('Prepared review changed unrelated authorization fields.')
 else:
  if new_ids!=old_ids:raise SafetyError('Authorization decision changed historical identities.')
  changed=[name for name,a,b in zip(old_ids,old,new) if a!=b]
  if changed!=[approval_id]:raise SafetyError('Only the exact selected authorization may change.')
  a=old[old_ids.index(approval_id)];b=new[old_ids.index(approval_id)]
  allowed={'approve':{'status','decision','duration','expires_at'},'reject':{'status','decision'},'revoke':{'status','revoked_at','revoked_by','revocation_reason'}}.get(operation)
  if allowed is None or {key for key in set(a)|set(b) if a.get(key)!=b.get(key)}-allowed:
   raise SafetyError('Authorization changed fields outside the selected decision.')
  if operation in {'approve','reject'} and (a.get('status')!='pending' or b.get('status')!=('approved' if operation=='approve' else 'rejected')):
   raise SafetyError('Invalid authorization decision transition.')
  if operation=='revoke' and (a.get('status')!='approved' or b.get('status')!='revoked' or b.get('revoked_by')!='project_owner'):
   raise SafetyError('Invalid authorization revocation transition.')
  if operation in {'approve','reject'} and (not isinstance(b.get('decision'),dict) or b['decision'].get('actor_kind')!='human' or b['decision'].get('actor')!='project_owner'):
   raise SafetyError('Authenticated owner decision receipt required.')


def persist(engine, base, before, approval_id, operation, paths=(QUEUE,)):
 """Verify exact bytes and paths, then commit and publish while the caller holds the controller lease."""
 if engine.git('rev-parse','HEAD').decode().strip()!=base:raise SafetyError('Primary HEAD changed before authorization persistence.')
 after=engine.approvals();_verify_queue(before,after,approval_id,operation)
 names=tuple(paths)
 if not names or len(set(names))!=len(names) or QUEUE not in names or any(name not in {QUEUE,TASKS,'docs/automation/DEVELOPMENT_ACTIVATION_MANIFEST.json','docs/automation/STANDING_ACTIVATION_MANIFEST.json','docs/automation/MAINTENANCE_ACTIVATION_MANIFEST.json','docs/automation/USABILITY_ACTIVATION_MANIFEST.json','docs/automation/PERSISTENT_ACTIVATION_MANIFEST.json'} and not re.fullmatch(r'docs/automation/PERSISTENT_ACTIVATION_MANIFEST-\d{3}\.json',name) for name in names):
  raise SafetyError('Unsupported authorization persistence path.')
 if operation not in {'prepare','prepare_existing'} and names!=(QUEUE,):raise SafetyError('Decision persistence may change only the approval queue.')
 if operation in {'prepare','prepare_existing'}:
  manifest={'DEV-ACTIVATION-001':'docs/automation/DEVELOPMENT_ACTIVATION_MANIFEST.json','DEV-EXPANSION-001':'docs/automation/STANDING_ACTIVATION_MANIFEST.json','DEV-MAINTENANCE-001':'docs/automation/MAINTENANCE_ACTIVATION_MANIFEST.json','DEV-USABILITY-001':'docs/automation/USABILITY_ACTIVATION_MANIFEST.json'}.get(approval_id)
  if manifest is None and re.fullmatch(r'DEV-PERSISTENT-\d{3}',approval_id):
   suffix=approval_id.rsplit('-',1)[1];manifest='docs/automation/PERSISTENT_ACTIVATION_MANIFEST.json' if suffix=='001' else f'docs/automation/PERSISTENT_ACTIVATION_MANIFEST-{suffix}.json'
  if manifest is None or set(names)!={QUEUE,TASKS,manifest}:raise SafetyError('Prepared authorization paths do not match the exact review identity.')
 if operation in {'prepare','prepare_existing'} and not all((engine.owner_root/name).is_file() and not (engine.owner_root/name).is_symlink() for name in names):raise SafetyError('Exact proposal files required.')
 changed=set(filter(None,engine.git('status','--porcelain=v1','-z','--untracked-files=all').decode().split('\0')))
 changed_paths={entry[3:] for entry in changed}
 if changed_paths!=set(names):raise SafetyError('Authorization persistence found unrelated or missing checkout changes; no commit was made.')
 if engine.git('diff','--cached','--name-only','-z').strip():raise SafetyError('Staged owner changes prevent authorization persistence.')
 if json.loads((engine.owner_root/QUEUE).read_text())!=after:raise SafetyError('Authorization queue changed during persistence.')
 record={'approval_id':approval_id,'operation':operation,'base_commit':base,'paths':list(names),'before':before,'after':after,'at':stamp(),'push_pending':True,'commit':None}
 atomic_json(checkpoint_path(engine),record)
 try:
  engine.git('add','--',*names)
  engine.git('-c','commit.gpgsign=false','-c','user.name=Fantasy Evolution Owner Controls','-c','user.email=owner-controls@fantasyevolution.invalid','commit','-m',f'authorization: record {operation} {approval_id}','--',*names)
  commit=engine.git('rev-parse','HEAD').decode().strip()
  if engine.git('rev-parse',commit+'^').decode().strip()!=base or set(filter(None,engine.git('diff','--name-only','-z',base,commit).decode().split('\0')))!=set(names):
   raise SafetyError('Authorization commit differs from the exact reviewed paths.')
  if json.loads(engine.git('show',commit+':'+QUEUE))!=after:raise SafetyError('Committed authorization bytes differ from the owner decision.')
  record['commit']=commit;atomic_json(checkpoint_path(engine),record)
  engine.event('authorization_checkpoint_committed',approval_id=approval_id,operation=operation,commit=commit,paths=list(names))
 except (SafetyError,OSError):
  record['error']='Commit failed; authorization checkout requires exact recovery.';atomic_json(checkpoint_path(engine),record)
  raise SafetyError(record['error'])
 try:retry_push(engine)
 except SafetyError as error:return {'commit':commit,'pushPending':True,'persistenceError':str(error)}
 return {'commit':commit,'pushPending':False}


def retry_push(engine):
 row=pending(engine)
 if not row.get('push_pending') or not SHA.fullmatch(str(row.get('commit',''))):raise SafetyError('No verified authorization push checkpoint exists.')
 commit=row['commit']
 if engine.git('rev-parse','HEAD').decode().strip()!=commit or engine.git('status','--porcelain=v1','-z','--untracked-files=all').strip():
  raise SafetyError('Authorization push held: exact committed checkout changed.')
 try:engine.git('-c','credential.helper=osxkeychain','push','origin',commit+':refs/heads/main')
 except SafetyError:
  row['error']='Exact authorization commit could not be pushed; no scheduler execution is permitted until publication.';atomic_json(checkpoint_path(engine),row)
  engine.event('authorization_checkpoint_push_failed',approval_id=row['approval_id'],commit=commit)
  raise SafetyError(row['error'])
 row.update(push_pending=False,pushed_at=stamp(),error=None);atomic_json(checkpoint_path(engine),row)
 engine.event('authorization_checkpoint_published',approval_id=row['approval_id'],commit=commit)
 return {'commit':commit,'pushPending':False}


def retry_commit(engine):
 row=pending(engine)
 if not row.get('push_pending') or row.get('commit') is not None:raise SafetyError('No incomplete exact authorization commit exists.')
 base=row.get('base_commit');names=row.get('paths');approval_id=row.get('approval_id');operation=row.get('operation')
 if not SHA.fullmatch(str(base)) or not isinstance(names,list) or not names or not all(isinstance(x,str) for x in names):raise SafetyError('Incomplete authorization checkpoint is invalid.')
 head=engine.git('rev-parse','HEAD').decode().strip()
 _verify_queue(row.get('before'),row.get('after'),approval_id,operation)
 if engine.approvals()!=row['after']:raise SafetyError('Authorization queue changed; commit recovery held.')
 if head!=base:
  if not SHA.fullmatch(head) or engine.git('rev-parse',head+'^').decode().strip()!=base or set(filter(None,engine.git('diff','--name-only','-z',base,head).decode().split('\0')))!=set(names) or json.loads(engine.git('show',head+':'+QUEUE))!=row['after'] or engine.git('status','--porcelain=v1','-z','--untracked-files=all').strip():
   raise SafetyError('Primary HEAD changed; authorization commit recovery held.')
  row['commit']=head;row['error']=None;atomic_json(checkpoint_path(engine),row)
  try:return retry_push(engine)
  except SafetyError as error:return {'commit':head,'pushPending':True,'persistenceError':str(error)}
 changed=set(filter(None,engine.git('status','--porcelain=v1','-z','--untracked-files=all').decode().split('\0')))
 if {entry[3:] for entry in changed}!=set(names):raise SafetyError('Unrelated checkout changes prevent authorization commit recovery.')
 staged=set(filter(None,engine.git('diff','--cached','--name-only','-z').decode().split('\0')))
 if staged-set(names):raise SafetyError('Unrelated staged changes prevent authorization commit recovery.')
 engine.git('add','--',*names)
 try:engine.git('-c','commit.gpgsign=false','-c','user.name=Fantasy Evolution Owner Controls','-c','user.email=owner-controls@fantasyevolution.invalid','commit','-m',f'authorization: record {operation} {approval_id}','--',*names)
 except SafetyError:raise SafetyError('Exact authorization commit still failed; checkout retained for another retry.')
 commit=engine.git('rev-parse','HEAD').decode().strip()
 if engine.git('rev-parse',commit+'^').decode().strip()!=base or set(filter(None,engine.git('diff','--name-only','-z',base,commit).decode().split('\0')))!=set(names) or json.loads(engine.git('show',commit+':'+QUEUE))!=row['after']:
  raise SafetyError('Recovered authorization commit failed exact verification; publication held.')
 row['commit']=commit;row['error']=None;atomic_json(checkpoint_path(engine),row)
 engine.event('authorization_checkpoint_committed',approval_id=approval_id,operation=operation,commit=commit,paths=names)
 try:return retry_push(engine)
 except SafetyError as error:return {'commit':commit,'pushPending':True,'persistenceError':str(error)}
