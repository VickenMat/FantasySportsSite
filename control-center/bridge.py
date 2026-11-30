"""Fixed owner-control adapter for the existing controller. No arbitrary commands."""
import datetime as dt,json,os,re,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/automation'))
from engine import Engine,SafetyError,BusyError,atomic_json,read_json,task_fingerprint,stamp,now,parse_time,terminate_group,owned_group_members,process_identity,ID,SHA
from maintenance_activation import persistent

def development_profile(repo):
 try:
  from development import DevEngine
  return DevEngine(repo).profile()
 except (ImportError,AttributeError,SafetyError,OSError,ValueError):
  return {'available':False,'reason':'Reviewed development profile is unavailable.'}

def activation_plan(engine,repo,approval):
 # Dispatch by the exact prepared approval ID, never reuse read-only authority.
 from maintenance_activation import persistent
 if approval.get('id') in {'DEV-MAINTENANCE-001','DEV-USABILITY-001'} or persistent(str(approval.get('id',''))):
  from maintenance_activation import plan,SCOPES
  if set(approval.get('scope',[]))!=set(SCOPES):raise SafetyError('Exact maintenance scope required.')
  return plan(engine,approval_id=approval['id'])
 if approval.get('id')=='DEV-EXPANSION-001':
  from standing_activation import plan,SCOPES
  if set(approval.get('scope',[]))!=set(SCOPES):raise SafetyError('Exact expanded scope required.')
  return plan(engine)
 if approval.get('id')=='DEV-ACTIVATION-001':
  if not isinstance(approval.get('scope'),list) or len(approval['scope'])!=2 or set(approval['scope'])!={'enable_unattended','enable_writable_execution'}:raise SafetyError('Development activation requires both exact restricted scopes.')
  from development import DevEngine
  return DevEngine(repo).activation_plan(approval['id'])
 if approval.get('scope')!=['enable_unattended']:raise SafetyError('Unsupported restricted approval scope.')
 return engine.activation_plan(approval['id'])

def control(repo,payload):
 if os.environ.get('AUTOMATION_AGENT_CONTEXT')=='1':raise SafetyError('Managed agents cannot operate owner controls.')
 engine=Engine(repo);action=payload.get('action')
 if action=='status':
  result=engine.status();result['development_profile']=development_profile(repo)
  result['process_observation_available']=process_identity(os.getpid()) is not None
  try:
   with engine.lock():result['controller_lease_busy']=False
  except BusyError:result['controller_lease_busy']=True
  active=result.get('active_run',{});alive=bool(active.get('child') and owned_group_members(active['child']))
  result['active_run_observed_alive']=alive
  result['recovery_required']=bool(active and not alive)
  try:registry=read_json(engine.runtime/'control-center/controller.json',{})
  except (ValueError,OSError,SafetyError):registry={};result['recovery_required']=True
  result['orchestrator_observed_alive']=bool(registry.get('identity') and process_identity(registry['identity']['pid'])==registry['identity'])
  return result
 if action=='standingAuthorization':
  from standing_duration import status
  from authorization_persistence import pending
  return {**status(engine),'persistence':pending(engine)}
 if action=='revokeAuthorization':
  from standing_duration import revoke
  return revoke(engine,payload,persist_owner=True)
 if action=='authorizationPersistence':
  if payload.get('operation') not in {'retryPush','retryCommit'} or payload.get('confirmed') is not True:raise SafetyError('Confirm exact authorization persistence retry.')
  from authorization_persistence import retry_push,retry_commit
  with engine.lock(),engine.lock('authorization',True):return retry_push(engine) if payload['operation']=='retryPush' else retry_commit(engine)
 if action=='prepareReauthorization':
  from standing_duration import prepare_reauthorization
  return prepare_reauthorization(engine,payload,persist_owner=True)
 if action=='resumeDevelopment':
  from standing_duration import resume_development
  return resume_development(engine,payload)
 if action=='approveAndResumeDevelopment':
  if payload.get('confirmed') is not True or payload.get('resumeConfirmed') is not True or not persistent(str(payload.get('approvalId',''))):raise SafetyError('Confirm both exact standing approval and development resume decisions.')
  approval_payload={key:value for key,value in payload.items() if key!='resumeConfirmed'}
  approval_payload['action']='approve'
  recorded=control(repo,approval_payload)
  if recorded.get('status')!='approved':raise SafetyError('The exact standing approval was not recorded.')
  from authorization_persistence import pending
  checkpoint=pending(engine)
  published=recorded.get('pushPending') is False and not recorded.get('persistenceError') and isinstance(recorded.get('commit'),str) and checkpoint.get('commit')==recorded['commit'] and checkpoint.get('approval_id')==payload['approvalId'] and checkpoint.get('operation')=='approve' and checkpoint.get('push_pending') is False
  if not published:
   engine.event('owner_development_resume_held',approval_id=payload['approvalId'],reason='authorization_publication_pending')
   paused=read_json(engine.runtime/'workspace/lifecycle.json',{}).get('ownerPause') is True and engine.control().get('mode') in {'paused','emergency_stop'}
   return {'approvalId':payload['approvalId'],'approvalStatus':'approved','resumed':False,'ownerPause':paused,'pausedVerified':paused,'emergencyActionRequired':not paused,'reason':'The exact approval was recorded, but its publication is pending. Retry the authorization publication before resuming development.' if paused else 'Approval was recorded, but the workspace pause could not be verified. Use Emergency Stop immediately.'}
  engine.event('owner_development_resume_requested',approval_id=payload['approvalId'],target_fingerprint=payload['targetFingerprint'],approval_recorded=True)
  from standing_duration import resume_development,status
  try:
   resumed=resume_development(engine,{key:payload[key] for key in ('approvalId','targetFingerprint','taskFingerprint','confirmed')})
   current=status(engine)
   lifecycle=read_json(engine.runtime/'workspace/lifecycle.json',{})
   if not current['active'] or lifecycle.get('ownerPause') or engine.control().get('mode')!='development_autonomous':raise SafetyError('Development activation could not be verified.')
   return {'approvalId':payload['approvalId'],'approvalStatus':'approved','resumed':True,'mode':'development_autonomous','ownerPause':False,**resumed}
  except (SafetyError,OSError,ValueError) as error:
   from workspace import Workspace
   consent=payload.get('buildConsent')
   recovery_consent=False
   if isinstance(consent,dict) and set(consent)=={'requestId','proposalFingerprint'}:
    from product_intake import pending_approved_builds
    recovery_consent=any(row['requestId']==consent['requestId'] and row['proposalFingerprint']==consent['proposalFingerprint'] and row['standingApprovalId']==payload['approvalId'] and row['standingTargetFingerprint']==payload['targetFingerprint'] and row['standingTaskFingerprint']==payload['taskFingerprint'] for row in pending_approved_builds(engine))
   try:
    workspace=Workspace(repo)
    if recovery_consent:
     with engine.lock('workspace-control'):
      workspace._pause('approved_build_recovery')
      workspace._checkpoint()
    else:workspace.action('pause',{'confirmed':True})
   except (SafetyError,OSError,ValueError):pass
   lifecycle=read_json(engine.runtime/'workspace/lifecycle.json',{})
   control_state=engine.control()
   paused_verified=lifecycle.get('ownerPause') is True and control_state.get('mode') in {'paused','emergency_stop'}
   engine.event('owner_development_resume_unverified',approval_id=payload['approvalId'],reason=type(error).__name__)
   if not paused_verified:
    return {'approvalId':payload['approvalId'],'approvalStatus':'approved','resumed':False,'ownerPause':lifecycle.get('ownerPause') is True,'pausedVerified':False,'emergencyActionRequired':True,'reason':'Approval was recorded, but the failed activation could not be verified as paused. Use Emergency Stop immediately and inspect controller status.'}
   return {'approvalId':payload['approvalId'],'approvalStatus':'approved','resumed':False,'ownerPause':True,'pausedVerified':True,'reason':str(error) if isinstance(error,SafetyError) else 'Development activation could not be verified.'}
 if action=='proposal':
  plans={}
  for approval in engine.approvals().get('approvals',[]):
   identifier=approval.get('id')
   if not isinstance(identifier,str):continue
   try:
    plan=activation_plan(engine,repo,approval)
    plans[identifier]={'stale':False,'targetFingerprint':plan['target_fingerprint'],'taskFingerprint':plan['task_fingerprint']}
   except (SafetyError,OSError,ValueError,ImportError,AttributeError):plans[identifier]={'stale':True}
  return {'plans':plans}

 if action=='productPublish':
  from product_intake import publish_requirements
  return publish_requirements(engine,payload.get('requestId'))
 if action=='productAdmit':
  if payload.get('projectPolicy') is True:
   from product_intake import admit_project_policy
   return admit_project_policy(engine,payload.get('requestId'),payload.get('planFingerprint'),payload.get('proposalFingerprint'))
  from product_intake import admit
  return admit(engine,payload.get('requestId'),payload.get('planFingerprint'),payload.get('parentTaskId'))
 if action=='expansion':
  from standing_activation import status
  return status(engine)
 if action=='v2':
  from control_center_v2 import snapshot
  return snapshot(engine)
 if action=='workspaceStatus':
  from workspace import Workspace
  return Workspace(repo).status()
 if action=='workspace':
  from workspace import Workspace
  return Workspace(repo).status() if payload.get('operation')=='refresh' else Workspace(repo).action(payload.get('operation'),payload)
 if action=='service':
  from workspace import Workspace
  return Workspace(repo).action('service',payload)
 if action=='worktreeCleanup':
  if payload.get('confirmed') is not True:raise SafetyError('Confirm proposal inspection; no worktree is deleted.')
  from control_center_v2 import cleanup_proposal
  return cleanup_proposal(engine,payload.get('taskId'))
 if action=='prepareReview' and (payload.get('approvalId') in {'DEV-MAINTENANCE-001','DEV-USABILITY-001'} or persistent(str(payload.get('approvalId','')))):
  if payload.get('confirmed') is not True:raise SafetyError('Confirm inert maintenance review preparation.')
  from maintenance_activation import prepare
  return prepare(engine,approval_id=payload['approvalId'],persist_owner=True)
 if action=='prepareReview' and payload.get('approvalId')=='DEV-EXPANSION-001':
  if payload.get('confirmed') is not True:raise SafetyError('Confirm inert exact review preparation.')
  from standing_activation import prepare
  return prepare(engine,persist_owner=True)
 if action=='prepareReview':
  if payload.get('confirmed') is not True or payload.get('approvalId') not in {'DEV-ACTIVATION-001','DEV-EXPANSION-001'}:raise SafetyError('Confirm the exact development review proposal.')
  from development import DevEngine
  from development_activation import prepare
  return prepare(DevEngine(repo),bind_pending=True,persist_owner=True)
 if action=='identity':return {'identity':process_identity(int(payload['pid'])),'observationAvailable':process_identity(os.getpid()) is not None}
 if action=='pause':return engine.pause()
 if action=='stop':return engine.pause(True)
 if action=='resume':
  if read_json(engine.runtime/'workspace/lifecycle.json',{}).get('ownerPause'):raise SafetyError('Resume using Workspace Controls; persistent owner pause is still authoritative.')
  return engine.resume(payload.get('acknowledgeStop') is True)
 if action=='cancel':
  with engine.lock('control',True):
   active=read_json(engine.run_path,{})
   if not active or active.get('run_id')!=payload.get('runId'):raise SafetyError('The selected execution is no longer current.')
   atomic_json(engine.control_path,{'version':1,'mode':'paused','reason':'OWNER_CANCELLED_EXECUTION','updated_at':stamp()})
  return {'mode':'paused','cancelled':terminate_group(active.get('child'))}
 if action not in {'prioritize','guidance','concurrency','approve','reject'}:raise SafetyError('Unsupported owner control.')
 with engine.lock(),engine.lock('authorization',True):
  queue=read_json(engine.queue_path)
  if action=='concurrency':
   value=payload.get('limit')
   if isinstance(value,bool) or not isinstance(value,int) or not 1<=value<=3:raise SafetyError('Concurrency must be between one and three.')
   queue['max_specialists']=value;atomic_json(engine.queue_path,queue)
   return {'max_specialists':value,'execution':'configured maximum; actual stages and liveness are reported separately'}
  if action in {'prioritize','guidance'}:
   grant_update=None
   task=next((t for t in queue['tasks'] if t['id']==payload.get('taskId')),None)
   if not task:raise SafetyError('Unknown task.')
   if action=='prioritize':
    merged=next(t for t in engine.merged(queue,engine.state()) if t['id']==task['id'])
    if merged['status'] in {'running','testing','reviewing','integrating','verification'}:raise SafetyError('Claimed task priority cannot be changed.')
    priority=payload.get('priority')
    if isinstance(priority,bool) or not isinstance(priority,int) or not 0<=priority<=1000:raise SafetyError('Invalid priority.')
    task['priority']=priority
   else:
    merged=next(t for t in engine.merged(queue,engine.state()) if t['id']==task['id'])
    if merged['status']!='ready' or merged.get('attempt_count',0):raise SafetyError('Guidance may only change an unclaimed ready task; use a reviewed follow-up for prior executions.')
    if task.get('execution_kind')=='writable_implementation':
     from development import DevEngine
     DevEngine(repo).policy(task,validate_data=False)
     grant_path=engine.owner_root/'docs/automation/DEVELOPMENT_TASKS.json'
     grant=read_json(grant_path)
     if grant.get('version')!=1 or grant.get('tasks',{}).get(task['id'])!={'task_fingerprint':task_fingerprint(task),'development':task.get('development')}:raise SafetyError('Exact unchanged owner grant required before guidance.')
     grant_update=(grant_path,grant)
    value=payload.get('guidance')
    if not isinstance(value,str) or not 1<=len(value.strip())<=2000 or any(ord(c)<32 and c not in '\n\t' for c in value):raise SafetyError('Guidance must be plain text, at most 2000 characters.')
    # Explicit owner guidance changes the exact task definition, not authority.
    task['description']+='\n\nOwner guidance (within existing authorization only):\n'+value.strip()
    if len(task['description'])>16000:raise SafetyError('Task description limit exceeded.')
   atomic_json(engine.queue_path,queue)
   if grant_update:
    grant_path,grant=grant_update
    # A crash between either atomic replace leaves mismatched hashes and fails closed.
    # Only the text-bound task hash changes; the owner-granted scope is identical.
    grant['tasks'][task['id']]['task_fingerprint']=task_fingerprint(task)
    atomic_json(grant_path,grant)
   return {'taskId':task['id'],'taskFingerprint':task_fingerprint(task),'activationReviewRequired':grant_update is not None}
  approvals=engine.approvals();approval=next((a for a in approvals['approvals'] if a.get('id')==payload.get('approvalId')),None)
  if not approval or approval.get('status') not in {'pending','approved'}:raise SafetyError('No current reviewable approval exists.')
  from authorization_persistence import require_clean_base,persist
  base=require_clean_base(engine);before=json.loads(json.dumps(approvals))
  if payload.get('confirmed') is not True:raise SafetyError('Explicit confirmation is required.')
  target=payload.get('targetFingerprint');task_hash=payload.get('taskFingerprint')
  if not isinstance(target,str) or not SHA.fullmatch(target) or not isinstance(task_hash,str) or not SHA.fullmatch(task_hash) or approval.get('target_fingerprint')!=target or approval.get('task_fingerprint')!=task_hash:raise SafetyError('The exact reviewed target has changed.')
  if action=='approve':
   if approval.get('status')!='pending':raise SafetyError('Approval is already decided.')
   standing_grant=persistent(approval['id'])
   if standing_grant:
    if payload.get('expiresAt') is not None:raise SafetyError('Use a duration preset, not a mandatory timestamp.')
    from standing_duration import duration_fields
    fields=duration_fields(payload.get('duration','until_revoked'),payload.get('durationPreset'))
    expires=parse_time(fields['expires_at']) if fields['expires_at'] else None
   else:
    if payload.get('duration') is not None or payload.get('durationPreset') is not None:raise SafetyError('Existing temporary reviews retain their original expiration policy.')
    raw_expiry=payload.get('expiresAt')
    if not isinstance(raw_expiry,str):raise SafetyError('Explicit expiration is required.')
    expires=parse_time(raw_expiry)
    if expires<=now():raise SafetyError('A future explicit expiration is required.')
    if approval['id'] in {'DEV-EXPANSION-001','DEV-MAINTENANCE-001','DEV-USABILITY-001'} and expires>now()+dt.timedelta(days=7):raise SafetyError('Existing temporary authorization retains its seven-day envelope.')
   candidates=[t for t in queue['tasks'] if t['authorization_scope'].get('approval_id')==approval['id']]
   if len(candidates)!=1 or task_fingerprint(candidates[0])!=task_hash or candidates[0]['authorization_scope'].get('target_fingerprint')!=target:raise SafetyError('Approval does not bind the current task.')
   plan=activation_plan(engine,repo,approval)
   if plan['target_fingerprint']!=target or plan['task_fingerprint']!=task_hash:raise SafetyError('Activation proposal is stale.')
   if approval['id']=='DEV-USABILITY-001' and expires>parse_time(plan['manifest']['continuationExpiresAt']):raise SafetyError('This interface review cannot extend the previously approved maintenance end date.')
   approval.update(status='approved',**fields) if standing_grant else approval.update(status='approved',expires_at=stamp(expires))
  else:approval['status']='rejected'
  source='Authenticated local Control Center owner session; explicit exact-target confirmation'
  if action=='approve' and payload.get('consentReplay') is not None:
   replay=payload['consentReplay']
   if not isinstance(replay,dict) or set(replay)!={'requestId','proposalFingerprint','approvedBuildAt'}:raise SafetyError('Exact authenticated build-consent replay required.')
   from product_intake import pending_approved_builds
   if not any(row['requestId']==replay['requestId'] and row['proposalFingerprint']==replay['proposalFingerprint'] and row['approvedBuildAt']==replay['approvedBuildAt'] and row['standingApprovalId']==approval['id'] and row['standingTargetFingerprint']==target and row['standingTaskFingerprint']==task_hash for row in pending_approved_builds(engine)):raise SafetyError('No unchanged authenticated build-consent receipt for standing approval replay.')
   source='Replay of authenticated Approve & Build consent '+replay['proposalFingerprint']+' at '+replay['approvedBuildAt']
  approval['decision']={'actor_kind':'human','actor':'project_owner','recorded_at':stamp(),'source_reference':source}
  atomic_json(engine.approval_path,approvals)
  publication=persist(engine,base,before,approval['id'],action)
  # Recording approval NEVER arms the controller or installs a scheduler.
  return {'approvalId':approval['id'],'status':approval['status'],'armed':False,'installed':False,**publication}

if __name__=='__main__':
 try:
  repo=Path(sys.argv[1]).resolve();payload=json.loads(sys.stdin.read(16385));print(json.dumps(control(repo,payload)))
 except (SafetyError,OSError,ValueError,TypeError,KeyError) as error:
  print(json.dumps({'error':str(error) if isinstance(error,SafetyError) else 'Invalid or unavailable control operation.','kind':'busy' if isinstance(error,BusyError) else 'refused'}));sys.exit(2)
