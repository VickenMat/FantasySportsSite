import React from 'react';
import {ArrowRight, CheckCheck} from 'lucide-react';
import type {ProductSnapshot,ProductNotification} from './product.types';
import type {Approval, Section, State} from './types';
import {cleanTaskTitle, statusLabel} from './owner-language';

/** Current evidence only. Historical notifications never create a new decision. */
export function currentApproval(row: Approval) {
 return row.status === 'pending' && !row.stale && !row.changeDetails?.stale && !row.changeDetails?.expired && !row.changeDetails?.superseded;
}
export function attentionItems(data: State, product: ProductSnapshot | null) {
 const requests = (product?.requests ?? []).filter(r => !r.verificationOnly);
 const decisions = requests.filter(r => ['plan_ready','managed_plan_ready','product_decision_required','awaiting_clarification','clarification_required'].includes(r.status ?? ''));
 const packets = (product?.manualPackets ?? []).filter(p => p.status === 'pending' && p.implementationVerified === true && !product?.requests?.some(r => r.id === p.requestId && r.verificationOnly));
 const approvals = (data.approvals ?? []).filter(currentApproval);
 // A retained notification alone cannot prove that a problem still exists.
 const problems = (product?.notifications ?? []).filter(n => {
  if (!['critical','error'].includes(n.severity ?? '') || !n.requiredAction?.trim()) return false;
  if (n.requestId && !requests.some(r => r.id === n.requestId && !['completed','owner_accepted','deferred'].includes(r.status ?? ''))) return false;
  if (n.packetId && !packets.some(p => p.id === n.packetId)) return false;
  if (n.taskId && product?.requests?.some(r => r.verificationOnly && r.taskIds?.includes(n.taskId!))) return false;
  if (n.taskId) return (data.automation?.tasks ?? []).some(t => t.id === n.taskId && ['failed','interrupted'].includes(t.status ?? ''));
  if (n.kind === 'failed_recovery') return data.expansion?.recovery?.interventionRequired === true;
  if (n.kind === 'service_degradation') return false; // Project the latest service fact below; do not duplicate retained notices.
  return false;
 });
 const serviceProblems:ProductNotification[]=(data.workspace?.services??[]).filter(s=>['failed','critical','unhealthy'].includes(s.status??'')||(['postgres','fantasy-web','fantasy-stack'].includes(s.id)&&['unavailable','stopped'].includes(s.status??''))).map(s=>({id:'current-service:'+s.id,kind:'service_degradation',severity:'critical',title:(s.name??s.id)+' needs attention',summary:'The latest supported service observation reports '+statusLabel(s.status).toLowerCase()+'.',requiredAction:'Review the current service details before making changes. Opening the details does not restart services or change data.'}));
 return {decisions, packets, approvals, problems:[...problems,...serviceProblems]};
}
export function attentionCount(data: State, product: ProductSnapshot | null) {
 const items = attentionItems(data, product);
 return items.decisions.length + items.packets.length + items.approvals.length + items.problems.length + (data.automation?.mode === 'emergency_stop' ? 1 : 0);
}
type Props = {data: State; product: ProductSnapshot | null; productError?: string; approvals: React.ReactNode; onNavigate: (section: Section, requestId?: string, productView?: string) => void};
function Group({title, count, children, empty}: {title: string; count: number; children: React.ReactNode; empty: string}) {
 return <section className="panel attention-group"><header className="panel-heading"><div><h2>{title}</h2><p>{count} current {count === 1 ? 'item' : 'items'}</p></div></header><div className="v2-content">{count ? children : <p className="muted"><CheckCheck size={16} aria-hidden="true"/> {empty}</p>}</div></section>;
}
export function NeedsAttention({data, product, productError, approvals, onNavigate}: Props) {
 const items = attentionItems(data, product), stopped = data.automation?.mode === 'emergency_stop';
 return <div className="attention-groups">{productError && <p className="form-error" role="alert">{productError} Product items below reflect the last observation.</p>}{!product && !productError && <p role="status">Loading current product decisions and testing requests…</p>}
  <Group title="Decisions required" count={items.decisions.length} empty="No current product decisions need your response.">{items.decisions.map(r => <article className="attention-item" key={r.id}><div className="attention-item-heading"><h3>{cleanTaskTitle(r.title)}</h3><span className="badge badge-warn">{statusLabel(r.status)}</span></div><p>{r.plan?.interpretation || r.plans?.at(-1)?.interpretation || r.description || 'A product request is ready for your review.'}</p><p><strong>Next step:</strong> Open the request, review the proposal and reply to any questions.</p><p className="muted">Approving a plan records your intended requirements. Execution still requires its exact authorization. Requesting changes retains the conversation and leaves the proposal unapproved.</p><button className="button button-primary" onClick={() => onNavigate('Product Management', r.id, 'Requests')}>Review request <ArrowRight size={16}/></button></article>)}</Group>
  <section className="panel attention-group"><header className="panel-heading"><div><h2>Approvals required</h2><p>{items.approvals.length} current exact {items.approvals.length === 1 ? 'proposal' : 'proposals'}. Review consequences before approving or declining.</p></div></header><div className="v2-content">{approvals}</div></section>
  <Group title="Ready for testing" count={items.packets.length} empty="No verified features are waiting for your testing.">{items.packets.map(p => <article className="attention-item" key={p.id}><div className="attention-item-heading"><h3>{cleanTaskTitle(p.title || p.featureName)}</h3><span className="badge badge-review">Ready for you to test</span></div><p>{p.whatChanged || p.description || 'A verified implementation has a pending manual testing packet.'}</p><p><strong>Why it matters:</strong> {p.why || p.whyChanged || 'Automated checks are complete; your acceptance is still needed.'}</p><p><strong>Next step:</strong> Follow the existing test steps and record Pass, Fail, Request changes or Defer. Passing records owner acceptance; failing or requesting changes records feedback for a separately scoped follow-up.</p><button className="button button-primary" onClick={() => onNavigate('Product Management', p.requestId, 'Manual Testing')}>Open testing instructions <ArrowRight size={16}/></button></article>)}</Group>
  <Group title="Critical problems" count={items.problems.length + (stopped ? 1 : 0)} empty="No current critical problems require your action.">{stopped && <article className="attention-item"><h3>Development stopped for safety</h3><p>The emergency stop prevents new managed work. Review the workspace state before choosing whether to resume.</p><p>Resuming permits eligible authorized work to continue; keeping the stop preserves the current halt.</p><button className="button" onClick={() => onNavigate('Overview')}>Review workspace controls <ArrowRight size={16}/></button></article>}{items.problems.map(n => <article className="attention-item" key={n.id}><div className="attention-item-heading"><h3>{n.title || 'A current problem needs review'}</h3><span className="badge badge-bad">Needs action</span></div><p>{n.summary}</p><p><strong>Recommended action:</strong> {n.requiredAction}</p><p className="muted">Review the current evidence before taking action. Leaving this unresolved can keep affected work waiting; inspection itself changes no permissions.</p><button className="button" onClick={() => n.requestId ? onNavigate('Product Management', n.requestId, 'Requests') : onNavigate(n.taskId ? 'Tasks' : 'Infrastructure')}>Review current evidence <ArrowRight size={16}/></button></article>)}</Group>
 </div>;
}
