/** Deterministic owner-facing labels; never an authorization or task queue. */
import type {State,Task} from './types';
import type {ProductSnapshot} from './product.types';
export type StatusTone='good'|'info'|'warn'|'bad'|'review'|'neutral';
const key=(value?:string|null)=>(value??'unknown').trim().toLowerCase().replaceAll(/[ -]/g,'_');
export function statusTone(value?:string|null):StatusTone{
 const v=key(value);
 if(['failed','error','critical','critical_error','emergency_stop','unhealthy','rejected'].includes(v))return 'bad';
 if(['testing','review','reviewing','verification','in_testing','ready_for_owner_testing','pending_manual_test'].includes(v))return 'review';
 if(['running','working','implementation','integrating','healthy','available','online','passed','completed','connected','authenticated','success','successful','owner_accepted','implemented_targeted_verified','implemented_doc_reviewed'].includes(v))return 'good';
 if(['ready','queued','scheduled','proposed','submitted','plan_ready','managed_plan_ready','authorized_offline_phase_queued','validated','synchronized'].includes(v))return 'info';
 if(['waiting','paused','blocked','degraded','stale','approval_required','pending','interrupted','rate_limited','proposed_not_executable','awaiting_scope_review','requires_product_decision','authorized_execution_capability_held','awaiting_managed_analysis','changes_requested'].includes(v))return 'warn';
 return 'neutral';
}
const labels:Record<string,string>={ready:'Ready to begin',queued:'Queued',running:'Working',implementation:'Developing',testing:'Testing',review:'Reviewing',reviewing:'Reviewing',verification:'Awaiting verification',completed:'Completed',owner_accepted:'Accepted by you',approval_required:'Approval needed',blocked:'Waiting',paused:'Paused',emergency_stop:'Emergency stop',proposed_not_executable:'Awaiting approval to begin',authorized_offline_phase_queued:'Approved · ready to begin',authorized_execution_capability_held:'Waiting for supported testing',awaiting_scope_review:'Execution approval needed',plan_approved_scope_pending:'Plan approved · execution review pending',product_decision_required:'Your decision is needed',plan_ready:'Plan ready for review',managed_plan_ready:'Analysis ready for review',awaiting_managed_analysis:'Waiting for analysis',ready_for_owner_testing:'Ready for you to test',awaiting_implementation:'Waiting for implementation',stale_evidence:'Testing evidence needs updating',passed_historical_evidence_changed:'Previously accepted · evidence changed',deferred:'Deferred',changes_requested:'Changes requested',pending:'Pending',unknown:'Unknown',unavailable:'Unavailable',idle:'Idle',inactive:'Inactive',not_observed:'Not currently observed',process_observed:'Process detected · activity unknown'};
export function statusLabel(value?:string|null){const v=key(value);return labels[v]??(value?value.replaceAll('_',' ').replaceAll('-',' '):'Unknown');}
export function waitingReason(value?:string|null){const v=key(value);
 if(!value)return 'The controller has not reported a waiting reason.';
 if(v.includes('model_launch_budget')||v.includes('model_budget')||v.includes('local_reservation'))return 'Waiting for AI launch capacity. No action is required.';
 if(v.includes('codex_usage_limit')||v.includes('usage_limit'))return 'Waiting for subscription availability. No action is required.';
 if(v.includes('external_evidence')||v.includes('historical_data')||v.includes('evidence_source'))return 'Waiting for approved historical data.';
 if(v.includes('trusted_db_browser')||v.includes('execution_profile'))return 'Waiting for supported database or browser testing. This work is already approved.';
 if(v.includes('owner_pause')||v.includes('workspace_pause'))return 'Development paused by you.';
 if(v.includes('approval')||v.includes('scope_requires_review'))return 'Waiting for approval of the exact implementation scope.';
 if(v.includes('review_rejected')||v.includes('failed_implementation'))return 'A change needs further review before it can continue.';
 if(v.includes('accepted_cohort')||v.includes('evidence_dependencies')||v.includes('official_baseline'))return 'Waiting for the required historical evidence review.';
 return 'This work is waiting for a recorded prerequisite. Open its details to inspect the evidence.';
}
export function cleanTaskTitle(title?:string){return (title??'Untitled work').replace(/\s*[—–-]\s*(offline phase|trusted acceptance pending)\s*$/i,'').replace(/\b(\d)([A-Za-z])/g,'$1 $2');}
export function executableTasks(data:State):Task[]{const tasks=data.automation?.tasks??[];return tasks.filter(t=>t.execution_kind==='writable_implementation'&&t.status==='ready'&&(t.dependencies??[]).every(id=>tasks.some(parent=>parent.id===id&&parent.status==='completed')));}
export function readyPackets(product:ProductSnapshot){return (product.manualPackets??[]).filter(p=>p.status==='pending'&&p.implementationVerified===true);}
export function ownerSummary(data:State,product:ProductSnapshot,at=Date.now()){
 const all=data.automation?.tasks??[],ready=executableTasks(data),pending=(data.approvals??[]).filter(a=>a.status==='pending'),roles=data.agents??[];
 const current=Number.isFinite(Date.parse(data.generatedAt))&&at-Date.parse(data.generatedAt)<30000&&Date.parse(data.generatedAt)-at<10000;
 const active=current?roles.filter(a=>a.managed===true&&a.active===true):[];
 const next=[...ready].sort((a,b)=>(a.priority??1000)-(b.priority??1000))[0];
 const reason=data.automation?.reason??'',local=data.localBudget?.available===0||key(reason).includes('model_launch_budget'),provider=key(reason).includes('codex_usage_limit');
 const runtimePending=pending.some(a=>(a.scope??[]).includes('enable_unattended')&&(a.scope??[]).includes('enable_writable_execution'));
 const ownerPaused=data.workspace?.lifecycle?.ownerPause===true,mode=data.automation?.mode;
 let title='',detail='',action='',tone:StatusTone='neutral',destination:'attention'|'product'|'resume'|null=null;
 if(!current){title='Current development status is unavailable.';detail='The last observation is out of date. Live activity cannot be confirmed.';action='Wait for the connection to refresh; no new action will be sent while disconnected.';tone='warn';}
 else if(mode==='emergency_stop'){title='Development is stopped for safety.';detail='The emergency stop remains in place.';action='Review the stop and explicitly confirm when it is safe to resume.';tone='bad';destination='resume';}
 else if(active.length){const a=active[0],task=all.find(t=>t.id===a.taskId);title='Development is running.';detail=`${statusLabel(a.role??'Agent')} is ${statusLabel(a.phase??a.state).toLowerCase()}${task?' '+cleanTaskTitle(task.title):' on its recorded assignment'}.`;action='No action is required unless a separate item needs your attention.';tone='good';}
 else if(runtimePending&&data.expansion?.activation?.valid===false){title='Development is waiting for your approval.';detail='The current implementation needs one exact runtime review.';action='Open Needs Your Attention and review the consolidated proposal.';tone='warn';destination='attention';}
 else if(ownerPaused){title='Development is paused.';detail='Development paused by you. Existing work and history are preserved.';action=pending.length?'Review the current approval, then select Resume when you want work to continue.':'Select Resume when you want work to continue.';tone='warn';destination=pending.length?'attention':'resume';}
 else if(local||provider){title='Development is waiting for launch capacity.';detail=local?'The shared AI launch window is full. Existing reservations will expire naturally.':'The subscription has reported a usage limit.';action='No action is required. Approved work can continue automatically when supported capacity returns.';tone='warn';}
 else if(mode==='paused'){title='Development is paused.';detail=waitingReason(reason);action=pending.length?'Review the approval in Needs Your Attention.':'Select Resume when you want work to continue.';tone='warn';destination=pending.length?'attention':'resume';}
 else if(!ready.length){title='No executable tasks remain.';detail='Some registered work may still be waiting on evidence or supported testing.';action='Submit a new request or review proposed work in Product Management.';tone='info';destination='product';}
 else{title='Approved work is ready to begin.';detail='No managed AI execution is currently verified. The scheduler will recheck admission and capacity.';action='No action is required. Next: '+cleanTaskTitle(next?.title)+'.';tone='info';}
 const proposals=(product.catalogue?.backlog??[]).filter(t=>t.status==='PROPOSED_NOT_EXECUTABLE'||t.status==='proposed');
 return {title,detail,action,tone,destination,current,active,activeCount:current?active.length:null,ready,next,pending,proposalCount:proposals.length,readyToTest:readyPackets(product),otherBlockers:all.filter(t=>t.status==='blocked'),ownerPaused,localWaiting:local,providerWaiting:provider};
}
