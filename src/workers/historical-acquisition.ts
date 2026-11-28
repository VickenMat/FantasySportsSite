/** Fixed, inactive-by-default operator. No specialist receives this capability. */
import {readFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {homedir} from 'node:os';
import {fingerprint} from '../ingestion/contracts';
import {historicalManifestSchema,validateHistoricalManifest,type HistoricalAuthorization,type HistoricalCatalogueEntry} from '../ingestion/open-data/historical-contracts';
import {acquireHistoricalEvidence} from '../ingestion/open-data/historical-acquisition';
import {verifyHistoricalAuthority} from '../ingestion/open-data/historical-authority';
import {historicalProgress} from '../ingestion/open-data/historical-status';
import {historicalSharedBudget} from '../ingestion/open-data/historical-budget';
const run=promisify(execFile);
async function main(){
 const args=process.argv.slice(2);if(args.length===0||args[0]==='--status'){console.log(JSON.stringify({...JSON.parse(await readFile('reports/historical-acquisition-status.json','utf8')),runtime:await historicalProgress()}));return;}
 if(args.length!==2||args[0]!=='--execute'||!/^[a-f0-9]{64}$/.test(args[1]))throw Error('Only --status or --execute exact-manifest-fingerprint is supported.');
 if(process.env.AUTOMATION_AGENT_CONTEXT==='1')throw Error('Offline specialists cannot operate acquisition.');
 const manifestFingerprint=args[1],index=JSON.parse(await readFile('reports/historical-acquisition-manifests.json','utf8')) as {manifests:unknown[]},raw=index.manifests.find(m=>fingerprint(m)===manifestFingerprint);if(!raw)throw Error('No exact committed acquisition manifest.');
 const manifest=historicalManifestSchema.parse(raw),code="import json,sys;from pathlib import Path;sys.path.insert(0,'scripts/automation');from development import DevEngine;from standing_activation import verify_acquisition;print(json.dumps(verify_acquisition(DevEngine(Path.cwd()),sys.argv[1])))";
 const result=await run('python3',['-c',code,manifestFingerprint],{cwd:process.cwd(),timeout:15000,maxBuffer:64*1024,env:{NODE_ENV:process.env.NODE_ENV??'development',PATH:'/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin',HOME:homedir(),AUTOMATION_AGENT_CONTEXT:'0'}});
 const gate=JSON.parse(result.stdout) as {authorized?:boolean;manifestFingerprint?:string;expiresAt?:string};if(gate.authorized!==true||gate.manifestFingerprint!==manifestFingerprint||!gate.expiresAt||Date.parse(gate.expiresAt)<=Date.now())throw Error('Armed exact acquisition scope unavailable.');
 const catalogue=JSON.parse(await readFile('reports/historical-acquisition-catalogue.json','utf8')) as HistoricalCatalogueEntry[],authorization=JSON.parse(await readFile('.automation/historical-acquisition/authorization.json','utf8')) as HistoricalAuthorization;
 authorization.expiresAt=new Date(Math.min(Date.parse(authorization.expiresAt),Date.parse(gate.expiresAt!))).toISOString();validateHistoricalManifest(manifest,catalogue,authorization);
 const url=new URL(process.env.DATABASE_URL??'');if(!['localhost','127.0.0.1'].includes(url.hostname)||url.pathname!=='/fantasy_evolution'||url.searchParams.has('schema'))throw Error('Authorized local request-bookkeeping database required.');
 const {getDatabase}=await import('../lib/db');const db=getDatabase();try{const shared=await historicalSharedBudget(db,manifest,manifestFingerprint);const {receipt}=await acquireHistoricalEvidence(manifest,{catalogue,authorization,gate:shared,assertAuthority:()=>verifyHistoricalAuthority('acquisition',manifestFingerprint)});console.log(JSON.stringify({manifestFingerprint,status:'RETRIEVED_PENDING_SCIENTIFIC_REVIEW',requests:receipt.requestsUsed,bytes:receipt.retrievedBytes,quarantined:receipt.quarantined,sourceSha256:receipt.sourceSha256,canonicalWrites:0}));}finally{await db.$disconnect();}
}
if(process.argv[1]&&resolve(process.argv[1])===resolve('src/workers/historical-acquisition.ts'))main().catch(()=>{console.error('Historical acquisition refused or failed; retained evidence and approvals remain unchanged.');process.exitCode=1;});
