"""Separate maintenance review; retain both established approval identities."""
from __future__ import annotations
import hashlib,datetime as dt,plistlib,re
from engine import SafetyError,atomic_json,read_json,stamp,fingerprint,task_fingerprint,approval_valid,parse_time
import standing_activation as standing
import development_activation as previous
APPROVAL_ID='DEV-MAINTENANCE-001'
TASK_ID='AUTO-MAINTENANCE-001'
MANIFEST='docs/automation/MAINTENANCE_ACTIVATION_MANIFEST.json'
SCOPES=standing.SCOPES
USABILITY_APPROVAL_ID='DEV-USABILITY-001'
PERSISTENT_APPROVAL_ID='DEV-PERSISTENT-001'
REVIEWS={PERSISTENT_APPROVAL_ID:{'task':'AUTO-PERSISTENT-001','manifest':'docs/automation/PERSISTENT_ACTIVATION_MANIFEST.json','folder':'persistent','kind':'REVOCABLE_STANDING_DEVELOPMENT'},APPROVAL_ID:{'task':TASK_ID,'manifest':MANIFEST,'folder':'maintenance','kind':'APPROVED_MAINTENANCE_BATCH_AUTHORIZATION'},USABILITY_APPROVAL_ID:{'task':'AUTO-USABILITY-001','manifest':'docs/automation/USABILITY_ACTIVATION_MANIFEST.json','folder':'usability','kind':'OWNER_INTERFACE_AND_APPROVED_MAINTENANCE'}}
def review(approval_id):
 if re.fullmatch(r'DEV-PERSISTENT-\d{3}',approval_id) and approval_id!=PERSISTENT_APPROVAL_ID:
  suffix=approval_id.rsplit('-',1)[1]
  return {'task':'AUTO-PERSISTENT-'+suffix,'manifest':'docs/automation/PERSISTENT_ACTIVATION_MANIFEST-'+suffix+'.json','folder':'persistent','kind':'REVOCABLE_STANDING_DEVELOPMENT'}
 if approval_id not in REVIEWS:raise SafetyError('Unknown exact runtime review identity.')
 return REVIEWS[approval_id]

def persistent(approval_id):return bool(re.fullmatch(r'DEV-PERSISTENT-\d{3}',approval_id))

FEATURE_FIRST_ID='DEV-PERSISTENT-007'
RELIABILITY_ID='DEV-PERSISTENT-008'
AGENTS_UI_ID='DEV-PERSISTENT-009'
PRODUCT_BATCH_ID='DEV-PERSISTENT-010'
OWNER_FLOW_ID='DEV-PERSISTENT-011'
FEATURE_FIRST_TASKS=['APP-FEATURE-021','APP-FEATURE-022','APP-FEATURE-023','APP-FEATURE-024','APP-FEATURE-025']
PRODUCT_BATCH_TASKS=['APP-BATCH-A1-001','APP-BATCH-A2-002','APP-BATCH-B1-003','APP-BATCH-B2-004','APP-BATCH-C-005','APP-BATCH-D-006','PH-004','PH-005','PH-006']

def assert_feature_first_grants(engine,previous,proposed):
 old=previous['parentGrants'];new=proposed['parentGrants']
 if new[:len(old)]!=old or [row['taskId'] for row in new[len(old):]]!=FEATURE_FIRST_TASKS:
  raise SafetyError('Feature-first successor may only append the exact five reviewed tasks; prior grants must remain unchanged.')
 from development import validate_development
 grants=read_json(engine.owner_root/'docs/automation/DEVELOPMENT_TASKS.json',{})
 tasks={task['id']:task for task in engine.queue()['tasks']}
 for task_id in FEATURE_FIRST_TASKS[:4]:
  task=tasks[task_id];development=validate_development(task['development'])
  if task['milestone']!='MAINTENANCE' or task['status']!='ready' or task['execution_kind']!='writable_implementation' or task['assigned_role']!='software_engineer' or task['authorization_scope']!={'actions':['read_files','implement','run_tests','git_commit','git_push'],'target_fingerprint':None,'approval_id':None} or development['datasets'] or development['model_seconds']>900 or development['test_seconds']>600 or not development['push']:
   raise SafetyError('Feature-first executable task exceeds the exact bounded local application profile.')
  if grants.get('tasks',{}).get(task_id)!={'task_fingerprint':task_fingerprint(task),'development':development}:
   raise SafetyError('Feature-first executable task lacks its exact owner-maintained development grant.')
 hold=tasks[FEATURE_FIRST_TASKS[-1]]
 if hold['status']!='blocked' or hold['blocker_classification']!='TRUSTED_DB_BROWSER_EXECUTION_PROFILE_UNAVAILABLE' or hold.get('development') is not None:
  raise SafetyError('Trusted acceptance must remain a non-executable capability hold.')

def assert_product_batch_grants(engine,previous,proposed):
 old=previous['parentGrants'];new=proposed['parentGrants']
 if new[:len(old)]!=old or [row['taskId'] for row in new[len(old):]]!=PRODUCT_BATCH_TASKS:
  raise SafetyError('Product batch successor may only append the exact nine reviewed tasks; prior grants must remain unchanged.')
 from development import validate_development
 grants=read_json(engine.owner_root/'docs/automation/DEVELOPMENT_TASKS.json',{}).get('tasks',{})
 tasks={task['id']:task for task in engine.queue()['tasks']}
 for task_id in [PRODUCT_BATCH_TASKS[i] for i in (0,2,3,4)]:
  task=tasks[task_id];development=validate_development(task['development'])
  if task['milestone']!='MAINTENANCE' or task['status']!='ready' or task['execution_kind']!='writable_implementation' or task['assigned_role']!='software_engineer' or task['authorization_scope']!={'actions':['read_files','implement','run_tests','git_commit','git_push'],'target_fingerprint':None,'approval_id':None} or development['datasets'] or development['model_seconds']>900 or development['test_seconds']>600 or not development['push']:
   raise SafetyError('Product batch executable task exceeds the bounded local application profile.')
  if grants.get(task_id)!={'task_fingerprint':task_fingerprint(task),'development':development}:
   raise SafetyError('Product batch executable task lacks its exact owner-maintained development grant.')
 for task_id,classification,role in [(PRODUCT_BATCH_TASKS[1],'TRUSTED_DB_BROWSER_PERFORMANCE_PROFILE_UNAVAILABLE','independent_reviewer'),(PRODUCT_BATCH_TASKS[5],'TRADE_VALUATION_METHODOLOGY_DECISION_REQUIRED','independent_reviewer'),('PH-004','TRUSTED_DB_BROWSER_SECURITY_PROFILE_UNAVAILABLE','independent_reviewer'),('PH-005','PROTECTED_SCORING_PROFILING_REVIEW_REQUIRED','simulation_scientist'),('PH-006','TRUSTED_LOAD_PROFILE_UNAVAILABLE','operations_engineer')]:
  task=tasks[task_id]
  if task['status']!='blocked' or task['blocker_classification']!=classification or task.get('development') is not None or task_id in grants or task['assigned_role']!=role or task['execution_kind']!='implementation_handoff' or task['authorization_scope']!={'actions':['read_files','review_code'],'target_fingerprint':None,'approval_id':None}:
   raise SafetyError('Product batch capability and methodology holds must remain non-executable.')


def task(engine,approval_id=APPROVAL_ID):
 cfg=review(approval_id)
 found=[t for t in engine.queue()['tasks'] if t['id']==cfg['task']]
 if len(found)!=1 or set(found[0]['authorization_scope']['actions'])!=set(SCOPES):raise SafetyError('Separate exact maintenance review task required.')
 return found[0]

def candidate(engine,approval_id=APPROVAL_ID):
 cfg=review(approval_id)
 value=standing.candidate(engine)
 value['kind']=cfg['kind'];value['approvalId']=approval_id
 value['parentGrants']=[g for g in value['parentGrants'] if g['taskId'] not in {r['task'] for r in REVIEWS.values()} and not re.fullmatch(r'AUTO-PERSISTENT-\d{3}',g['taskId'])]
 value['preservesPreviousApprovals']=[previous.APPROVAL_ID,standing.APPROVAL_ID]+([APPROVAL_ID] if approval_id==USABILITY_APPROVAL_ID or persistent(approval_id) else [])
 if persistent(approval_id) and int(approval_id.rsplit('-',1)[1])>=11:
  from development import ORDINARY_DEVELOPMENT_POLICY
  value['policy']={**value['policy'],'ordinaryDevelopment':ORDINARY_DEVELOPMENT_POLICY}
 name='docs/automation/MAINTENANCE_BATCH.json';path=previous._rooted(engine,name)
 value['files'][name]=hashlib.sha256(path.read_bytes()).hexdigest()
 if approval_id==USABILITY_APPROVAL_ID or persistent(approval_id):
  prior=next((a for a in engine.approvals()['approvals'] if a['id']==APPROVAL_ID and a['status']=='approved'),None)
  if not prior or not prior.get('expires_at'):raise SafetyError('Existing approved maintenance expiry required for UI continuation.')
  approved=read_json(previous._rooted(engine,MANIFEST))
  if fingerprint(approved)!=prior.get('target_fingerprint'):raise SafetyError('Previously approved maintenance manifest must remain exact.')
  if approval_id==RELIABILITY_ID:
   if value['configuration'].get('daily_model_launch_limit')!=16 or approved['configuration'].get('daily_model_launch_limit')!=16:raise SafetyError('Exact current 16-reservation baseline required.')
   value['configuration']={**value['configuration'],'daily_model_launch_limit':64}
  elif persistent(approval_id) and int(approval_id.rsplit('-',1)[1])>8:
   reliability=next((a for a in engine.approvals()['approvals'] if a['id']==RELIABILITY_ID and a['status']=='approved'),None)
   reviewed=read_json(engine.owner_root/review(RELIABILITY_ID)['manifest'],{})
   if not reliability or fingerprint(reviewed)!=reliability['target_fingerprint'] or reviewed.get('configuration',{}).get('daily_model_launch_limit')!=64 or value['configuration'].get('daily_model_launch_limit')!=16:
    raise SafetyError('The approved 64-reservation predecessor must remain exact.')
   value['configuration']={**value['configuration'],'daily_model_launch_limit':64}
  for field in ['configuration','policy','preservesPreviousApproval']:
   baseline={**approved['configuration'],'daily_model_launch_limit':64} if field=='configuration' and persistent(approval_id) and int(approval_id.rsplit('-',1)[1])>=8 else {**approved['policy'],'ordinaryDevelopment':value['policy']['ordinaryDevelopment']} if field=='policy' and persistent(approval_id) and int(approval_id.rsplit('-',1)[1])>=11 else approved.get(field)
   if value.get(field)!=baseline:raise SafetyError('Interface continuation cannot change maintenance '+field+'.')
  if approval_id==FEATURE_FIRST_ID:
   assert_feature_first_grants(engine,approved,value)
  elif approval_id==PRODUCT_BATCH_ID:
   predecessor=next((a for a in engine.approvals()['approvals'] if a['id']==AGENTS_UI_ID and a['status']=='approved'),None)
   baseline=read_json(engine.owner_root/review(AGENTS_UI_ID)['manifest'],{})
   if not predecessor or fingerprint(baseline)!=predecessor['target_fingerprint']:raise SafetyError('The approved Agents-page predecessor must remain exact.')
   assert_product_batch_grants(engine,baseline,value)
  elif persistent(approval_id) and int(approval_id.rsplit('-',1)[1])>7:
   grants_id=PRODUCT_BATCH_ID if int(approval_id.rsplit('-',1)[1])>10 else FEATURE_FIRST_ID
   grants_approval=next((a for a in engine.approvals()['approvals'] if a['id']==grants_id and a['status']=='approved'),None)
   baseline=read_json(engine.owner_root/review(grants_id)['manifest'],{})
   if not grants_approval or fingerprint(baseline)!=grants_approval['target_fingerprint'] or value.get('parentGrants')!=baseline.get('parentGrants'):
    raise SafetyError('The approved standing task grants changed; a separate expanded review is required.')
   if int(approval_id.rsplit('-',1)[1])>11:
    owner_flow=next((a for a in engine.approvals()['approvals'] if a['id']==OWNER_FLOW_ID and a['status']=='approved'),None)
    reviewed=read_json(engine.owner_root/review(OWNER_FLOW_ID)['manifest'],{})
    if not owner_flow or fingerprint(reviewed)!=owner_flow['target_fingerprint'] or value['policy']!=reviewed['policy']:
     raise SafetyError('The approved bounded ordinary development policy changed; a separate exact review is required.')
  elif value.get('parentGrants')!=approved.get('parentGrants'):
   raise SafetyError('Interface continuation cannot change maintenance parentGrants.')
  if value['files'].get('docs/automation/MAINTENANCE_BATCH.json')!=approved['files'].get('docs/automation/MAINTENANCE_BATCH.json'):raise SafetyError('Interface continuation cannot change the approved maintenance batch.')
  if {k:v for k,v in value['scheduler'].items() if k!='path'}!={k:v for k,v in approved['scheduler'].items() if k!='path'}:raise SafetyError('Interface continuation cannot change scheduler authority.')
  value['previousMaintenanceTarget']=fingerprint(approved)
  if approval_id==USABILITY_APPROVAL_ID:value['continuationExpiresAt']=prior['expires_at']
  else:
   value['preservesPreviousApprovals'].append(USABILITY_APPROVAL_ID)
   value['policy']={k:v for k,v in value['policy'].items() if k!='maxAuthorizationSeconds'}
   value['policy']['standingDuration']={'default':'until_revoked','supported':['until_revoked','one_time','temporary'],'temporaryPresetsSeconds':{'1h':3600,'24h':86400,'7d':604800,'30d':2592000},'oneTimeBoundary':'One complete task attempt, including tests and independent review; capacity waits do not consume it.','legacyExpiryPreserved':True}
  name='docs/product/CONTROL_CENTER_USABILITY_SPEC.md';value['files'][name]=hashlib.sha256(previous._rooted(engine,name).read_bytes()).hexdigest()
 value['scheduler']['path']='.automation/launchd/'+cfg['folder']+'/'+previous.LABEL+'.plist'
 return value

def plan(engine,require_approval=False,approval_id=APPROVAL_ID):
 cfg=review(approval_id)
 manifest=read_json(previous._rooted(engine,cfg['manifest']));current=candidate(engine,approval_id)
 if manifest!=current:raise SafetyError('Maintenance source/grant/policy changed; fresh batch review required.')
 path=previous._rooted(engine,manifest['scheduler']['path'])
 if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=manifest['scheduler']['sha256']:raise SafetyError('Exact maintenance scheduler bytes required.')
 t=task(engine,approval_id);target=fingerprint(manifest)
 if t['authorization_scope']!={'actions':SCOPES,'target_fingerprint':target,'approval_id':approval_id}:raise SafetyError('Maintenance review task binding changed.')
 result={'approval_id':approval_id,'task_id':cfg['task'],'target_fingerprint':target,'task_fingerprint':task_fingerprint(t),'configuration':manifest['configuration'],'manifest':manifest}
 if require_approval:
  if not approval_valid(t['authorization_scope'],result['task_fingerprint'],SCOPES,engine.approvals()):raise SafetyError('Exact human maintenance approval with future expiry required.')
  a=next(a for a in engine.approvals()['approvals'] if a['id']==approval_id)
  if approval_id==USABILITY_APPROVAL_ID and parse_time(a['expires_at'])>parse_time(manifest['continuationExpiresAt']):raise SafetyError('Interface continuation cannot extend the approved maintenance expiry.')
  if persistent(approval_id):
   from standing_duration import assert_duration_current
   assert_duration_current(engine,a)
  elif (parse_time(a['expires_at'])-parse_time(a['decision']['recorded_at'])).total_seconds()>manifest['policy']['maxAuthorizationSeconds']:raise SafetyError('Maintenance authorization exceeds the existing seven-day envelope.')
 return result

def prepare(engine,approval_id=APPROVAL_ID,persist_owner=False):
 cfg=review(approval_id)
 standing.owner()
 with engine.lock(),engine.lock('authorization',True):
  if persist_owner:
   from authorization_persistence import require_clean_base
   base=require_clean_base(engine);before=engine.approvals()
  if engine.control()['mode']!='paused' or not read_json(engine.runtime/'workspace/lifecycle.json',{}).get('ownerPause'):raise SafetyError('Persisted owner pause required.')
  queue=engine.queue();approvals=engine.approvals();a=next((a for a in approvals['approvals'] if a['id']==approval_id),None)
  if a and (a['status']!='pending' or a.get('decision') is not None):raise SafetyError('Decided maintenance review cannot be replaced.')
  t=next((t for t in queue['tasks'] if t['id']==cfg['task']),None)
  if not t:
   t={'id':cfg['task'],'title':'Approve and begin the consolidated maintenance batch','description':'One exact review covering owner-approved17 proposals:10 executable offline phases and7 technical DB/browser capability holds. Preserve both prior human approval records, all counters and existing restrictions. A subsequent explicit owner approve-and-start instruction permits the coordinator to arm/install/resume without individual grant or routine testing administration.','milestone':'AUTOMATION','priority':500,'dependencies':[],'assigned_role':'operations_engineer','authorization_scope':{'actions':SCOPES,'target_fingerprint':None,'approval_id':approval_id},'execution_kind':'implementation_handoff','expected_deliverable':'Exact bounded maintenance runtime approval','acceptance_criteria':['Exact human review with explicit expiry within seven days','No inherited authority from either older approval','No budget reset, new source rights, operational writes or scientific acceptance'],'status':'approval_required','attempt_count':0,'last_execution_time':None,'associated_commit':None,'blocker_classification':'CONSOLIDATED_MAINTENANCE_REVIEW_REQUIRED'};queue['tasks'].append(t)
  if not a:
   a={'id':approval_id,'exact_proposed_action':'Approve and begin the owner-authorized maintenance batch:10 offline phases,7 registered DB/browser capability holds; coordinator handles worktrees, checks, independent review and verified pushes.','why_approval_required':'Existing product approval is confirmed; new exact file/check/data grants change the runtime target. Neither prior approved identity is replaced.','alternatives':['Keep the batch paused'],'recommendation':'One consolidated exact review, then coordinator handles activation and budget-limited scheduling.','expected_consequences':'No model starts before owner admission and shared local/provider capacity; current earliest local reservation expiry is displayed live.','affected_resources':['17 canonical maintenance tasks','10 exact offline file/check/data grants','Existing owned development scheduler only'],'target_fingerprint':None,'task_fingerprint':None,'scope':SCOPES,'expires_at':None,'status':'pending','decision':None};approvals['approvals'].append(a)
  if approval_id==USABILITY_APPROVAL_ID:
   t['title']='Review the simpler owner interface and continue approved work'
   t['description']='The owner authorized the usability redesign. Continue the already approved17-item maintenance batch with the same exact grants, limits, security and expiry boundary; review updated owner-facing controls and source hashes only. Preserve every previous human decision and history. One explicit approval-and-continue lets the coordinator handle the existing arming/install/resume steps.'
   a['exact_proposed_action']='Approve the simpler Control Center and continue the already approved maintenance batch. Same10 offline phases,7 testing capability holds, unchanged limits/data rights/spending.'
   a['why_approval_required']='Owner-facing control and consent UI changed. Exact UI-source review is required; product work and individual grants are already approved.'
  if persistent(approval_id):
   t['title']='Review persistent, revocable standing development authorization'
   t['description']='One consolidated exact review of the existing maintenance grants with until-revoked, one-time or preset temporary duration. Revocation and changed security sources fail closed. Preserve all prior decisions, counters, task history and restrictions.'
   t['acceptance_criteria']=['Exact human review with the selected standing duration','No inherited authority from earlier approvals','No budget reset, new source rights, operational writes or scientific acceptance']
   a.update(duration='until_revoked',expires_at=None)
   a['exact_proposed_action']='Authorize the unchanged maintenance development scope until revoked, with explicit one-time and temporary alternatives.'
   a['why_approval_required']='The owner requested a new duration policy. Existing temporary approvals remain temporary; persistent runtime authority requires this separate exact decision.'
   if approval_id==FEATURE_FIRST_ID:
    t['title']='Review feature-first standing development successor'
    t['description']='Exact owner review of four bounded application implementation tasks and one trusted acceptance hold, appended to unchanged historical grants. Preserve existing decisions, worktrees, attempts, counters, scheduler limits, scoring weights, scientific gates and $0 additional spending. Preparation does not approve or resume.'
    t['acceptance_criteria']=['Exact authenticated owner review of the five added feature tasks','Prior grants and scheduler/usage limits remain unchanged','Trusted database/browser acceptance and protected scoring operations remain separately gated']
    a['exact_proposed_action']='Authorize the feature-first playable league reliability task queue until revoked, including four bounded application tasks and one non-executable trusted acceptance hold.'
    a['why_approval_required']='The owner requested a feature-first successor with new exact application file/check grants; prior standing decisions cannot authorize changed task targets.'
    a['affected_resources']=['Four exact application worktree tasks','One trusted database/browser capability hold','Unchanged existing canonical tasks, worktrees and scheduler']
    a['expected_consequences']='Only the exact reviewed offline application tasks may be admitted after a separate owner Resume Development action; browser/database, protected scoring, scientific and spending limits remain unchanged.'
   if approval_id==RELIABILITY_ID:
    t['title']='Review operational reliability and local capacity successor'
    t['description']='Exact review of deterministic dependency preparation, checkpoint recovery, actionable bounded failures and the proposed 64 rolling local model reservations. Preserve feature-first grants, provider limits, $0 spending, histories and all scientific gates. Preparation neither approves nor resumes.'
    t['acceptance_criteria']=['Exact authenticated review of protected source changes and 64 rolling local reservations','No provider bypass, spending change, counter reset or broader task/data grant','Owner pause, independent review and trusted acceptance remain authoritative']
    a['exact_proposed_action']='Authorize the reviewed operational recovery changes and raise the rolling local model reservation ceiling from 16 to 64 until revoked, with unchanged provider and $0 additional-spending limits.'
    a['why_approval_required']='Controller and dashboard security sources changed, and a higher local reservation ceiling requires a separate exact owner decision.'
    a['affected_resources']=['Existing feature-first development scheduler','Deterministic checkpoint and dependency recovery','Rolling local reservations: 16 to 64']
    a['expected_consequences']='After an explicit owner decision, arming and resume, at most 64 rolling local model starts remain subject to provider allowance and existing task grants. Prior counters and history remain intact.'
   if approval_id==AGENTS_UI_ID:
    t['title']='Review the human-readable Agents page successor'
    t['description']='Exact review of the Agents page presentation and the narrow successor-review generator repair. Preserve the approved 64 rolling reservations, feature-first grants, scheduler, task history, owner pause and $0 additional spending. Preparation does not approve or resume.'
    t['acceptance_criteria']=['Exact authenticated owner review of changed bound UI and review-generator sources','Approved 64-reservation limit, grants and scheduler remain unchanged','Owner pause and separate Resume Development remain required']
    a['exact_proposed_action']='Authorize the reviewed Agents page presentation and narrow successor-review repair under the unchanged standing development scope.'
    a['why_approval_required']='Bound owner interface and exact review-generator sources changed; the prior standing target cannot authorize these source bytes.'
    a['affected_resources']=['Control Center Agents page','Standing successor review generator','Unchanged feature-first task grants and 64 rolling reservations']
    a['expected_consequences']='After an exact owner decision and separate Resume Development, existing eligible tasks may continue under the same limits. This preparation starts no model.'
   if approval_id==PRODUCT_BATCH_ID:
    t['title']='Review product features, performance planning and owner controls'
    t['description']='Exact review of FE-001 through FE-009 intake, four bounded application tasks, five non-executable holds, the persistent 64-limit lookup repair, performance/hardening planning and the concise authenticated owner Inbox/control flow. Preserve historical grants, scheduler, counters, owner pause and $0 additional spending. Preparation does not approve or resume.'
    t['acceptance_criteria']=['Exact authenticated owner review of changed bound sources and nine appended task records','Only four exact application worktree grants; trusted performance, security, scoring and trade methodology remain holds','Approved 64-reservation limit, prior grants, counters and scheduler remain unchanged','Authenticated approve-and-resume records both explicit owner choices and verifies actual activation']
    a['exact_proposed_action']='Authorize Product Feature Batch 001, performance/hardening planning, and the reviewed Control Center decision experience under the existing standing development policy.'
    a['why_approval_required']='New exact application file/check grants and protected controller and owner-interface sources change the authorized target; the approved predecessor cannot authorize their new bytes.'
    a['affected_resources']=['Four bounded application tasks','Five non-executable capability/methodology holds','Current persistent authorization limit lookup','Control Center Inbox and development controls','Unchanged owned scheduler and 64 rolling local reservations']
    a['expected_consequences']='After an exact owner decision, Approve Only keeps development paused. An explicit Approve & Resume Development choice also records a distinct resume decision and verifies activation under existing provider and $0 spending limits. No counter resets or models start from preparation.'
   if approval_id==OWNER_FLOW_ID:
    t['title']='Review one-click product approval and bounded ordinary development'
    t['description']='Exact successor review for automatic product planning, one authenticated Approve & Build interaction and narrowly bounded ordinary application task derivation. Prior grants, tasks, decisions, scheduler, 64 rolling reservations and $0 additional spending remain unchanged. Protected scoring, security, transaction, data and deployment rights remain separately gated.'
    t['acceptance_criteria']=['One authenticated owner decision binds product proposal and any exact standing successor before task admission','The ordinary development policy permits only exact reviewed UI/read-model files and unit checks with no dataset rights','Prior grants, scheduler, 64 reservations, counters and history remain unchanged']
    a['exact_proposed_action']='Approve one-click product development within the reviewed ordinary UI and read-model policy, preserving existing exact task grants and the 64 rolling reservation ceiling.'
    a['why_approval_required']='The owner workflow and security-critical admission sources changed. The new bounded ordinary project policy is a material new authority and requires this exact review.'
    a['affected_resources']=['Authenticated Product Management and Inbox workflow','Bounded ordinary UI/read-model task policy','Existing exact application task grants','Unchanged scheduler, provider limits and $0 additional spending']
    a['expected_consequences']='One Approve & Build choice records product and exact standing consent, then the trusted controller admits only prepared scoped tasks and schedules verified implementation. Sensitive operations still require separate owner review.'
  atomic_json(engine.queue_path,queue)
  old=read_json(engine.owner_root/cfg['manifest'],{})
  if old:atomic_json(engine.runtime/'approval-history'/('maintenance-'+fingerprint(old)+'.json'),{'manifest':old,'approval':a,'preservedAt':stamp()})
  m=candidate(engine,approval_id);previous._atomic_bytes(engine.owner_root/m['scheduler']['path'],plistlib.dumps(previous._plist(engine),sort_keys=True));atomic_json(engine.owner_root/cfg['manifest'],m)
  t['authorization_scope']={'actions':SCOPES,'target_fingerprint':fingerprint(m),'approval_id':approval_id};a.update(target_fingerprint=fingerprint(m),task_fingerprint=task_fingerprint(t))
  atomic_json(engine.queue_path,queue);atomic_json(engine.approval_path,approvals)
  result={k:v for k,v in plan(engine,approval_id=approval_id).items() if k!='manifest'}|{'ownerPaused':True,'armed':False,'installed':False}
  if persist_owner:
   from authorization_persistence import persist,QUEUE,TASKS
   result.update(persist(engine,base,before,approval_id,'prepare',(QUEUE,TASKS,cfg['manifest'])))
  return result

def verify_armed(engine,approval_id=APPROVAL_ID):
 p=plan(engine,True,approval_id);r=read_json(engine.runtime/'standing-activation.json',{})
 if r.get('status')!='armed' or any(r.get(k)!=p[k] for k in ['approval_id','task_id','target_fingerprint','task_fingerprint']):raise SafetyError('Maintenance review has not been separately armed.')
 return p

def activate(engine,approval_id=APPROVAL_ID):
 review(approval_id)
 standing.owner()
 with engine.lock():
  p=plan(engine,True,approval_id)
  if engine.control()['mode']!='paused' or not read_json(engine.runtime/'workspace/lifecycle.json',{}).get('ownerPause'):raise SafetyError('Arm only under owner pause.')
  old=read_json(engine.runtime/'standing-activation.json',{})
  if old:atomic_json(engine.runtime/'approval-history'/('armed-'+fingerprint(old)+'.json'),{'armed':old,'installation':read_json(engine.runtime/'standing-installation.json',{}),'preservedAt':stamp()})
  r={k:p[k] for k in ['approval_id','task_id','target_fingerprint','task_fingerprint','configuration']};r.update(status='armed',at=stamp(),scheduler_installed=False)
  atomic_json(engine.runtime/'standing-activation.json',r)
  return {'armed':True,'ownerPaused':True,'resumed':False}

def install(engine,approval_id=APPROVAL_ID):
 review(approval_id)
 return standing.install(engine,expected_approval_id=approval_id)
