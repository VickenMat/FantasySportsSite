"""Small duration/revocation adapter for the existing exact standing controller."""
from engine import SafetyError,read_json,atomic_json,stamp,now,parse_time

PRESETS={'1h':3600,'24h':86400,'7d':604800,'30d':2592000}

def duration_fields(duration,preset=None):
 import datetime as dt
 if duration not in {'until_revoked','one_time','temporary'}:raise SafetyError('Choose until revoked, one-time execution or temporary authorization.')
 if duration=='temporary':
  if preset not in PRESETS:raise SafetyError('Choose a supported temporary duration preset.')
  return {'duration':duration,'expires_at':stamp(now()+dt.timedelta(seconds=PRESETS[preset]))}
 if preset is not None:raise SafetyError('Duration presets apply only to temporary authorization.')
 return {'duration':duration,'expires_at':None}

def use_path(engine):return engine.runtime/'standing-uses.json'
def use_key(approval):return approval['id']+':'+approval['target_fingerprint']
def use_record(engine,approval):return read_json(use_path(engine),{}).get(use_key(approval),{})

def assert_duration_current(engine,approval):
 from approval_duration import approval_current
 if not approval_current(approval):raise SafetyError('Standing authorization is expired, revoked or invalid.')
 if approval.get('duration') not in {'until_revoked','one_time','temporary'}:raise SafetyError('Standing duration must be explicitly reviewed.')
 if approval.get('duration')=='one_time' and use_record(engine,approval).get('status')=='consumed':raise SafetyError('One-time execution has been consumed; a new exact authorization is required.')

def active_approval(engine):
 receipt=read_json(engine.runtime/'standing-activation.json',{})
 return next((a for a in engine.approvals()['approvals'] if a['id']==receipt.get('approval_id')),None)

def one_time(engine):
 a=active_approval(engine)
 return a if a and a.get('duration')=='one_time' else None

def claim_once(engine,task_id,attempt):
 a=one_time(engine)
 if not a:return None
 with engine.lock('authorization',True):
  a=active_approval(engine);assert_duration_current(engine,a)
  uses=read_json(use_path(engine),{});key=use_key(a)
  if uses.get(key):raise SafetyError('One-time authorization is already bound; no second task attempt may start.')
  receipt={'approval_id':a['id'],'target_fingerprint':a['target_fingerprint'],'task_id':task_id,'attempt':attempt,'status':'bound','bound_at':stamp()}
  uses[key]=receipt;atomic_json(use_path(engine),uses)
  return receipt

def assert_task_binding(engine,task,state):
 a=one_time(engine)
 if not a:return
 receipt=use_record(engine,a)
 if not receipt:return
 if not task or receipt.get('task_id')!=task['id'] or receipt.get('attempt')!=state.get('tasks',{}).get(task['id'],{}).get('attempt_count'):raise SafetyError('One-time authorization is bound to a different task attempt.')

def finish_once(engine,receipt):
 if not receipt:return
 with engine.lock('authorization',True):
  uses=read_json(use_path(engine),{});key=receipt['approval_id']+':'+receipt['target_fingerprint'];current=uses.get(key)
  if current!=receipt:raise SafetyError('One-time execution receipt changed; no further admission.')
  uses[key]={**receipt,'status':'consumed','consumed_at':stamp()};atomic_json(use_path(engine),uses)
 with engine.lock('control',True):
  control=engine.control()
  if control.get('mode') not in {'paused','emergency_stop'}:atomic_json(engine.control_path,{'version':1,'mode':'paused','reason':'ONE_TIME_AUTHORIZATION_CONSUMED','updated_at':stamp()})

def status(engine):
 a=active_approval(engine)
 if not a:return {'active':False,'status':'not_authorized','sourceValid':False,'activationStatus':'not_armed','installationStatus':'not_recorded','reason':'No standing authorization is armed.'}
 from approval_duration import approval_current
 valid=False;source_valid=False
 try:
  import maintenance_activation as maintenance
  import standing_activation as standing
  p=maintenance.plan(engine,approval_id=a['id']) if a['id'] in maintenance.REVIEWS or maintenance.persistent(a['id']) else standing.plan(engine)
  receipt=read_json(engine.runtime/'standing-activation.json',{})
  source_valid=all(receipt.get(k)==p[k] for k in ['approval_id','task_id','target_fingerprint','task_fingerprint'])
  standing.verify_armed(engine);valid=True
 except (SafetyError,OSError,ValueError,KeyError):pass
 installed=read_json(engine.runtime/'standing-installation.json',{})
 active=valid and approval_current(a) and installed.get('status')=='installed' and installed.get('target_fingerprint')==a.get('target_fingerprint')
 consumed=a.get('duration')=='one_time' and use_record(engine,a).get('status')=='consumed'
 try:expired=bool(a.get('status')=='approved' and a.get('expires_at') and parse_time(a['expires_at'])<=now())
 except (SafetyError,ValueError,TypeError):expired=True
 receipt=read_json(engine.runtime/'standing-activation.json',{})
 armed=receipt.get('status')=='armed' and receipt.get('approval_id')==a['id'] and receipt.get('target_fingerprint')==a.get('target_fingerprint')
 installation=installed.get('status')=='installed' and installed.get('target_fingerprint')==a.get('target_fingerprint')
 return {'approvalId':a['id'],'status':'revoked' if a['status']=='revoked' else 'completed' if consumed else 'expired' if expired else a['status'],'active':active,'duration':a.get('duration','temporary'),'expiresAt':a.get('expires_at'),'sourceValid':source_valid,'activationStatus':'current' if valid and approval_current(a) else 'historical' if armed else 'not_armed','installationStatus':'recorded_for_target' if installation else 'not_recorded','reason':'Exact standing authorization is active; owner pause, emergency stop and capacity still govern execution.' if active else 'Authorization has been revoked; development remains paused.' if a['status']=='revoked' else 'Authorization is consumed.' if consumed else 'Authorization has expired.' if expired else 'Standing authorization is not installed or requires a fresh source review.','targetFingerprint':a.get('target_fingerprint'),'taskFingerprint':a.get('task_fingerprint')}

def revoke(engine,payload,persist_owner=False):
 if payload.get('confirmed') is not True:raise SafetyError('Confirm revoking this exact authorization.')
 # Persist owner pause first, including when an active cycle holds the Git lease.
 if persist_owner:
  with engine.lock('control',True):
   control=engine.control();path=engine.runtime/'workspace/lifecycle.json';life=read_json(path,{})
   previous=control.get('mode') if control.get('mode') in {'assisted','development_autonomous','autonomous'} else life.get('previousMode','assisted')
   atomic_json(path,{**life,'version':1,'ownerPause':True,'drain':False,'deadline':None,'purpose':'authorization_revocation_requested','previousMode':previous,'requestedAt':stamp()})
   if control.get('mode')!='emergency_stop':atomic_json(engine.control_path,{'version':1,'mode':'paused','reason':'AUTHORIZATION_REVOCATION_REQUESTED','updated_at':stamp()})
 from contextlib import nullcontext
 with (engine.lock() if persist_owner else nullcontext()),engine.lock('authorization',True):
  if persist_owner:
   from authorization_persistence import require_clean_base
   base=require_clean_base(engine);before=engine.approvals()
  approvals=engine.approvals();a=next((a for a in approvals['approvals'] if a['id']==payload.get('approvalId')),None)
  current=active_approval(engine)
  if not a or not current or current['id']!=a['id'] or a.get('status')!='approved':raise SafetyError('Select the currently armed standing authorization.')
  if a.get('target_fingerprint')!=payload.get('targetFingerprint') or a.get('task_fingerprint')!=payload.get('taskFingerprint'):raise SafetyError('The exact revocation target changed.')
  a.update(status='revoked',revoked_at=stamp(),revoked_by='project_owner',revocation_reason='Explicit authenticated owner revocation; original approval decision retained.')
  atomic_json(engine.approval_path,approvals)
  publication={}
  if persist_owner:
   from authorization_persistence import persist
   publication=persist(engine,base,before,a['id'],'revoke')
 # Independent control lock allows revocation during a task and never clears an emergency stop.
 with engine.lock('control',True):
  control=engine.control();path=engine.runtime/'workspace/lifecycle.json';life=read_json(path,{})
  previous=control.get('mode') if control.get('mode') in {'assisted','development_autonomous','autonomous'} else life.get('previousMode','assisted')
  atomic_json(path,{**life,'version':1,'ownerPause':True,'drain':False,'deadline':None,'purpose':'authorization_revoked','previousMode':previous,'requestedAt':stamp()})
  if control.get('mode')!='emergency_stop':atomic_json(engine.control_path,{'version':1,'mode':'paused','reason':'AUTHORIZATION_REVOKED','updated_at':stamp()})
 engine.event('standing_authorization_revoked',approval_id=a['id'],history_preserved=True)
 return {'approvalId':a['id'],'status':'revoked','active':False,'mode':engine.control()['mode'],'ownerPause':True,'historyPreserved':True,**publication}

def prepare_reauthorization(engine,payload,persist_owner=False):
 if payload.get('confirmed') is not True:raise SafetyError('Confirm review of the previous standing scope.')
 from maintenance_activation import prepare,review,persistent,candidate
 approvals=engine.approvals()['approvals'];old=active_approval(engine)
 if not old or not persistent(old['id']) or old['status'] not in {'revoked','approved'}:raise SafetyError('A previous standing authorization is required.')
 if old['status']=='approved' and status(engine)['active']:raise SafetyError('The standing authorization is already active.')
 if old['id']!=payload.get('previousApprovalId') or old['target_fingerprint']!=payload.get('targetFingerprint') or old['task_fingerprint']!=payload.get('taskFingerprint'):raise SafetyError('Previous authorization changed; refresh before review.')
 if engine.control()['mode']!='paused' or not read_json(engine.runtime/'workspace/lifecycle.json',{}).get('ownerPause'):raise SafetyError('Persisted owner pause is required.')
 pending=[a for a in approvals if persistent(a['id']) and a['status']=='pending']
 if pending:return {'approvalId':pending[-1]['id'],'status':'pending','prepared':False,'ownerPaused':True}
 number=max(int(a['id'].rsplit('-',1)[1]) for a in approvals if persistent(a['id']))+1
 if number>999:raise SafetyError('Standing authorization identity limit reached.')
 new_id=f'DEV-PERSISTENT-{number:03d}'
 previous=read_json(engine.owner_root/review(old['id'])['manifest'])
 proposed=candidate(engine,new_id)
 for field in ('configuration','policy'):
  if field=='policy' and new_id=='DEV-PERSISTENT-011':
   from development import ORDINARY_DEVELOPMENT_POLICY
   expected={**previous['policy'],'ordinaryDevelopment':ORDINARY_DEVELOPMENT_POLICY}
  else:expected=previous.get(field)
  if expected!=proposed.get(field):raise SafetyError('Standing scope or limits changed; a separate expanded review is required.')
 if new_id=='DEV-PERSISTENT-007':
  from maintenance_activation import assert_feature_first_grants
  assert_feature_first_grants(engine,previous,proposed)
 elif new_id=='DEV-PERSISTENT-010':
  from maintenance_activation import assert_product_batch_grants
  assert_product_batch_grants(engine,previous,proposed)
 elif previous.get('parentGrants')!=proposed.get('parentGrants'):
  raise SafetyError('Standing task grants changed; a separate expanded review is required.')
 if {k:v for k,v in previous['scheduler'].items() if k!='path'}!={k:v for k,v in proposed['scheduler'].items() if k!='path'}:raise SafetyError('Scheduler authority changed; a separate review is required.')
 result=prepare(engine,new_id,persist_owner=persist_owner)
 engine.event('standing_reauthorization_prepared',previous_approval_id=old['id'],approval_id=new_id,history_preserved=True)
 return {'approvalId':new_id,'previousApprovalId':old['id'],'status':'pending','prepared':True,'ownerPaused':True,'targetFingerprint':result['target_fingerprint'],'taskFingerprint':result['task_fingerprint'],**{k:result[k] for k in ('commit','pushPending','persistenceError') if k in result}}

def resume_development(engine,payload):
 if payload.get('confirmed') is not True:raise SafetyError('Explicit Resume Development confirmation required.')
 from authorization_persistence import pending
 if pending(engine).get('push_pending'):raise SafetyError('Authorization publication is pending; development remains owner-paused.')
 if engine.git('status','--porcelain=v1','-z','--untracked-files=all').strip():raise SafetyError('Primary checkout is dirty; development remains owner-paused.')
 from maintenance_activation import activate,install,plan,persistent
 from standing_activation import previous
 from workspace import Workspace
 a=next((a for a in engine.approvals()['approvals'] if a['id']==payload.get('approvalId')),None)
 if not a or not persistent(a['id']) or a['status']!='approved':raise SafetyError('A new exact standing grant is required.')
 if a['target_fingerprint']!=payload.get('targetFingerprint') or a['task_fingerprint']!=payload.get('taskFingerprint'):raise SafetyError('The exact grant changed.')
 with engine.lock():
  if engine.control()['mode']!='paused' or not read_json(engine.runtime/'workspace/lifecycle.json',{}).get('ownerPause'):raise SafetyError('Persisted owner pause is required before resuming development.')
  if read_json(engine.run_path,{}):raise SafetyError('An existing execution must be inspected before resuming development.')
 p=plan(engine,True,a['id']);installed=read_json(engine.runtime/'standing-installation.json',{})
 destination=previous._destination()
 if installed.get('status')!='installed' or installed.get('label')!=previous.LABEL or installed.get('destination')!=str(destination) or destination.is_symlink() or not destination.is_file():raise SafetyError('The existing owned scheduler installation must be verified; no new scheduler was created.')
 import hashlib
 digest=hashlib.sha256(destination.read_bytes()).hexdigest()
 if digest!=installed.get('sha256') or digest!=p['manifest']['scheduler']['sha256']:raise SafetyError('Installed scheduler differs from the reviewed scheduler.')
 loaded=previous._job_loaded()
 activate(engine,a['id'])
 if loaded:
  with engine.lock('authorization',True):
   current=next((row for row in engine.approvals()['approvals'] if row['id']==a['id']),None)
   assert_duration_current(engine,current)
   atomic_json(engine.runtime/'standing-installation.json',{**installed,'target_fingerprint':p['target_fingerprint'],'reauthorized_at':stamp()})
   armed=read_json(engine.runtime/'standing-activation.json');armed['scheduler_installed']=True;atomic_json(engine.runtime/'standing-activation.json',armed)
 else:
  install(engine,a['id'])
  if previous._job_loaded() is not True:raise SafetyError('The owned scheduler could not be verified after installation; development remains paused.')
 result=Workspace(engine.owner_root).action('resume',{'confirmed':True,'acknowledgeStop':payload.get('acknowledgeStop') is True})
 engine.event('standing_reauthorization_resumed',approval_id=a['id'],scheduler_reused=True)
 return {'approvalId':a['id'],'authorization':'approved','schedulerReused':loaded,'schedulerInstalled':True,**result}
