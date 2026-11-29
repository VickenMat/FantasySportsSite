import React from 'react';
import {computerTimeZone} from '../timezone';
import type {ProviderUsageWindow,State} from './types';

const number=(value:unknown)=>typeof value==='number'&&Number.isFinite(value);
const date=(value:string|null|undefined)=>value&&Number.isFinite(Date.parse(value))?new Date(value).toLocaleString([], {dateStyle:'medium',timeStyle:'short',timeZone:computerTimeZone()}):'Not reported';
const countdown=(value:string|null|undefined,now:string)=>{
 if(!value||!Number.isFinite(Date.parse(value))||!Number.isFinite(Date.parse(now)))return 'Not reported';
 const minutes=Math.ceil((Date.parse(value)-Date.parse(now))/60000);
 if(minutes<=0)return 'Reset time reached';
 const days=Math.floor(minutes/1440),hours=Math.floor(minutes%1440/60),remaining=minutes%60;
 return days?`${days}d ${hours}h`:hours?`${hours}h ${remaining}m`:`${remaining}m`;
};
function Fact({label,children}:{label:string;children:React.ReactNode}){return <div className="v2-fact"><span>{label}</span><strong>{children}</strong></div>;}
function Window({title,window,now}:{title:string;window:ProviderUsageWindow|null;now:string}){
 return <article className="subscription-window"><h3>{title}</h3>{window?<>
  <div className="window-remaining"><strong>{number(window.remainingPercent)?`${window.remainingPercent}%`:'Not reported'}</strong><span>remaining in this provider window</span></div>
  <div className="usage-track" role="progressbar" aria-label={`${title} used`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={number(window.usedPercent)?window.usedPercent!:undefined}>{number(window.usedPercent)&&<span style={{width:`${window.usedPercent}%`}}/>}</div>
  <Fact label="Used">{number(window.usedPercent)?`${window.usedPercent}%`:'Not reported'}</Fact>
  <Fact label="Window">{number(window.windowDurationMins)?`${window.windowDurationMins} minutes`:'Not reported'}</Fact>
  <Fact label="Resets">{date(window.resetsAt)}</Fact><Fact label="Until reset">{countdown(window.resetsAt,now)}</Fact>
 </>:<p>No {title.toLowerCase()} was reported.</p>}</article>;
}
export function ProviderUsagePanel({data}:{data:State}){
 const usage=data.providerUsage,now=data.generatedAt,status=usage?.retrievalStatus??'unavailable',fresh=status==='fresh';
 const availability=!fresh?'Unavailable from current observation':usage?.available?'Ordinary usage allowed':'Provider reports no ordinary availability';
 return <section className="panel overview-panel" aria-label="Codex Provider Usage"><header className="panel-heading"><div><h2>Codex Provider Usage</h2><p>Shared provider subscription windows. Separate from local controller reservations.</p></div></header><div className="v2-content">
  <p className={fresh?'v2-provenance':'v2-note'} role="status">{fresh?'Fresh provider observation':status==='stale'?'Provider reading is stale; values below are from the last successful observation.':'Provider usage is unavailable. No allowance is inferred.'}</p>
  <Fact label="Provider availability">{availability}</Fact>
  <div className="v2-window-grid"><Window title="Primary window" window={usage?.primary??null} now={now}/>{usage?.secondary&&<Window title="Secondary window" window={usage.secondary} now={now}/>}</div>
  {!usage?.secondary&&<p className="v2-note">No secondary provider limit was reported.</p>}
  <Fact label="Credits balance">{usage?.credits?.balance??'Not reported'}</Fact>
  <Fact label="Free full resets available">{number(usage?.freeResetAvailableCount)?usage!.freeResetAvailableCount:'Not reported'}</Fact>
  <Fact label="Spend control reached">{usage?.spendControlReached===true?'Yes':usage?.spendControlReached===false?'No':'Not reported'}</Fact>
  <Fact label="Last successful observation">{date(usage?.observedAt)}</Fact>
  {usage?.limitsById?.length?<details className="v2-details"><summary>Additional provider limits ({usage.limitsById.length})</summary>{usage.limitsById.map(limit=><div key={limit.limitId}><h3>{limit.limitId}</h3><Window title="Primary window" window={limit.primary} now={now}/>{limit.secondary&&<Window title="Secondary window" window={limit.secondary} now={now}/>}</div>)}</details>:null}
  <p className="v2-provenance">Read-only app-server metadata refreshes every five minutes while this dashboard is open. No reset, credit purchase, or automatic reload is performed.</p>
 </div></section>;
}
