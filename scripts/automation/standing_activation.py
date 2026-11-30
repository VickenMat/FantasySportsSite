"""Separate exact expanded proposal; historical human/armed receipts never replaced."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import subprocess
from engine import child_environment,SafetyError,atomic_json,read_json,stamp,task_fingerprint,fingerprint,approval_valid,parse_time,now
import development_activation as previous

APPROVAL_ID='DEV-EXPANSION-001'
TASK_ID='AUTO-EXPANSION-001'
SCOPES=['enable_unattended','enable_writable_execution','enable_subtask_creation','enable_service_recovery','enable_historical_acquisition','enable_product_management']
MANIFEST='docs/automation/STANDING_ACTIVATION_MANIFEST.json'
POLICY='docs/automation/STANDING_POLICY.json'

def owner():
 if os.environ.get('AUTOMATION_AGENT_CONTEXT')=='1':raise SafetyError('Specialists cannot change owner activation.')

def sources(engine):
 result=previous._sources(engine)
 names={POLICY,'docs/product/PRODUCT_OWNER_CONTINUATION_SPEC.md','src/ingestion/request-budget.ts', 'reports/historical-acquisition-catalogue.json','reports/historical-acquisition-manifests.json','reports/historical-acquisition-target-proposals.json'}
 for pattern in ['src/ingestion/open-data/*.ts','src/workers/historical-acquisition*.ts','docs/automation/HISTORICAL*json']:
  names.update(str(p.relative_to(engine.owner_root)) for p in engine.owner_root.glob(pattern))
 for name in sorted(names):
  p=previous._rooted(engine,name)
  if not p.is_file():raise SafetyError('Required expanded authority source missing: '+name)
  with p.open('rb') as f:result[name]=hashlib.file_digest(f,'sha256').hexdigest()
 return result

def task(engine):
 found=[t for t in read_json(engine.queue_path)['tasks'] if t['id']==TASK_ID]
 if len(found)!=1 or set(found[0]['authorization_scope']['actions'])!=set(SCOPES):raise SafetyError('Separate expanded activation task required.')
 return found[0]

def candidate(engine):
 from subtasks import LIMITS
 from service_recovery import POLICY as recovery_policy
 from product_management import POLICY as product_policy
 policy=read_json(previous._rooted(engine,POLICY))
 if policy.get('productManagement')!=product_policy or policy['additionalSpendingUsd']!=0 or policy['subtasks']!=LIMITS or policy['recovery']['maxAttemptsPer24h']!=recovery_policy['attemptsPer24Hours'] or policy['recovery']['cooldownSeconds']!=recovery_policy['cooldownSeconds'] or policy['recovery']['targets']!=recovery_policy['targets']:raise SafetyError('Standing resource/policy implementation differs.')
 roots=[t for t in read_json(engine.queue_path)['tasks'] if t['id'] not in {TASK_ID,previous.TASK_ID}]
 # Roots + trusted inheritance algorithm are bound; runtime-derived definitions
 # are revalidated against those roots, not allowed to self-expand a grant.
 grants=[{'taskId':t['id'],'fingerprint':task_fingerprint(t),'development':t.get('development')} for t in roots]
 payload=plistlib.dumps(previous._plist(engine),sort_keys=True)
 return {'version':1,'kind':'EXPANDED_STANDING_AUTHORIZATION','configuration':previous.CONFIGURATION,'policy':policy,'files':sources(engine),'parentGrants':grants,'scheduler':{'label':previous.LABEL,'path':'.automation/launchd/expanded/'+previous.LABEL+'.plist','sha256':hashlib.sha256(payload).hexdigest()},'preservesPreviousApproval':previous.APPROVAL_ID}

def plan(engine,require_approval=False):
 m=read_json(previous._rooted(engine,MANIFEST));current=candidate(engine)
 if m!=current:raise SafetyError('Expanded source/policy/provider/grants/scheduler changed; fresh exact review required.')
 rendered=previous._rooted(engine,m['scheduler']['path'])
 if not rendered.is_file() or hashlib.sha256(rendered.read_bytes()).hexdigest()!=m['scheduler']['sha256']:raise SafetyError('Expanded scheduler bytes missing or changed.')
 t=task(engine);target=fingerprint(m)
 if t['authorization_scope']!={'actions':SCOPES,'target_fingerprint':target,'approval_id':APPROVAL_ID}:raise SafetyError('Expanded task binding changed.')
 result={'approval_id':APPROVAL_ID,'task_id':TASK_ID,'target_fingerprint':target,'task_fingerprint':task_fingerprint(t),'configuration':m['configuration'],'manifest':m}
 if require_approval:
  if not approval_valid(t['authorization_scope'],result['task_fingerprint'],SCOPES,engine.approvals()):raise SafetyError('Exact human expanded approval and future expiration required.')
  approval=next(a for a in engine.approvals()['approvals'] if a['id']==APPROVAL_ID)
  if (parse_time(approval['expires_at'])-parse_time(approval['decision']['recorded_at'])).total_seconds()>m['policy']['maxAuthorizationSeconds']:raise SafetyError('Expanded authorization exceeds the reviewed seven-day period.')
 return result

def ensure_records(engine):
 q=read_json(engine.queue_path);a=engine.approvals()
 if not any(t['id']==TASK_ID for t in q['tasks']):
  q['tasks'].append({'id':TASK_ID,'title':'Review expanded standing authorization','description':'Exact owner review of existing writable development, monotonic subtasks, narrow supervisor recovery and controlled acquisition; no activation from implementation approval.','milestone':'AUTOMATION','priority':100,'dependencies':[],'assigned_role':'operations_engineer','authorization_scope':{'actions':SCOPES,'target_fingerprint':None,'approval_id':APPROVAL_ID},'execution_kind':'implementation_handoff','expected_deliverable':'Separately reviewed seven-day operational authorization','acceptance_criteria':['Human exact-target decision with explicit expiration','Owner pause retained until explicit reactivation','Product/season/evidence and operational database authority remain separate'],'status':'approval_required','attempt_count':0,'last_execution_time':None,'associated_commit':None,'blocker_classification':'EXPANDED_EXACT_OWNER_APPROVAL_REQUIRED'})
  atomic_json(engine.queue_path,q)
 if not any(x['id']==APPROVAL_ID for x in a['approvals']):
  a['approvals'].append({'id':APPROVAL_ID,'exact_proposed_action':'Approve the exact expanded standing development policy, inherited bounded subtasks, verified supervisor recovery and fixed approved-manifest acquisition operator','why_approval_required':'Implementation is approved; expanded runtime security authority remains separately gated','alternatives':['Keep owner pause and existing records','Approve existing development only after a separately reviewed current target'],'recommendation':'Review limits, product/season exclusions and synthetic versus observed evidence; choose an explicit seven-day expiration','expected_consequences':'Bounded subscription development and deterministic operators only within exact reviewed scope; no new provider product/season, DB backfill or paid authority','affected_resources':['Existing canonical task/state records','Exact parent file/data grants','Verified application supervisor only','Shared provider request budget and immutable evidence storage','Existing development launchd label'],'target_fingerprint':None,'task_fingerprint':None,'scope':SCOPES,'expires_at':None,'status':'pending','decision':None})
  atomic_json(engine.approval_path,a)

def prepare(engine,persist_owner=False):
 owner()
 with engine.lock(),engine.lock('authorization',True):
  if persist_owner:
   from authorization_persistence import require_clean_base
   base=require_clean_base(engine);before=engine.approvals()
  life=read_json(engine.runtime/'workspace/lifecycle.json',{})
  if engine.control()['mode']!='paused' or not life.get('ownerPause'):raise SafetyError('Expanded preparation requires persisted owner pause.')
  ensure_records(engine)
  approvals=engine.approvals();a=next((a for a in approvals['approvals'] if a['id']==APPROVAL_ID),None)
  if not a or a['status']!='pending' or a.get('decision') is not None:raise SafetyError('A distinct pending undecided expanded approval is required; human decision history cannot be replaced.')
  prior_approval=json.loads(json.dumps(a))
  current_queue=read_json(engine.queue_path);current_task=next(t for t in current_queue['tasks'] if t['id']==TASK_ID)
  if set(current_task['authorization_scope']['actions'])!=set(SCOPES) or set(a.get('scope',[]))!=set(SCOPES):
   prior={'task':current_task,'approval':a,'preservedAt':stamp()}
   atomic_json(engine.runtime/'approval-history'/('pending-scope-'+fingerprint({'task':current_task,'approval':a})+'.json'),prior)
   current_task['authorization_scope']['actions']=SCOPES
   a['scope']=SCOPES
   a['exact_proposed_action']='Approve the consolidated exact standing development policy, inherited bounded subtasks, verified supervisor recovery, fixed approved-manifest acquisition and bounded Product Management analysis/intake; owner pause remains in force until explicit resume'
   atomic_json(engine.queue_path,current_queue)
  old=read_json(engine.owner_root/MANIFEST,{})
  m=candidate(engine)
  if old and old!=m:atomic_json(engine.runtime/'approval-history'/(fingerprint(old)+'.json'),{'manifest':old,'approval':prior_approval,'preservedAt':stamp()})
  previous._atomic_bytes(engine.owner_root/m['scheduler']['path'],plistlib.dumps(previous._plist(engine),sort_keys=True))
  atomic_json(engine.owner_root/MANIFEST,m)
  q=read_json(engine.queue_path);t=next(t for t in q['tasks'] if t['id']==TASK_ID);t['authorization_scope']={'actions':SCOPES,'target_fingerprint':fingerprint(m),'approval_id':APPROVAL_ID}
  a.update(target_fingerprint=fingerprint(m),task_fingerprint=task_fingerprint(t),status='pending',decision=None,expires_at=None)
  atomic_json(engine.queue_path,q);atomic_json(engine.approval_path,approvals)
  result={k:v for k,v in plan(engine).items() if k!='manifest'}|{'armed':False,'installed':False,'ownerPaused':True}
  if persist_owner:
   from authorization_persistence import persist,QUEUE,TASKS
   result.update(persist(engine,base,before,APPROVAL_ID,'prepare_existing',(QUEUE,TASKS,MANIFEST)))
  return result

def verify_armed(engine):
 receipt=read_json(engine.runtime/'standing-activation.json',{})
 if receipt.get('approval_id') in {'DEV-MAINTENANCE-001','DEV-USABILITY-001'} or (isinstance(receipt.get('approval_id'),str) and re.fullmatch(r'DEV-PERSISTENT-\d{3}',receipt['approval_id'])):
  from maintenance_activation import verify_armed as verify_maintenance
  return verify_maintenance(engine,approval_id=receipt['approval_id'])
 p=plan(engine,True);r=read_json(engine.runtime/'standing-activation.json',{})
 if r.get('status')!='armed' or any(r.get(k)!=p[k] for k in ['approval_id','task_id','target_fingerprint','task_fingerprint']):raise SafetyError('Expanded authority is not separately armed.')
 return p

def runtime_guard(engine):
 p=verify_armed(engine);life=read_json(engine.runtime/'workspace/lifecycle.json',{})
 if engine.control()['mode']!='development_autonomous' or life.get('ownerPause') or life.get('drain'):raise SafetyError('Owner pause/travel/emergency prevents automatic expansion actions.')
 return p

def verify_subtasks(engine):
 owner()
 return runtime_guard(engine)

def verify_service_recovery(engine,policy_fingerprint):
 owner()
 p=runtime_guard(engine)
 from service_recovery import POLICY_FP
 if policy_fingerprint!=POLICY_FP:raise SafetyError('Recovery policy changed.')
 return p

def verify_acquisition(engine,manifest_fingerprint):
 owner()
 p=runtime_guard(engine)
 if manifest_fingerprint not in p['manifest']['policy']['approvedAcquisitionManifestFingerprints']:raise SafetyError('No exact product/season/purpose acquisition permission in standing grant.')
 a=next(a for a in engine.approvals()['approvals'] if a['id']==p['approval_id'])
 return {'authorized':True,'manifestFingerprint':manifest_fingerprint,'authorizationFingerprint':p['target_fingerprint'],'expiresAt':a['expires_at']}

def activate(engine):
 owner()
 with engine.lock():
  p=plan(engine,True);life=read_json(engine.runtime/'workspace/lifecycle.json',{})
  if engine.control()['mode']!='paused' or not life.get('ownerPause'):raise SafetyError('Arm only while owner pause remains persisted.')
  receipt={k:p[k] for k in ['approval_id','task_id','target_fingerprint','task_fingerprint','configuration']};receipt.update(status='armed',at=stamp(),scheduler_installed=False)
  atomic_json(engine.runtime/'standing-activation.json',receipt);engine.event('owner_armed_expanded_policy',target_fingerprint=p['target_fingerprint'])
  return {'armed':True,'ownerPaused':True,'resumed':False,'targetFingerprint':p['target_fingerprint']}

def install(engine,expected_approval_id=None):
 owner()
 with engine.lock():
  p=verify_armed(engine)
  if expected_approval_id is not None and p['approval_id']!=expected_approval_id:raise SafetyError('Installed scope must match the exact requested review identity.')
  if engine.control()['mode']!='paused' or not read_json(engine.runtime/'workspace/lifecycle.json',{}).get('ownerPause'):raise SafetyError('Scheduler replacement requires persisted owner pause.')
  destination=previous._destination();old=read_json(engine.runtime/'development-installation.json',{})
  if old.get('label')!=previous.LABEL or old.get('destination')!=str(destination) or old.get('status')!='installed' or destination.is_symlink() or not destination.is_file() or hashlib.sha256(destination.read_bytes()).hexdigest()!=old.get('sha256'):raise SafetyError('Prior installed scheduler ownership must match exactly.')
  atomic_json(engine.runtime/'approval-history'/('previous-installed-'+old['sha256']+'.json'),{'installation':old,'armed':read_json(engine.runtime/'development-activation.json',{}),'preservedAt':stamp()})
  payload=(engine.owner_root/p['manifest']['scheduler']['path']).read_bytes()
  record={'label':previous.LABEL,'destination':str(destination),'sha256':hashlib.sha256(payload).hexdigest(),'target_fingerprint':p['target_fingerprint'],'status':'prepared_for_install','at':stamp()}
  atomic_json(engine.runtime/'standing-installation.json',record)
  if previous._job_loaded():previous._launchctl(['bootout','gui/'+str(os.getuid())+'/'+previous.LABEL])
  previous._atomic_bytes(destination,payload)
  previous._launchctl(['bootstrap','gui/'+str(os.getuid()),str(destination)])
  record['status']='installed';atomic_json(engine.runtime/'standing-installation.json',record)
  armed=read_json(engine.runtime/'standing-activation.json');armed['scheduler_installed']=True;atomic_json(engine.runtime/'standing-activation.json',armed)
  return {'installed':True,'ownerPaused':True,'resumed':False}

def status(engine):
 try:p=verify_armed(engine);active=engine.control()['mode']=='development_autonomous' and not read_json(engine.runtime/'workspace/lifecycle.json',{}).get('ownerPause') and not read_json(engine.runtime/'workspace/lifecycle.json',{}).get('drain');why='Exact expanded policy armed; current owner admission still applies.'
 except (SafetyError,OSError,ValueError):active=False;why='Expanded execution awaits exact owner review/arming; old approval cannot authorize changed sources.'
 from subtasks import status as subtasks_status
 try:
  from service_recovery import status as recovery_status
  recovery=recovery_status(engine)
 except (ImportError,SafetyError,OSError,ValueError):recovery={'active':False,'reason':'Recovery diagnostics unavailable; no operation permitted.'}
 acquisition=read_json(engine.owner_root/'reports/historical-acquisition-status.json',{'requests':[],'providers':[],'manifests':[],'reason':'Historical diagnosis in preparation; no acquisition activated.'})
 try:
  observed=subprocess.run(['/opt/homebrew/bin/node','--import','tsx','src/workers/historical-acquisition.ts','--status'],cwd=engine.owner_root,env=child_environment(),capture_output=True,timeout=8)
  if observed.returncode or len(observed.stdout)>262144:raise SafetyError('Bounded acquisition receipt projection unavailable.')
  live=json.loads(observed.stdout);runtime=live.get('runtime',{});receipts=runtime.get('requests',[])
  acquisition=live
  acquisition['requests']=[*live.get('requests',[]),*[{**r,'id':'receipt:'+r.get('receiptId','unknown'),'quarantinedRecords':r.get('quarantined')} for r in receipts]]
  complete=runtime.get('coverage',{}).get('observedReceipts')==len(receipts) and runtime.get('coverage',{}).get('truncated') is False
  def measured(key):return sum(r[key] for r in receipts) if complete and all(isinstance(r.get(key),int) for r in receipts) else None
  acquisition['summary']={'requests':len(receipts),'retrievedBytes':measured('retrievedBytes'),'quarantinedRecords':measured('quarantined'),'requestsLastMinute':None,'requestsLastHour':None}
  acquisition['coverage']='Pinned proposals plus bounded own immutable execution receipts; shared rate-window consumption is not observed here.'
 except (OSError,subprocess.SubprocessError,ValueError,SafetyError,TypeError,KeyError):
  acquisition['runtime']={'available':False,'reason':'Own receipt projection unavailable; no runtime activity or quota is inferred.'}

 valid=False;valid_reason='Current sources or exact approval/arming are invalid; owner review is required.'
 try:verify_armed(engine);valid=True;valid_reason='Exact expanded approval/source/arming verified; owner pause still controls admission.'
 except (SafetyError,OSError,ValueError):
  try:previous.verify_armed(engine);valid=True;valid_reason='Exact prior development authority verified; expanded actions remain excluded.'
  except (SafetyError,OSError,ValueError):pass
 activation={'valid':valid,'reason':valid_reason,'armed':read_json(engine.runtime/'standing-activation.json',{}).get('status')=='armed' or read_json(engine.runtime/'development-activation.json',{}).get('status')=='armed','installed':read_json(engine.runtime/'standing-installation.json',{}).get('status')=='installed' or read_json(engine.runtime/'development-installation.json',{}).get('status')=='installed','scope':read_json(engine.runtime/'standing-activation.json',{}).get('approval_id') if (engine.runtime/'standing-activation.json').exists() else previous.APPROVAL_ID}
 return {'activation':activation,'active':active,'approvalId':read_json(engine.runtime/'standing-activation.json',{}).get('approval_id',APPROVAL_ID),'reason':why,'policy':read_json(engine.owner_root/POLICY),'subtasks':subtasks_status(engine),'recovery':recovery,'acquisition':acquisition}


def automatic_operations(engine):
 """One existing cycle, shared model budget; no secondary queue or scheduler."""
 consent_recovery=recover_consented_build(engine)
 try:runtime_guard(engine)
 except (SafetyError,OSError,ValueError):return {'performed':False,'reason':'Expanded authority or owner admission inactive','consentedBuildRecovery':consent_recovery}
 from standing_duration import one_time
 if one_time(engine):return {'performed':False,'reason':'One-time authorization covers one writable task attempt, not separate planning or operators.'}
 from product_intake import flush_approved
 from product_management import plan_pending
 from service_recovery import status as recovery_status,run
 from product_intake import reconcile_approved_builds
 result={'publication':flush_approved(engine),'consentedBuildRecovery':consent_recovery,'approvedBuilds':reconcile_approved_builds(engine)}
 snapshot=recovery_status(engine)
 for target in snapshot['eligibleTargets']:
  if target['eligible']:
   try:result['recovery']=run(engine,target['serviceId'])
   except SafetyError:result['recovery']={'performed':False,'reason':'Eligibility changed; inspect intervention state'}
   break
 try:result['planning']=plan_pending(engine)
 except (SafetyError,OSError,ValueError):result['planning']={'executed':0,'reason':'Product planning awaits current authority, source or capacity'}
 return result


def replay_exact_build_consent(engine,receipt):
 from importlib.util import spec_from_file_location,module_from_spec
 bridge_path=engine.owner_root/'control-center/bridge.py'
 spec=spec_from_file_location('consented_owner_bridge',bridge_path)
 if spec is None or spec.loader is None:raise SafetyError('Trusted owner bridge unavailable.')
 bridge=module_from_spec(spec);spec.loader.exec_module(bridge)
 return bridge.control(engine.owner_root,{'action':'approve','approvalId':receipt['standingApprovalId'],'targetFingerprint':receipt['standingTargetFingerprint'],'taskFingerprint':receipt['standingTaskFingerprint'],'duration':'until_revoked','confirmed':True,'consentReplay':{'requestId':receipt['requestId'],'proposalFingerprint':receipt['proposalFingerprint'],'approvedBuildAt':receipt['approvedBuildAt']}})

def recover_consented_build(engine):
 """Retry an already recorded exact owner choice on the existing owned cycle."""
 from product_intake import pending_approved_builds
 from authorization_persistence import pending,retry_push
 from standing_duration import status,resume_development
 from workspace import Workspace
 from maintenance_activation import plan,persistent
 receipts=pending_approved_builds(engine)
 if not receipts:return {'attempted':False}
 if engine.control().get('mode')=='emergency_stop' or read_json(engine.run_path,{}):return {'attempted':False,'reason':'Current stop or live execution remains authoritative'}
 lifecycle=read_json(engine.runtime/'workspace/lifecycle.json',{})
 for receipt in receipts[:1]:
  approval_id=receipt.get('standingApprovalId')
  if not persistent(str(approval_id)) or not receipt.get('approvedBuildAt') or not lifecycle.get('ownerPause'):continue
  recovery_path=engine.runtime/'consented-build-recovery.json'
  recovery=read_json(recovery_path,{})
  key=receipt['proposalFingerprint']
  attempt=recovery.get(key,{})
  if attempt.get('count',0)>=3:return {'attempted':False,'reason':'Bounded recovery exhausted; preserve owner pause for exact review'}
  if attempt.get('at') and (now()-parse_time(attempt['at'])).total_seconds()<1800:return {'attempted':False,'reason':'Bounded recovery cooldown'}
  try:
   if lifecycle.get('requestedAt') and parse_time(lifecycle['requestedAt'])>parse_time(receipt['approvedBuildAt']) and lifecycle.get('purpose')!='approved_build_recovery':return {'attempted':False,'reason':'A later owner pause supersedes the build consent'}
   approval=next((a for a in engine.approvals()['approvals'] if a['id']==approval_id),None)
   if not approval or approval['status'] not in {'pending','approved'} or approval.get('target_fingerprint')!=receipt.get('standingTargetFingerprint') or approval.get('task_fingerprint')!=receipt.get('standingTaskFingerprint'):return {'attempted':False,'reason':'No unchanged exact reviewable standing target'}
   current=plan(engine,approval['status']=='approved',approval_id)
   if current['target_fingerprint']!=receipt['standingTargetFingerprint'] or current['task_fingerprint']!=receipt['standingTaskFingerprint']:return {'attempted':False,'reason':'Prepared exact target changed'}
   recovery[key]={'count':int(attempt.get('count',0))+1,'at':stamp(),'approvalId':approval_id}
   atomic_json(recovery_path,recovery)
   if approval['status']=='pending':
    # This is a replay of the authenticated, immutable Approve & Build receipt.
    # The bridge repeats every exact-source and clean-primary-checkout guard.
    recorded=replay_exact_build_consent(engine,receipt)
    if recorded.get('status')!='approved':raise SafetyError('Exact consent replay did not record the standing decision.')
    engine.event('consented_build_standing_approval_replayed',approval_id=approval_id,request_id=receipt['requestId'],proposal_fingerprint=key)
   checkpoint=pending(engine)
   if checkpoint.get('push_pending'):
    with engine.lock(),engine.lock('authorization',True):retry_push(engine)
   if pending(engine).get('push_pending'):return {'attempted':True,'resumed':False,'reason':'Exact authorization publication remains pending'}
   if status(engine)['active']:
    Workspace(engine.owner_root).action('resume',{'confirmed':True})
   else:resume_development(engine,{'approvalId':approval_id,'targetFingerprint':receipt['standingTargetFingerprint'],'taskFingerprint':receipt['standingTaskFingerprint'],'confirmed':True})
   return {'attempted':True,'resumed':engine.control().get('mode')=='development_autonomous' and not read_json(engine.runtime/'workspace/lifecycle.json',{}).get('ownerPause')}
  except (SafetyError,OSError,ValueError):return {'attempted':True,'resumed':False,'reason':'Existing exact consent could not safely resume; retain pause and retry within current limits'}
 return {'attempted':False}


def verify_evidence_handoff(engine,handoff_fingerprint,target_task):
 owner();p=runtime_guard(engine)
 if handoff_fingerprint not in p['manifest']['policy'].get('approvedEvidenceHandoffFingerprints',[]) or {'fingerprint':handoff_fingerprint,'targetTask':target_task} not in p['manifest']['policy'].get('approvedEvidenceHandoffBindings',[]):raise SafetyError('No exact reviewed evidence handoff and target-task permission.')
 target=next((t for t in engine.queue()['tasks'] if t['id']==target_task),None)
 if not target or target.get('subtask') or target_task not in {x['taskId'] for x in p['manifest']['parentGrants']}:raise SafetyError('No exact inherited root task for evidence handoff.')
 a=next(a for a in engine.approvals()['approvals'] if a['id']==p['approval_id'])
 return {'authorized':True,'handoffFingerprint':handoff_fingerprint,'targetTask':target_task,'authorizationFingerprint':p['target_fingerprint'],'expiresAt':a['expires_at'],'permittedDatasets':target.get('development',{}).get('datasets',[])}
