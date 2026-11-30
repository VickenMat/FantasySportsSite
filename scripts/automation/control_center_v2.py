"""Owner-facing deterministic V2 inspections. No model, database or shell API."""
from __future__ import annotations
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
from engine import Engine,SafetyError,read_json,now,stamp,parse_time,fingerprint,task_fingerprint,owned_group_members
from development_activation import CONFIGURATION,APPROVAL_ID,MANIFEST,_sources,_queue_authorizations,_plist,_task

ORDINARY=['Implement confirmed features and bug fixes in exact granted worktrees','Run approved unit checks and offline historical processing','Independently review and revise ordinary code','Fast-forward integrate, commit and push verified ordinary changes','Update documentation within exact grants']
REQUIRES=['New gameplay or scoring methodology/weights','V10 optimization or activation; contract automation; M7/new milestones','New historical approximations or scientific acceptance without evidence','Database migrations, new operational backfills or provider expansion','Controller/security/grant/scheduler changes and larger resource limits','Production deployment, remote exposure and persistent unattended scheduling']
PROHIBITED=['Credit purchases, top-ups, paid API fallback or new paid services','Force-push or destructive database reset','Protected dataset deletion or credential disclosure','Security-control bypass or fabricated statistical/acceptance evidence']

def authorization():
 return {'current':{'ordinary':ORDINARY,'approvalRequired':REQUIRES,'prohibited':PROHIBITED,'boundaries':['Exact task/profile/data grants; one integration authority','No unrestricted specialist network or operational database credentials','Authenticated owner workspace controls are separate from agent standing authority','Only the current exact owner-approved and armed target can admit unattended development; owner pause remains authoritative']},'proposed':{'active':False,'ordinary':['Create subtasks within pre-approved milestones and bounded file/data scope','Research permitted free sources through separately approved fixed acquisition mechanisms','Safely recover managed services using independently reviewed ownership receipts',*ORDINARY],'approvalRequired':REQUIRES,'prohibited':PROHIBITED},'reviewPath':'docs/automation/V2_AUTHORIZATION_POLICY_REVIEW.md','scopeExpanded':False}

def local_budget(engine,at=None):
 at=at or now();state=engine.state();valid=[];unknown=0
 for value in state.get('executions',[]):
  try:began=parse_time(value)
  except (ValueError,TypeError,SafetyError):unknown+=1;continue
  if began>at-dt.timedelta(days=1):valid.append({'at':stamp(began),'expiresAt':stamp(began+dt.timedelta(days=1))})
 from development import authorized_model_limit
 valid.sort(key=lambda x:x['expiresAt']);limit=authorized_model_limit(engine);control=engine.control();reason=control.get('reason');tasks=engine.merged(engine.queue(),state);active=read_json(engine.run_path,{})
 deadline=None;remaining=[]
 for task in tasks:
  remaining.append({'taskId':task['id'],'attemptsUsed':task.get('attempt_count',0),'attemptsAvailable':max(0,3-task.get('attempt_count',0)),'status':task['status']})
  if task.get('id')==active.get('task_id') and active.get('started_at'):
   try:
    seconds=task.get('development',{}).get('test_seconds',CONFIGURATION['budgets']['local']) if active.get('phase')=='testing' else min(task.get('development',{}).get('model_seconds',180),300) if active.get('phase')=='review' else task.get('development',{}).get('model_seconds',180)
    deadline=stamp(parse_time(active['started_at'])+dt.timedelta(seconds=seconds))
   except (ValueError,TypeError,SafetyError):pass
 return {'at':stamp(at),'limit':limit,'used':len(valid),'available':max(0,limit-len(valid)) if not unknown else None,'reservations':valid,'unknownReservationTimestamps':unknown,'earliestNextEligibleLaunch':valid[max(0,len(valid)-limit)]['expiresAt'] if len(valid)>=limit else stamp(at),'pause':{'local':reason if reason=='MODEL_LAUNCH_BUDGET' else None,'provider':reason if reason=='CODEX_USAGE_LIMIT' else None,'owner':reason if control.get('mode') in {'paused','emergency_stop'} and reason not in {'MODEL_LAUNCH_BUDGET','CODEX_USAGE_LIMIT'} else None},'activeDeadline':deadline,'remainingRetries':remaining,'policy':{**CONFIGURATION,'daily_model_launch_limit':limit,'supported_revisions_per_attempt':1},'historyReset':False}

def approval_details(engine,approval):
 if approval.get('id') in {'DEV-EXPANSION-001','DEV-MAINTENANCE-001','DEV-USABILITY-001'} or re.fullmatch(r'DEV-PERSISTENT-\d{3}',str(approval.get('id',''))):
  if approval['id'] in {'DEV-MAINTENANCE-001','DEV-USABILITY-001'} or re.fullmatch(r'DEV-PERSISTENT-\d{3}',approval['id']):
   import maintenance_activation as maintenance
   expanded_id=approval['id'];expanded_manifest=maintenance.review(expanded_id)['manifest'];expanded_scopes=maintenance.SCOPES
   candidate=lambda e:maintenance.candidate(e,approval_id=expanded_id)
   expanded_task=lambda e:maintenance.task(e,approval_id=expanded_id)
  else:
   from standing_activation import candidate,MANIFEST as expanded_manifest,task as expanded_task,SCOPES as expanded_scopes,APPROVAL_ID as expanded_id
  old=read_json(engine.owner_root/expanded_manifest,{})
  current=candidate(engine);target=fingerprint(current);task=dict(expanded_task(engine));task['authorization_scope']={'actions':expanded_scopes,'target_fingerprint':target,'approval_id':expanded_id};task_hash=task_fingerprint(task)
  changed=[{'path':p,'previous':old.get('files',{}).get(p),'current':current['files'].get(p)} for p in sorted(set(old.get('files',{}))|set(current['files'])) if old.get('files',{}).get(p)!=current['files'].get(p)]
  configuration=[{'field':key,'previous':old.get(key),'current':current.get(key)} for key in ['configuration','policy'] if old.get(key)!=current.get(key)]
  expired=False
  try:expired=bool(approval.get('expires_at') and parse_time(approval['expires_at'])<=now())
  except (ValueError,TypeError,SafetyError):expired=True
  from standing_activation import plan as standing_plan
  selected_plan=(lambda e:maintenance.plan(e,approval_id=expanded_id)) if approval['id'] in {'DEV-MAINTENANCE-001','DEV-USABILITY-001'} or re.fullmatch(r'DEV-PERSISTENT-\d{3}',approval['id']) else standing_plan
  try:selected_plan(engine);stale=approval.get('target_fingerprint')!=target or approval.get('task_fingerprint')!=task_hash
  except (SafetyError,OSError,ValueError):stale=True
  return {'stale':stale,'sourceFiles':changed,'configuration':configuration,'taskOrGrantChanges':[] if old.get('parentGrants')==current['parentGrants'] else ['Owner-maintained parent/task grants'],'previousTarget':approval.get('target_fingerprint'),'currentTarget':target,'previousTaskFingerprint':approval.get('task_fingerprint'),'currentTaskFingerprint':task_hash,'permissionsIncreased':approval['id']!='DEV-USABILITY-001','permissionChange':('Persistent, revocable duration for the same reviewed grants. Exact source checks, limits, spending and all prior temporary decisions remain unchanged.' if re.fullmatch(r'DEV-PERSISTENT-\d{3}',approval['id']) else 'Updated owner interface only; continue the already approved17-item batch with unchanged grants, limits, data rights and expiry.' if approval['id']=='DEV-USABILITY-001' else 'Owner-approved17-item maintenance:10 exact offline grants and7 technical acceptance holds. Existing spending, network, database and launch limits are unchanged.' if approval['id']=='DEV-MAINTENANCE-001' else 'Proposed three bounded expansions; implementation approval does not activate runtime authority. Old approval is preserved separately.'),'limitsChanged':old.get('configuration')!=current['configuration'] or old.get('policy')!=current['policy'],'schedulerChanged':old.get('scheduler')!=current['scheduler'],'expired':expired,'superseded':approval.get('status') in {'withdrawn','rejected','revoked','completed','superseded'},'reason':'Fresh separate expanded exact review; no autonomous reactivation performed.','ordinaryApplicationCodeBound':False}

 if approval.get('id')!=APPROVAL_ID:return {'stale':True,'superseded':approval.get('status')=='withdrawn','reason':'Legacy or unsupported proposal; it cannot authorize the development workflow.','sourceFiles':[],'configuration':[],'previousTarget':approval.get('target_fingerprint'),'currentTarget':None,'permissionsIncreased':None}
 old=read_json(engine.owner_root/MANIFEST,{})
 current_sources=_sources(engine);old_sources=old.get('files',{})
 changed=[{'path':p,'previous':old_sources.get(p),'current':current_sources.get(p)} for p in sorted(set(old_sources)|set(current_sources)) if old_sources.get(p)!=current_sources.get(p)]
 configuration=[{'field':k,'previous':old.get('configuration',{}).get(k),'current':CONFIGURATION.get(k)} for k in sorted(set(old.get('configuration',{}))|set(CONFIGURATION)) if old.get('configuration',{}).get(k)!=CONFIGURATION.get(k)]
 authorities=_queue_authorizations(engine);previous={t['id']:t for t in old.get('queue_authorizations',[])};current={t['id']:t for t in authorities};grant_changes=[key for key in sorted(set(previous)|set(current)) if previous.get(key)!=current.get(key)]
 payload=plistlib.dumps(_plist(engine),sort_keys=True);schedule={'path':'.automation/launchd/'+CONFIGURATION['scheduler_label']+'.plist','sha256':hashlib.sha256(payload).hexdigest()};rendered=engine.owner_root/schedule['path'];actual_rendered=None
 if rendered.is_file() and not rendered.is_symlink():actual_rendered=hashlib.sha256(rendered.read_bytes()).hexdigest()
 candidate={'version':1,'kind':'AUTONOMOUS_DEVELOPMENT_PROPOSAL','configuration':CONFIGURATION,'files':current_sources,'queue_authorizations':authorities,'rendered_scheduler':schedule};target=fingerprint(candidate);task=dict(_task(engine));task['authorization_scope']={**task['authorization_scope'],'target_fingerprint':target,'approval_id':APPROVAL_ID};task_hash=task_fingerprint(task)
 expired=False
 try:expired=bool(approval.get('expires_at') and parse_time(approval['expires_at'])<=now())
 except (ValueError,TypeError,SafetyError):expired=True
 scheduler_changed=old.get('rendered_scheduler')!=schedule or actual_rendered!=schedule['sha256'];stale=bool(changed or configuration or grant_changes or scheduler_changed or approval.get('target_fingerprint')!=target or approval.get('task_fingerprint')!=task_hash)
 limits_changed=any(x['field'] in {'budgets','max_tasks','max_specialists','max_active_model_stages','max_attempts','daily_model_launch_limit'} for x in configuration)
 return {'stale':stale,'sourceFiles':changed,'configuration':configuration,'taskOrGrantChanges':grant_changes,'previousTarget':approval.get('target_fingerprint'),'currentTarget':target,'previousTaskFingerprint':approval.get('task_fingerprint'),'currentTaskFingerprint':task_hash,'permissionsIncreased':None if changed or grant_changes else False,'permissionChange':'Security-boundary or grant changes require review; code hashes alone do not prove whether permission increased.' if changed or grant_changes else 'No configured grant or scope change detected.','limitsChanged':limits_changed,'schedulerChanged':scheduler_changed,'expired':expired,'superseded':approval.get('status')=='withdrawn','reason':'Source, configuration, task/grant or scheduler differs; prepare a fresh exact review.' if stale else 'Current source and exact target match; owner decision/expiration still required.','ordinaryApplicationCodeBound':False,'bindingExplanation':'Ordinary src/app and other granted application commits are not in the activation source manifest. Controller, owner decision UI, grants, dependencies and scheduler remain security-critical.'}

def worktrees(engine):
 raw=engine.git('worktree','list','--porcelain','-z').decode();records=[];record={}
 for entry in raw.split('\0'):
  if not entry:
   if record:records.append(record);record={}
   continue
  key,_,value=entry.partition(' ');record[key]=value
 if record:records.append(record)
 state=engine.state();active=read_json(engine.run_path,{});items=[]
 for value in records:
  path=Path(value.get('worktree',''));branch=value.get('branch','').removeprefix('refs/heads/');current=value.get('HEAD');primary=path==engine.owner_root
  match=re.fullmatch(r'automation/dev-(.+)-[a-f0-9]{10}-(\d+)',branch);task_id=match[1] if match else None;attempt=int(match[2]) if match else None;row=state.get('tasks',{}).get(task_id,{}) if task_id else {};owned=bool(match and not path.is_symlink() and path.resolve().is_relative_to(engine.runtime/'worktrees'))
  dirty=None;merged=None;errors=[]
  if path.is_dir() and not path.is_symlink():
   try:dirty=bool(engine.git('status','--porcelain','--untracked-files=all',cwd=path).strip())
   except SafetyError:errors.append('Cannot verify worktree state')
   try:engine.git('merge-base','--is-ancestor',str(current),'HEAD');merged=True
   except SafetyError:merged=False
  else:errors.append('Worktree path missing or unsafe')
  base=None;created=None
  if branch:
   try:
    reflog=engine.git('reflog','show','--format=%H%x00%gD','--date=iso-strict',branch).decode().splitlines()
    if reflog:
     base,_,selector=reflog[-1].partition('\0');date=re.search(r'@\{(.+)\}$',selector);created=date[1] if date else None
   except SafetyError:pass
  related=bool(task_id and active.get('task_id')==task_id);blockers=[]
  if primary:blockers.append('Primary checkout cannot be removed')
  if not owned and not primary:blockers.append('No exact controller ownership')
  if related:blockers.append('Task has an active or unreconciled execution receipt')
  if dirty is not False:blockers.append('Dirty or unknown worktree contains retained work')
  if merged is not True:blockers.append('Unmerged commits are retained')
  if row.get('status')!='completed' and not primary:blockers.append('Task is blocked, interrupted or not accepted')
  if (not row.get('verification',{}).get('reviewer_distinct') or row.get('worktree_path')!=str(path)) and not primary:blockers.append('No attempt-specific accepted review and evidence-retention record')
  if task_id and row.get('worktree_path')==str(path) and row.get('status') in {'blocked','running','failed','verification'}:blockers.append('Current recovery/evidence checkpoint must be retained')
  blockers.extend(errors)
  # Inspection proposes cleanup only. A completed task is not sufficient proof.
  items.append({'taskId':task_id,'attempt':attempt,'branch':branch,'baseCommit':base,'currentCommit':current,'path':str(path),'primary':primary,'owned':owned,'dirty':dirty,'integrationStatus':'merged' if merged else 'unmerged_or_unknown','reviewStatus':row.get('verification',{}).get('review_verdict','not_accepted') if row.get('worktree_path')==str(path) else 'attempt_specific_review_unavailable','recoveryStatus':row.get('blocker_classification'),'createdAt':created,'lastActivity':row.get('last_execution_time'),'safeToRemove':not blockers,'removalBlockers':blockers,'cleanupExecutionSupported':False})
 return {'observedAt':stamp(),'items':items,'coverage':'Actual linked worktrees; creation time is unavailable unless recorded. Dirty recovery artifacts are never discarded.'}

def cleanup_proposal(engine,task_id):
 if not isinstance(task_id,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',task_id):raise SafetyError('A valid task identifier is required.')
 selected=[x for x in worktrees(engine)['items'] if x['taskId']==task_id]
 if not selected:raise SafetyError('No observed worktree belongs to this task.')
 return {'taskId':task_id,'proposalOnly':True,'removed':False,'items':selected,'reason':'Review clean merged accepted worktrees separately; blocked/dirty/interrupted evidence stays retained.'}

def context_efficiency(engine):
 path=engine.runtime/'context-packages';records=[]
 if path.is_dir():
  for file in sorted(path.glob('*.json'))[-40:]:
   item=read_json(file,{})
   records.append({k:item.get(k) for k in ['taskId','phase','runId','contextFingerprint','instructionBytes','taskBytes','sourceFiles','sourceBytes','unchangedReviewReused','createdAt']})
 return {'records':records,'strategy':['Exact applicable instructions and immutable authorization boundaries','Relevant source inventory and acceptance/check information only','Prior findings supplied to independent re-review','Local hashes, dependencies, status and inventories use no inference'],'measuredTokenSavings':None,'reason':'No comparable before/after model execution under the new context package has been authorized or observed; byte accounting is not token savings.'}

def snapshot(engine):
 details={}
 for item in engine.approvals().get('approvals',[]):
  try:details[item['id']]=approval_details(engine,item)
  except (SafetyError,OSError,ValueError,TypeError):details[item.get('id','unknown')]={'stale':True,'reason':'Inspection unavailable; exact approval remains blocked.'}
 return {'localBudget':local_budget(engine),'worktrees':worktrees(engine),'authorization':authorization(),'approvalDiff':details,'contextEfficiency':context_efficiency(engine)}
