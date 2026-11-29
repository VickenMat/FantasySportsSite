/** Read-only provider usage projection. This never participates in task admission. */
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {join} from 'node:path';
import {safeEnvironment} from './infrastructure';

const exec=promisify(execFile);
const INTERVAL_MS=5*60*1000;
type Row=Record<string,unknown>;
const obj=(value:unknown):Row=>value!==null&&typeof value==='object'&&!Array.isArray(value)?value as Row:{};
const pct=(value:unknown):number|null=>typeof value==='number'&&Number.isFinite(value)&&value>=0&&value<=100?value:null;
const count=(value:unknown):number|null=>typeof value==='number'&&Number.isSafeInteger(value)&&value>=0?value:null;
const stamp=(value:unknown):string|null=>typeof value==='string'&&Number.isFinite(Date.parse(value))?new Date(value).toISOString():null;
function window(value:unknown){if(value===null||value===undefined)return null;const row=obj(value),used=pct(row.usedPercent);if(used===null)return null;return {usedPercent:used,remainingPercent:100-used,windowDurationMins:count(row.windowDurationMins),resetsAt:stamp(row.resetsAt)};}
function credits(value:unknown){const row=obj(value),balance=row.balance;return {hasCredits:typeof row.hasCredits==='boolean'?row.hasCredits:null,unlimited:typeof row.unlimited==='boolean'?row.unlimited:null,balance:typeof balance==='string'&&/^\d{1,12}(?:\.\d{1,6})?$/.test(balance)?balance:null};}
export type ProviderUsage=Omit<ReturnType<typeof sanitizeProviderUsage>,'primary'|'observedAt'>&{primary:ReturnType<typeof window>;observedAt:string|null;retrievalStatus:'fresh'|'stale'|'unavailable';nextRefreshAt:string|null;lastError:string|null};
export function sanitizeProviderUsage(value:unknown){const row=obj(value),observation=obj(row.observation),primary=window(row.primary),secondary=window(row.secondary);if(!primary||observation.stale!==false||!stamp(observation.observedAt)||(row.secondary!==null&&row.secondary!==undefined&&!secondary))throw Error('Provider observation unavailable.');
 const additional=Array.isArray(row.limitsById)?row.limitsById.slice(0,32).map(obj).filter(x=>typeof x.limitId==='string'&&/^[A-Za-z][A-Za-z0-9_-]{0,63}$/.test(x.limitId as string)).map(x=>({limitId:x.limitId as string,primary:window(x.primary),secondary:window(x.secondary),spendControlReached:typeof x.spendControlReached==='boolean'?x.spendControlReached:null})):[];
 return {available:row.available===true&&row.ordinaryUsageAllowed===true&&primary.remainingPercent>0&&(!secondary||secondary.remainingPercent>0)&&row.spendControlReached!==true&&row.rateLimitReachedType==null,ordinaryUsageAllowed:typeof row.ordinaryUsageAllowed==='boolean'?row.ordinaryUsageAllowed:null,primary,secondary,limitsById:additional,credits:credits(row.credits),spendControlReached:typeof row.spendControlReached==='boolean'?row.spendControlReached:null,rateLimitReachedType:typeof row.rateLimitReachedType==='string'&&/^[A-Za-z0-9_-]{1,64}$/.test(row.rateLimitReachedType)?row.rateLimitReachedType:null,freeResetAvailableCount:count(row.freeResetAvailableCount),observedAt:stamp(observation.observedAt)!};}
export async function readProviderUsage(repo:string,python='/usr/local/bin/python3'){
 const {stdout}=await exec(python,['-m','codex_provider_usage','--codex','/opt/homebrew/bin/codex','--timeout','8','--attempts','2'],{cwd:repo,env:{...safeEnvironment(),PYTHONPATH:join(repo,'tools/codex-provider-usage/src')},timeout:20000,maxBuffer:65536});
 return JSON.parse(stdout) as unknown;
}
export class ProviderUsageService{
 private last:ReturnType<typeof sanitizeProviderUsage>|null=null;
 private nextAt=0;
 private failures=0;
 private lastError:string|null=null;
 private pending:Promise<ProviderUsage>|null=null;
 constructor(private readonly probe:()=>Promise<unknown>,private readonly clock:()=>number=Date.now){}
 sample():Promise<ProviderUsage>{if(this.pending)return this.pending;const now=this.clock();if(now<this.nextAt)return Promise.resolve(this.report(now));this.pending=this.refresh().finally(()=>{this.pending=null;});return this.pending;}
 private async refresh():Promise<ProviderUsage>{try{this.last=sanitizeProviderUsage(await this.probe());this.failures=0;this.lastError=null;this.nextAt=this.clock()+INTERVAL_MS;}catch{this.failures=Math.min(4,this.failures+1);this.lastError='PROVIDER_USAGE_UNAVAILABLE';this.nextAt=this.clock()+Math.min(INTERVAL_MS,60_000*2**(this.failures-1));}return this.report(this.clock());}
 private report(now:number):ProviderUsage{const fresh=!!this.last&&this.lastError===null&&now<this.nextAt;const base:Omit<ProviderUsage,'retrievalStatus'|'nextRefreshAt'|'lastError'>=this.last??{available:false,ordinaryUsageAllowed:null,primary:null,secondary:null,limitsById:[],credits:{hasCredits:null,unlimited:null,balance:null},spendControlReached:null,rateLimitReachedType:null,freeResetAvailableCount:null,observedAt:null};return {...base,available:fresh&&base.available,retrievalStatus:fresh?'fresh':this.last?'stale':'unavailable',nextRefreshAt:this.nextAt?new Date(this.nextAt).toISOString():null,lastError:this.lastError};}
}
