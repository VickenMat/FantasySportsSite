import React, {useState} from 'react';
import {ArrowRight, CheckCheck} from 'lucide-react';
import type {ProductSnapshot,ProductRequest} from './product.types';
import type {Approval, Section, State} from './types';
import {cleanTaskTitle, conciseProposal, statusLabel} from './owner-language';

/** Current evidence only. Historical notifications never create a new decision. */
export function currentApproval(row: Approval) {
 return row.status === 'pending' && !row.stale && !row.changeDetails?.stale && !row.changeDetails?.expired && !row.changeDetails?.superseded;
}
export function attentionItems(data: State, product: ProductSnapshot | null) {
 const requests = (product?.requests ?? []).filter(r => !r.verificationOnly);
 const builds = requests.filter(r => r.preparedBuild?.ready===true && r.approvedBuildFingerprint!==r.preparedBuild.proposalFingerprint && !['owner_accepted','completed'].includes(r.status ?? ''));
 const decisions = requests.filter(r => !builds.includes(r) && ['product_decision_required','awaiting_clarification','clarification_required'].includes(r.status ?? ''));
 const packets = (product?.manualPackets ?? []).filter(p => p.status === 'pending' && p.implementationVerified === true && !product?.requests?.some(r => r.id === p.requestId && r.verificationOnly));
 const bundled = new Set(builds.map(r=>r.preparedBuild?.standingApprovalId).filter(Boolean));
 const approvals = (data.approvals ?? []).filter(row=>currentApproval(row)&&!bundled.has(row.id));
 // A retained notification alone cannot prove that a problem still exists.
 const problems = (product?.notifications ?? []).filter(n => n.kind==='failed_recovery'&&data.expansion?.recovery?.interventionRequired===true&&Boolean(n.requiredAction?.trim()));
 return {builds,decisions, packets, approvals, problems};
}
export function attentionCount(data: State, product: ProductSnapshot | null) {
 const items = attentionItems(data, product);
 return items.builds.length + items.decisions.length + items.packets.length + items.approvals.length + items.problems.length + (data.automation?.mode === 'emergency_stop' ? 1 : 0);
}
type Props = {data: State; product: ProductSnapshot | null; productError?: string; approvals: React.ReactNode; onNavigate: (section: Section, requestId?: string, productView?: string) => void; onProductDecision?: (request:ProductRequest,answer:string,approvePlan:boolean)=>Promise<boolean>;onApproveAndBuild?:(request:ProductRequest)=>Promise<boolean>};
export function canApproveRecommendedPlan(request:ProductRequest){const plan=request.plan??request.plans?.at(-1);return Boolean(plan?.fingerprint&&['plan_ready','managed_plan_ready'].includes(request.status??'')&&!(plan.questions??[]).length);}
function Group({title, count, children, empty}: {title: string; count: number; children: React.ReactNode; empty: string}) {
 if(!count)return null;
 return <section className="panel attention-group"><header className="panel-heading"><div><h2>{title}</h2><p>{count} current {count === 1 ? 'item' : 'items'}</p></div></header><div className="v2-content">{children}</div></section>;
}
export function productDecisionChoices(request:ProductRequest){
 const plan=request.plan??request.plans?.at(-1),raw=plan?.design?.ownerDecisionOptions;
 if(!Array.isArray(raw))return [];
 return raw.filter((item):item is {label:string;consequence:string;recommended?:boolean}=>Boolean(item&&typeof item==='object'&&typeof item.label==='string'&&item.label.trim()&&typeof item.consequence==='string'&&item.consequence.trim())).slice(0,5);
}
function ProductDecision({request,onNavigate,onProductDecision}:{request:ProductRequest;onNavigate:Props['onNavigate'];onProductDecision?:Props['onProductDecision']}){
 const plan=request.plan??request.plans?.at(-1),questions=plan?.questions??[],options=productDecisionChoices(request);
 const [selected,setSelected]=useState(options.find(option=>option.recommended)?.label??''),[custom,setCustom]=useState(''),[busy,setBusy]=useState(false);
 const canApprovePlan=canApproveRecommendedPlan(request)&&questions.length===0;
 async function submit(answer:string,approvePlan:boolean){if(!onProductDecision)return;setBusy(true);try{await onProductDecision(request,answer,approvePlan);}finally{setBusy(false);}}
 return <article className="attention-item"><h3>{cleanTaskTitle(request.title)}</h3><p>{plan?.interpretation||request.description||'A product decision is ready for your review.'}</p>{questions.map((question,index)=><p key={index}><strong>{index===0?'Decide: ':''}</strong>{question}</p>)}
  {options.length>0&&<fieldset className="owner-product-options"><legend>Choose an answer</legend>{options.map(option=><label key={option.label}><input type="radio" name={`decision-${request.id}`} checked={selected===option.label} onChange={()=>setSelected(option.label)}/><span><strong>{option.label}{option.recommended?' · Recommended':''}</strong><small>{option.consequence}</small></span></label>)}</fieldset>}
  <label className="stacked-form" htmlFor={`product-answer-${request.id}`}>Your answer or changes</label><textarea id={`product-answer-${request.id}`} value={custom} onChange={e=>setCustom(e.target.value)} maxLength={4000} rows={3} placeholder="Describe the outcome you want…"/>
  <div className="button-row">{options.length>0&&<button className="button button-primary" disabled={busy||!selected} onClick={()=>void submit(selected,false)}>Send selected answer</button>}{custom.trim()&&<button className="button button-primary" disabled={busy} onClick={()=>void submit(custom.trim(),false)}>Send custom answer</button>}{canApprovePlan&&<button className="button" disabled={busy} onClick={()=>void submit(plan?.recommendedApproach??plan?.interpretation??'Approve the proposed requirements.',true)}>Approve proposed requirements</button>}<button className="button" onClick={()=>onNavigate('Product Management',request.id,'Requests')}>Review full request <ArrowRight size={16}/></button></div><small className="muted">An answer informs the next plan. Execution still requires exact authorization.</small>
 </article>;
}
export function NeedsAttention({data, product, productError, approvals, onNavigate,onProductDecision,onApproveAndBuild}: Props) {
 const items = attentionItems(data, product), stopped = data.automation?.mode === 'emergency_stop';
 return <div className="attention-groups">{productError && <p className="form-error" role="alert">{productError} Product items below reflect the last observation.</p>}{!product && !productError && <p role="status">Loading current product decisions and testing requests…</p>}
  <Group title="Ready to approve and build" count={items.builds.length} empty="">{items.builds.map(request=><article className="attention-item" key={request.id}><h3>{cleanTaskTitle(request.title)}</h3><p>{conciseProposal(request.plan?.interpretation??request.plans?.at(-1)?.interpretation??request.description??'')}</p><p>Implementation tasks, exact file and test scope, and dependencies are prepared together. One approval starts the existing managed build path.</p>{request.preparedBuild?.standingDecisionRequired&&<p>This also approves ordinary Fantasy Evolution application development, testing, independent review and Git integration until revoked, within the prepared file and task limits. The ceiling remains 64 rolling reservations and $0 additional spending. Deployment, destructive data changes and new data rights still need separate approval.</p>}{request.preparedBuild?.standingApprovalId&&!request.preparedBuild.standingDecisionRequired&&<p>This build uses the existing reviewed development authority, with the same 64 rolling reservation ceiling and $0 additional spending.</p>}<button className="button button-primary" disabled={!!productError||!onApproveAndBuild||!request.preparedBuild?.ready||!request.preparedBuild?.proposalFingerprint} onClick={()=>void onApproveAndBuild?.(request)}>Approve &amp; Build</button><details className="v2-details"><summary>Exact proposal and linked work</summary><p>Full proposal: {request.plan?.interpretation??request.plans?.at(-1)?.interpretation??request.description}</p><p>Proposal {request.preparedBuild?.proposalFingerprint}</p><p>Tasks: {request.preparedBuild?.taskIds?.join(', ')||'Not reported'}</p><p>Standing review: {request.preparedBuild?.standingApprovalId??'Current authority'}</p><p>Reviewed authority limits: {request.preparedBuild?.authorizationSummary?JSON.stringify(request.preparedBuild.authorizationSummary):'Existing exact grant'}</p><p>Writable paths, checks and dependencies by task:</p><pre>{JSON.stringify(request.preparedBuild?.projectTasks??request.plan?.implementationFiles??[],null,2)}</pre></details></article>)}</Group>
  <Group title="Product decisions" count={items.decisions.length} empty="">{items.decisions.map(r=><ProductDecision key={r.id} request={r} onNavigate={onNavigate} onProductDecision={onProductDecision}/>)}</Group>
  {items.approvals.length>0&&<section className="panel attention-group"><header className="panel-heading"><div><h2>Development authorization</h2><p>One exact decision can cover related authorized work.</p></div></header><div className="v2-content">{approvals}</div></section>}
  <Group title="Ready for testing" count={items.packets.length} empty="">{items.packets.map(p => <article className="attention-item" key={p.id}><h3>{cleanTaskTitle(p.title || p.featureName)}</h3><p>{p.whatChanged || p.description || 'A verified implementation is ready for your testing.'}</p><p>{p.why || p.whyChanged || 'Your acceptance is still needed.'}</p><button className="button button-primary" onClick={() => onNavigate('Product Management', p.requestId, 'Manual Testing')}>Test this change <ArrowRight size={16}/></button></article>)}</Group>
  <Group title="Needs your attention" count={items.problems.length + (stopped ? 1 : 0)} empty="">{stopped && <article className="attention-item"><h3>Development stopped for safety</h3><p>An emergency stop prevents new work. You must decide whether to acknowledge it before resuming.</p><button className="button" onClick={() => onNavigate('Overview')}>Review development controls <ArrowRight size={16}/></button></article>}{items.problems.map(n => <article className="attention-item" key={n.id}><h3>{n.title || 'A current problem needs review'}</h3><p>{n.summary}</p><p><strong>Decision:</strong> {n.requiredAction}</p><button className="button" onClick={() => n.requestId ? onNavigate('Product Management', n.requestId, 'Requests') : onNavigate(n.taskId ? 'Tasks' : 'Infrastructure')}>Review current evidence <ArrowRight size={16}/></button></article>)}</Group>
  {!items.builds.length&&!items.decisions.length&&!items.approvals.length&&!items.packets.length&&!items.problems.length&&!stopped&&<p className="owner-inbox-empty"><CheckCheck size={18}/> No decisions need your attention.</p>}
 </div>;
}
