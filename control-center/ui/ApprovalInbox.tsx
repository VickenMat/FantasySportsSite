import React, {useState} from 'react';
import {Check, ShieldCheck} from 'lucide-react';
import type {Approval, ApprovalDuration, ControlAction} from './types';
import {currentApproval} from './NeedsAttention';

type Props={approvals:Approval[];excludedApprovalIds?:string[];allowed:(action:string)=>boolean;control:(action:ControlAction,values?:Record<string,unknown>)=>Promise<boolean>};
const persistent=(id:string)=>/^DEV-PERSISTENT-\d{3}$/.test(id);
const hash=(value?:string|null)=>Boolean(value&&/^[a-f0-9]{64}$/.test(value));
const presets=[['1h','1 hour'],['24h','24 hours'],['7d','7 days'],['30d','30 days']] as const;
const milliseconds:Record<string,number>={'1h':3600000,'24h':86400000,'7d':604800000,'30d':2592000000};
export function requiresTypedApproval(row:Approval){
 const scope=(row.scope??[]).join(' ').toLowerCase(),action=(row.exact_proposed_action??'').toLowerCase();
 const permission=typeof row.changeDetails?.permissionChange==='string'?row.changeDetails.permissionChange.toLowerCase():'';
 return /delete|destroy|migration|backfill|deploy|credential|secret|provider access|purchase|increase.{0,20}spending/.test(`${scope} ${action} ${permission}`)||Boolean(row.spendingImpact&&/\$[1-9]/.test(row.spendingImpact));
}
export function ApprovalInbox({approvals,excludedApprovalIds=[],allowed,control}:Props){
 const [selected,setSelected]=useState<Approval|null>(null),[choice,setChoice]=useState<'resume'|'only'|'decline'>('only'),[duration,setDuration]=useState<ApprovalDuration>('until_revoked'),[preset,setPreset]=useState('24h'),[typed,setTyped]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const excluded=new Set(excludedApprovalIds),pending=approvals.filter(row=>currentApproval(row)&&!excluded.has(row.id)),historical=approvals.filter(row=>!currentApproval(row));
 function open(row:Approval,next:'resume'|'only'|'decline'){setSelected(row);setChoice(next);setDuration('until_revoked');setPreset('24h');setTyped('');setError('');}
 function close(){if(!busy){setSelected(null);setError('');}}
 async function submit(){
  if(!selected)return;
  if(requiresTypedApproval(selected)&&typed!==selected.id){setError('Type the exact request reference to confirm this sensitive change.');return;}
  if(selected.stale||selected.changeDetails?.stale||selected.changeDetails?.expired||selected.changeDetails?.superseded){setError('This request has changed. Prepare a fresh exact review.');return;}
  const action:ControlAction=choice==='decline'?'reject':choice==='resume'?'approveAndResumeDevelopment':'approve';
  const values:Record<string,unknown>={approvalId:selected.id,targetFingerprint:selected.target_fingerprint,taskFingerprint:selected.task_fingerprint,confirmed:true};
  if(choice==='resume')values.resumeConfirmed=true;
  if(choice!=='decline')Object.assign(values,persistent(selected.id)?{duration,...(duration==='temporary'?{durationPreset:preset}:{})}:{expiresAt:new Date(Date.now()+milliseconds[preset]).toISOString()});
  setBusy(true);
  try{if(await control(action,values)){setSelected(null);setError('');}}finally{setBusy(false);}
 }
 return <div className="owner-approval-inbox">
  {pending.length===0&&<p className="muted">No authorization decisions need your attention.</p>}
  {pending.map(row=><article className="owner-decision-card" key={row.id}>
   <div className="owner-decision-title"><span className="owner-decision-icon"><ShieldCheck size={19}/></span><div><h3>{row.question||row.exact_proposed_action||'Review development authorization'}</h3><p>{row.why_approval_required||'The proposed scope requires your exact approval.'}</p></div></div>
   <p><strong>If approved:</strong> {row.expected_consequences||'The reviewed scope can be used when activation checks pass.'}</p>
   <p><strong>Recommended:</strong> {row.recommendation||'Approve the exact scope if the change matches your intended project work.'}</p>
   <details className="v2-details"><summary>Technical scope and history</summary><dl><dt>Request</dt><dd>{row.id}</dd><dt>Resources</dt><dd>{row.affected_resources?.join(', ')||'See exact review'}</dd><dt>Scope</dt><dd>{row.scope?.join(', ')||'Not reported'}</dd><dt>Target</dt><dd><code>{row.target_fingerprint}</code></dd><dt>Task</dt><dd><code>{row.task_fingerprint}</code></dd></dl></details>
   <div className="owner-decision-actions">{persistent(row.id)&&<button className="button button-primary" disabled={!allowed('approveAndResumeDevelopment')||!hash(row.target_fingerprint)||!hash(row.task_fingerprint)} onClick={()=>open(row,'resume')}>Approve &amp; Resume Development</button>}<button className="button" disabled={!allowed('approve')||!hash(row.target_fingerprint)||!hash(row.task_fingerprint)} onClick={()=>open(row,'only')}>Approve Only</button><button className="button" onClick={()=>open(row,'decline')}>Keep Paused</button></div>
  </article>)}
  {historical.length>0&&<details className="v2-details owner-decision-archive"><summary>Archived decisions and older requests ({historical.length})</summary>{historical.map(row=><p key={row.id}><strong>{row.exact_proposed_action||row.id}</strong> · {row.status==='pending'?'Superseded or changed':row.status||'Historical'}<small> {row.id}</small></p>)}</details>}
  {selected&&<div className="modal-backdrop" onMouseDown={event=>{if(event.currentTarget===event.target)close();}}><div className="modal" role="dialog" aria-modal="true" aria-labelledby="approval-dialog-title"><div className="modal-heading"><h2 id="approval-dialog-title">{choice==='resume'?'Approve and resume development':choice==='only'?'Approve and keep development paused':'Keep development paused'}</h2><button className="icon-button" aria-label="Close dialog" onClick={close}>×</button></div><p className="modal-description">{selected.exact_proposed_action}</p><p>{selected.expected_consequences||selected.why_approval_required}</p>{choice==='resume'&&<p className="panel-copy">This records your exact approval and your separate choice to resume. The controller must verify activation, installation, owner pause, and current scope before work can start.</p>}{choice==='only'&&<p className="panel-copy">The exact approval is recorded. Development remains paused until you choose Resume Development.</p>}{choice==='decline'&&<p className="panel-copy">This closes the dialog without approving or rejecting the request. Development remains paused.</p>}
   {choice!=='decline'&&<><label className="stacked-form" htmlFor="owner-approval-duration">Authorization duration</label>{persistent(selected.id)?<select id="owner-approval-duration" value={duration} onChange={event=>setDuration(event.target.value as ApprovalDuration)}><option value="until_revoked">Until I revoke it</option><option value="one_time">One task workflow</option><option value="temporary">Temporary</option></select>:null}{(!persistent(selected.id)||duration==='temporary')&&<select aria-label="Approval period" value={preset} onChange={event=>setPreset(event.target.value)}>{presets.filter(([value])=>persistent(selected.id)||value!=='30d').map(([value,label])=><option key={value} value={value}>{label}</option>)}</select>}</>}
   {choice!=='decline'&&requiresTypedApproval(selected)&&<label className="stacked-form">Type {selected.id} to confirm this sensitive action<input value={typed} onChange={event=>setTyped(event.target.value)} autoComplete="off"/></label>}
   <details className="v2-details"><summary>Exact technical binding</summary><p>Request {selected.id}</p><code>{selected.target_fingerprint}</code><code>{selected.task_fingerprint}</code></details>{error&&<p className="form-error" role="alert">{error}</p>}
   <div className="modal-actions"><button className="button" onClick={close}>Cancel</button>{choice==='decline'?<button className="button button-primary" onClick={close}>Keep Paused</button>:<button className="button button-primary" disabled={busy||!allowed(choice==='resume'?'approveAndResumeDevelopment':'approve')||(requiresTypedApproval(selected)&&typed!==selected.id)} onClick={()=>void submit()}><Check size={16}/>{choice==='resume'?'Approve & Resume Development':'Approve Only'}</button>}</div>
  </div></div>}
 </div>;
}
