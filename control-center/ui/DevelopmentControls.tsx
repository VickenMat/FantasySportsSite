import React, {useState} from 'react';
import {Pause, Play} from 'lucide-react';
import type {ControlAction,State} from './types';

type Props={data:State|null;allowed:(action:string)=>boolean;control:(action:ControlAction,values?:Record<string,unknown>)=>Promise<boolean>;onInbox:()=>void;onProjectSettings:()=>void};
const exact=(value?:string|null)=>Boolean(value&&/^[a-f0-9]{64}$/.test(value));
export function developmentBlocker(data:State|null){
 if(!data)return 'Current development state is unavailable. Refresh the local connection.';
 if(data.automation?.mode==='emergency_stop')return 'Emergency stop is active. Review the stop and acknowledge it before resuming.';
 if(data.standingAuthorization?.persistence?.push_pending)return 'The authorization commit has not reached the configured upstream. Retry publication in project settings.';
 const pending=(data.approvals??[]).find(row=>row.status==='pending'&&!row.stale&&/^DEV-PERSISTENT-\d{3}$/.test(row.id));
 const approved=(data.approvals??[]).filter(row=>row.status==='approved'&&!row.stale&&/^DEV-PERSISTENT-\d{3}$/.test(row.id)).at(-1);
 if(pending)return 'A new exact authorization is waiting in Inbox. Review it before resuming.';
 if(!approved&&data.standingAuthorization?.active!==true)return 'No current exact standing authorization is active. Review Inbox.';
 if(data.standingAuthorization?.sourceValid===false&&!approved)return 'Reviewed source changed. Prepare and approve a fresh exact review.';
 return null;
}
export function developmentNextAction(data:State|null){
 if(data?.automation?.mode==='emergency_stop')return {label:'Review stop',destination:'projectSettings' as const};
 if(data?.standingAuthorization?.persistence?.push_pending)return {label:'Retry publication',destination:'projectSettings' as const};
 return {label:'Open Inbox',destination:'inbox' as const};
}
export function DevelopmentControls({data,allowed,control,onInbox,onProjectSettings}:Props){
 const [confirm,setConfirm]=useState<'pause'|'resume'|null>(null),[pending,setPending]=useState(false);
 const ownerPause=data?.workspace?.lifecycle?.ownerPause===true,mode=data?.automation?.mode;
 const active=mode==='development_autonomous'&&!ownerPause;
 const granted=(data?.approvals??[]).filter(row=>row.status==='approved'&&!row.stale&&/^DEV-PERSISTENT-\d{3}$/.test(row.id)&&exact(row.target_fingerprint)&&exact(row.task_fingerprint)).at(-1);
 const blocker=developmentBlocker(data),nextAction=developmentNextAction(data),canResume=ownerPause&&!!granted&&mode!=='emergency_stop';
 async function apply(){if(!confirm)return;setPending(true);try{const result=confirm==='pause'?await control('workspace',{operation:'pause',confirmed:true}):granted&&data?.standingAuthorization?.active!==true?await control('resumeDevelopment',{approvalId:granted.id,targetFingerprint:granted.target_fingerprint,taskFingerprint:granted.task_fingerprint,confirmed:true}):await control('workspace',{operation:'resume',confirmed:true});if(result)setConfirm(null);}finally{setPending(false);}}
 return <div className="global-development" aria-label="Development controls"><span className={`global-development-status ${active?'global-development-active':''}`}>{active?'Development running':ownerPause?'Development paused':mode==='emergency_stop'?'Development stopped':mode==='offline'?'Status unavailable':'Development '+(mode??'unavailable')}</span><button className="button" disabled={!allowed('workspace')||ownerPause||pending} onClick={()=>setConfirm('pause')}><Pause size={14}/>Pause Development</button><button className="button button-primary" disabled={!allowed(canResume&&data?.standingAuthorization?.active!==true?'resumeDevelopment':'workspace')||!canResume||Boolean(blocker)||pending} onClick={()=>setConfirm('resume')}><Play size={14}/>Resume Development</button>{blocker&&ownerPause&&<span className="global-development-reason" role="status">{blocker} <button className="global-development-help" onClick={nextAction.destination==='inbox'?onInbox:onProjectSettings}>{nextAction.label}</button></span>}
  {confirm&&<div className="modal-backdrop" onMouseDown={event=>{if(event.currentTarget===event.target&&!pending)setConfirm(null);}}><div className="modal" role="dialog" aria-modal="true" aria-labelledby="development-dialog-title"><div className="modal-heading"><h2 id="development-dialog-title">{confirm==='pause'?'Pause Development':'Resume Development'}</h2><button className="icon-button" aria-label="Close dialog" disabled={pending} onClick={()=>setConfirm(null)}>×</button></div><p className="modal-description">{confirm==='pause'?'Persist owner pause at a safe execution boundary. Current work and history remain preserved.':'Resume only under the exact approved scope after the controller verifies activation and installation.'}</p>{confirm==='resume'&&blocker&&<p className="form-error" role="alert">{blocker}</p>}<div className="modal-actions"><button className="button" disabled={pending} onClick={()=>setConfirm(null)}>Keep current status</button><button className="button button-primary" disabled={pending||confirm==='resume'&&Boolean(blocker)} onClick={()=>void apply()}>{confirm==='pause'?'Pause Development':'Resume Development'}</button></div></div></div>}
 </div>;
}
