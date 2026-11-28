/** Fixed trusted-controller calls only; no caller-supplied Python, URL or shell. */
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {homedir} from 'node:os';
const run=promisify(execFile);
export async function verifyHistoricalAuthority(kind:'acquisition'|'handoff',fingerprint:string,targetTask?:string){
 if(process.env.AUTOMATION_AGENT_CONTEXT==='1'||!/^[a-f0-9]{64}$/.test(fingerprint)||targetTask!==undefined&&!/^[A-Za-z0-9_.:-]{1,160}$/.test(targetTask))throw Error('Offline specialists cannot authorize evidence operations.');
 const code="import json,sys;from pathlib import Path;sys.path.insert(0,'scripts/automation');from development import DevEngine;from standing_activation import verify_acquisition,verify_evidence_handoff;e=DevEngine(Path.cwd());p=e.runtime/'workspace/lifecycle.json';l=json.loads(p.read_text()) if p.exists() else {};assert not l.get('ownerPause') and not l.get('drain') and e.control().get('mode') not in ['paused','emergency_stop','approval_required'];r=verify_acquisition(e,sys.argv[2]) if sys.argv[1]=='acquisition' else verify_evidence_handoff(e,sys.argv[2],sys.argv[3]);print(json.dumps(r))";
 const result=await run('python3',['-c',code,kind,fingerprint,targetTask??''],{cwd:process.cwd(),timeout:15000,maxBuffer:65536,env:{NODE_ENV:process.env.NODE_ENV??'development',PATH:'/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin',HOME:homedir(),AUTOMATION_AGENT_CONTEXT:'0'}}),proof=JSON.parse(result.stdout) as {authorized?:boolean;manifestFingerprint?:string;handoffFingerprint?:string;targetTask?:string;authorizationFingerprint?:string;expiresAt?:string;permittedDatasets?:{path:string;sha256:string}[]};
 if(proof.authorized!==true||(kind==='acquisition'?proof.manifestFingerprint!==fingerprint:proof.handoffFingerprint!==fingerprint||proof.targetTask!==targetTask)||!proof.expiresAt||Date.parse(proof.expiresAt)<=Date.now()||!/^[a-f0-9]{64}$/.test(proof.authorizationFingerprint??''))throw Error('Exact current standing evidence authority unavailable.');return proof as {authorized:true;authorizationFingerprint:string;expiresAt:string;permittedDatasets?:{path:string;sha256:string}[]};
}
