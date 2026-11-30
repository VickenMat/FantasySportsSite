import {beforeEach,afterEach,it,expect} from 'vitest';
import {mkdtempSync,mkdirSync,writeFileSync,readFileSync,rmSync,statSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {execFileSync,spawn} from 'node:child_process';
import net from 'node:net';
import http from 'node:http';
import {createCenter} from './server';
let repo:string,center:ReturnType<typeof createCenter>,url:string,cookie:string,csrf:string;
const password='isolated-test-owner-password';
async function port(){const s=net.createServer();await new Promise<void>(r=>s.listen(0,'127.0.0.1',r));const p=(s.address() as net.AddressInfo).port;await new Promise<void>(r=>s.close(()=>r()));return p;}
beforeEach(async()=>{
 repo=mkdtempSync(join(tmpdir(),'control-center-test-'));execFileSync('/usr/bin/git',['init','--quiet'],{cwd:repo});writeFileSync(join(repo,'marker'),'fixture');execFileSync('/usr/bin/git',['-c','user.name=Fixture','-c','user.email=fixture@example.invalid','add','.'],{cwd:repo});execFileSync('/usr/bin/git',['-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','--quiet','-m','fixture'],{cwd:repo});
 mkdirSync(join(repo,'docs/automation'),{recursive:true});const task={id:'T1',title:'Harmless fixture',description:'Never execute a model',milestone:'AUTOMATION',priority:1,dependencies:[],assigned_role:'independent_reviewer',authorization_scope:{actions:['read_files','review_code'],target_fingerprint:null,approval_id:null},execution_kind:'read_only_review',expected_deliverable:'fixture',acceptance_criteria:['No model calls'],status:'ready',attempt_count:0,last_execution_time:null,associated_commit:null,blocker_classification:null};
 writeFileSync(join(repo,'docs/automation/TASK_QUEUE.json'),JSON.stringify({version:1,mode:'assisted',max_specialists:3,tasks:[task]}));writeFileSync(join(repo,'docs/automation/APPROVAL_QUEUE.json'),JSON.stringify({version:1,approvals:[]}));
 center=createCenter({repo,port:await port(),testMode:true,testPassword:password});await new Promise<void>(r=>center.server.listen(center.port,'127.0.0.1',r));url=`http://127.0.0.1:${center.port}`;cookie='';csrf='';
});
afterEach(async()=>{if(center)await center.close();rmSync(repo,{recursive:true,force:true});});
async function login(){const r=await fetch(url+'/api/login',{method:'POST',headers:{Origin:url,'Content-Type':'application/json'},body:JSON.stringify({password})});expect(r.status).toBe(200);cookie=r.headers.get('set-cookie')!.split(';')[0];csrf=(await r.json()).csrfToken;}
async function control(data:Record<string,unknown>,headers:Record<string,string>={}){return fetch(url+'/api/control',{method:'POST',headers:{Cookie:cookie,Origin:url,'Content-Type':'application/json','X-CSRF-Token':csrf,...headers},body:JSON.stringify(data)});}
it('returns sanitized live provider usage only through the authenticated state API',async()=>{
 await center.close();let calls=0;
 center=createCenter({repo,port:await port(),testMode:true,testPassword:password,testProviderUsageProbe:async()=>{calls++;return {available:true,ordinaryUsageAllowed:true,primary:{usedPercent:52,windowDurationMins:10080,resetsAt:'2026-12-02T20:25:07Z'},secondary:null,limitsById:[{limitId:'codex',primary:{usedPercent:52,windowDurationMins:10080,resetsAt:'2026-12-02T20:25:07Z'}}],credits:{balance:'0',hasCredits:false},freeResetAvailableCount:1,observation:{observedAt:'2026-11-29T04:46:06Z',stale:false},accountId:'private-account',resetCreditId:'private-reset'};}});
 await new Promise<void>(r=>center.server.listen(center.port,'127.0.0.1',r));url=`http://127.0.0.1:${center.port}`;
 expect((await fetch(url+'/api/state')).status).toBe(401);
 await login();const first=await (await fetch(url+'/api/state',{headers:{Cookie:cookie}})).json();
 expect(first.providerUsage).toMatchObject({retrievalStatus:'fresh',primary:{usedPercent:52,remainingPercent:48},freeResetAvailableCount:1});
 expect(JSON.stringify(first.providerUsage)).not.toContain('private-account');expect(JSON.stringify(first.providerUsage)).not.toContain('private-reset');
 await fetch(url+'/api/state',{headers:{Cookie:cookie}});expect(calls).toBe(1);
});
it('requires owner auth and protects controls with exact origin and CSRF',async()=>{
 expect((await fetch(url+'/api/state')).status).toBe(401);await login();expect((await control({action:'pause'},{'X-CSRF-Token':'invalid'})).status).toBe(403);expect((await control({action:'pause'},{Origin:'http://evil.invalid'})).status).toBe(403);expect((await control({action:'shell',command:'not executable'})).status).toBe(400);expect((await control({action:'pause',actor:'agent'})).status).toBe(400);
});
it('advertises the authenticated approve and resume action in owner state',async()=>{
 expect((await fetch(url+'/api/state')).status).toBe(401);
 await login();const response=await fetch(url+'/api/state',{headers:{Cookie:cookie}});expect(response.status).toBe(200);
 const state=await response.json();expect(state.capabilities.controls).toContain('approveAndResumeDevelopment');
});
it('applies pause/resume and persists priority, concurrency and guidance without DB access',async()=>{
 await login();expect((await control({action:'pause'})).status).toBe(200);expect(JSON.parse(readFileSync(join(repo,'.automation/control.json'),'utf8')).mode).toBe('paused');expect((await control({action:'resume'})).status).toBe(200);expect((await control({action:'prioritize',taskId:'T1',priority:9})).status).toBe(200);expect((await control({action:'concurrency',limit:2})).status).toBe(200);expect((await control({action:'guidance',taskId:'T1',guidance:'Preserve the source evidence.'})).status).toBe(200);const queue=JSON.parse(readFileSync(join(repo,'docs/automation/TASK_QUEUE.json'),'utf8'));expect(queue.max_specialists).toBe(2);expect(queue.tasks[0].priority).toBe(9);expect(queue.tasks[0].authorization_scope.actions).toEqual(['read_files','review_code']);expect(queue.tasks[0].description).toContain('Preserve');
});
it('requires explicit emergency acknowledgement and refuses stale cancellation',async()=>{
 await login();expect((await control({action:'stop'})).status).toBe(200);expect((await control({action:'resume'})).status).toBe(400);expect((await control({action:'resume',acknowledgeStop:true})).status).toBe(200);expect((await control({action:'cancel',runId:'stale'})).status).toBe(400);
});
it('rejects rebinding hosts and malformed request targets without crashing',async()=>{
 await new Promise<void>((resolveTest,reject)=>{const req=http.request({hostname:'127.0.0.1',port:center.port,path:'http://[invalid',headers:{Host:`127.0.0.1:${center.port}`}},res=>{expect(res.statusCode).toBe(400);res.resume();res.on('end',resolveTest);});req.on('error',reject);req.end();});
 await new Promise<void>((resolveTest,reject)=>{const req=http.request({hostname:'127.0.0.1',port:center.port,path:'/api/health',headers:{Host:`evil.invalid:${center.port}`}},res=>{expect(res.statusCode).toBe(403);res.resume();res.on('end',resolveTest);});req.on('error',reject);req.end();});expect((await fetch(url+'/api/health')).status).toBe(200);
});
it('does not expose stored credential values, raw state or private log payloads',async()=>{
 mkdirSync(join(repo,'.automation'),{recursive:true});writeFileSync(join(repo,'.automation/state.json'),JSON.stringify({version:1,tasks:{T1:{rawAuthorization:'Bearer fixture-secret',result_path:'/private/log',status:'ready'}},executions:[]}));await login();const state=await (await fetch(url+'/api/state',{headers:{Cookie:cookie}})).json();const encoded=JSON.stringify(state);expect(encoded).not.toContain(password);expect(encoded).not.toContain('fixture-secret');expect(encoded).not.toContain('result_path');expect(state.agents).toEqual([]);expect(state.roles.every((r:{active?:boolean})=>r.active!==true)).toBe(true);expect(statSync(join(repo,'.automation/control-center/control.sqlite')).mode&0o777).toBe(0o600);
});
it('authenticates only the local owner and explicitly invalidates the browser session',async()=>{
 const bad=await fetch(url+'/api/login',{method:'POST',headers:{Origin:url,'Content-Type':'application/json'},body:JSON.stringify({password:'incorrect'})});expect(bad.status).toBe(401);await login();const session=await fetch(url+'/api/session',{headers:{Cookie:cookie}});expect(session.status).toBe(200);const response=await fetch(url+'/api/logout',{method:'POST',headers:{Cookie:cookie,Origin:url,'Content-Type':'application/json','X-CSRF-Token':csrf},body:'{}'});expect(response.status).toBe(200);expect((await fetch(url+'/api/session',{headers:{Cookie:cookie}})).status).toBe(401);
});
it('requires exact pending approval targets and never grants a missing proposal',async()=>{await login();expect((await control({action:'approve',approvalId:'MISSING',targetFingerprint:'a'.repeat(64),taskFingerprint:'b'.repeat(64),expiresAt:'2099-01-01T00:00:00Z',confirmed:true})).status).toBe(400);expect(JSON.parse(readFileSync(join(repo,'docs/automation/APPROVAL_QUEUE.json'),'utf8')).approvals).toEqual([]);});
function prepareProposal(){
 const project=process.cwd(),python='/usr/local/bin/python3';const names=JSON.parse(execFileSync(python,['-c','import sys,json;sys.path.insert(0,sys.argv[1]);from prepare_activation import CRITICAL;print(json.dumps(CRITICAL))',join(project,'scripts/automation')],{encoding:'utf8'})) as string[];
 for(const name of names){const p=join(repo,name);mkdirSync(join(p,'..'),{recursive:true});writeFileSync(p,'isolated reviewed source fixture\n');}
 const queue=JSON.parse(readFileSync(join(repo,'docs/automation/TASK_QUEUE.json'),'utf8'));const source=JSON.parse(readFileSync(join(project,'docs/automation/TASK_QUEUE.json'),'utf8')).tasks.find((t:{id:string})=>t.id==='AUTO-UNATTENDED-009');source.authorization_scope.target_fingerprint=null;source.authorization_scope.approval_id=null;queue.tasks.push(source);writeFileSync(join(repo,'docs/automation/TASK_QUEUE.json'),JSON.stringify(queue));
 const approvals=JSON.parse(readFileSync(join(project,'docs/automation/APPROVAL_QUEUE.json'),'utf8'));for(const a of approvals.approvals){a.status='pending';a.decision=null;a.target_fingerprint=null;a.task_fingerprint=null;a.expires_at=null;}writeFileSync(join(repo,'docs/automation/APPROVAL_QUEUE.json'),JSON.stringify(approvals));
 return JSON.parse(execFileSync(python,[join(project,'scripts/automation/prepare_activation.py'),'--repo',repo,'--bind-pending-queues'],{encoding:'utf8'}));
}
it('records exact owner approval and rejection with immutable audit history but never arms a job',async()=>{
 const prepared=prepareProposal();await login();const target={approvalId:'AUTO-ACTIVATION-001',targetFingerprint:prepared.target_fingerprint,taskFingerprint:prepared.task_fingerprint,confirmed:true};const expiresAt=new Date(Date.now()+3600000).toISOString();expect((await control({action:'approve',...target,expiresAt})).status).toBe(200);
 let data=JSON.parse(readFileSync(join(repo,'docs/automation/APPROVAL_QUEUE.json'),'utf8'));expect(data.approvals[0]).toMatchObject({status:'approved',target_fingerprint:prepared.target_fingerprint,task_fingerprint:prepared.task_fingerprint});expect(data.approvals[0].decision.actor).toBe('project_owner');expect((await control({action:'reject',...target})).status).toBe(200);data=JSON.parse(readFileSync(join(repo,'docs/automation/APPROVAL_QUEUE.json'),'utf8'));expect(data.approvals[0].status).toBe('rejected');
 const state=await (await fetch(url+'/api/state',{headers:{Cookie:cookie}})).json();const record=state.activity.find((a:{kind:string})=>a.kind==='approve');expect(JSON.parse(record.metadata)).toMatchObject({targetFingerprint:prepared.target_fingerprint,taskFingerprint:prepared.task_fingerprint,expiresAt,actor:'authenticated_owner'});expect(state.automation.mode).toBe('assisted');
});
it('refuses expired expiry and changed source/target through the authenticated approval adapter',async()=>{
 const p=prepareProposal();await login();const input={action:'approve',approvalId:'AUTO-ACTIVATION-001',targetFingerprint:p.target_fingerprint,taskFingerprint:p.task_fingerprint,confirmed:true};expect((await control({...input,expiresAt:'2000-01-01T00:00:00Z'})).status).toBe(400);expect((await control({...input,targetFingerprint:'0'.repeat(64),expiresAt:new Date(Date.now()+3600000).toISOString()})).status).toBe(400);writeFileSync(join(repo,'.gitignore'),'changed reviewed source');expect((await control({...input,expiresAt:new Date(Date.now()+3600000).toISOString()})).status).toBe(400);expect(JSON.parse(readFileSync(join(repo,'docs/automation/APPROVAL_QUEUE.json'),'utf8')).approvals[0].status).toBe('pending');
});
it('reserves start before an asynchronous allowance probe and refuses a concurrent duplicate',async()=>{
 await center.close();let release!:(value:null)=>void,entered!:()=>void;const probing=new Promise<void>(r=>{entered=r;});center=createCenter({repo,port:await port(),testMode:true,testPassword:password,testSubscriptionProbe:()=>{entered();return new Promise<null>(r=>{release=r;});}});await new Promise<void>(r=>center.server.listen(center.port,'127.0.0.1',r));url=`http://127.0.0.1:${center.port}`;
 mkdirSync(join(repo,'scripts/automation'),{recursive:true});writeFileSync(join(repo,'scripts/automation/orchestrator.py'),'import time\ntime.sleep(0.3)\n');await login();const first=control({action:'start',confirmed:true});await probing;const duplicate=await control({action:'start',confirmed:true});expect(duplicate.status).toBe(409);release(null);expect((await first).status).toBe(202);await new Promise(r=>setTimeout(r,500));
});
it('a failed bridge executable cannot crash the local HTTP service or cause a model fallback',async()=>{
 await center.close();center=createCenter({repo,port:await port(),testMode:true,testPassword:password,python:'/nonexistent/control-center-python'});await new Promise<void>(r=>center.server.listen(center.port,'127.0.0.1',r));url=`http://127.0.0.1:${center.port}`;await login();expect((await control({action:'start',confirmed:true})).status).toBe(409);expect((await fetch(url+'/api/health')).status).toBe(200);
});
it('treats an interrupted auxiliary PID registry as unavailable and does not echo malformed input',async()=>{
 writeFileSync(join(repo,'.automation/control-center/controller.json'),'{partial');await login();const response=await fetch(url+'/api/state',{headers:{Cookie:cookie}});expect(response.status).toBe(200);expect((await response.json()).automation.recovery_required).toBe(true);const malformed=await fetch(url+'/api/control',{method:'POST',headers:{Cookie:cookie,Origin:url,'Content-Type':'application/json','X-CSRF-Token':csrf},body:'private-unstructured-secret'});expect(malformed.status).toBe(400);expect(await malformed.text()).not.toContain('private-unstructured-secret');
});
it('cancels only the exact observed test-owned process group and persists a safe pause',async()=>{
 await login();const sleeper=spawn('/usr/local/bin/python3',['-c','import time;time.sleep(30)'],{detached:true,stdio:'ignore'});let ended=false;sleeper.on('exit',()=>{ended=true;});
 try{const observed=await center.ownerControl({action:'identity',pid:sleeper.pid});expect(observed.identity).toBeTruthy();const runId='a'.repeat(32);writeFileSync(join(repo,'.automation/active-run.json'),JSON.stringify({run_id:runId,task_id:'T1',child:observed.identity}));expect((await control({action:'cancel',runId:'b'.repeat(32)})).status).toBe(400);expect(ended).toBe(false);const result=await control({action:'cancel',runId});expect(result.status).toBe(200);expect((await result.json()).cancelled).toBe(true);expect(JSON.parse(readFileSync(join(repo,'.automation/control.json'),'utf8')).mode).toBe('paused');for(let i=0;i<30&&!ended;i++)await new Promise(r=>setTimeout(r,20));expect(ended).toBe(true);}finally{if(!ended&&sleeper.pid)try{process.kill(-sleeper.pid,'SIGKILL');}catch{}}
});
it('rejects unavailable writable profiles and arbitrary workflow before any model launch',async()=>{
 await login();expect((await control({action:'start',workflow:'development --unsafe',confirmed:true})).status).toBe(400);
 // No development engine is installed in this isolated project; capability must fail closed.
 const status=await (await fetch(url+'/api/state',{headers:{Cookie:cookie}})).json();
 if(!status.capabilities.writableExecution)expect((await control({action:'start',workflow:'development',confirmed:true})).status).toBe(400);
 expect((await control({action:'start',workflow:'development',confirmed:true,command:'not executable'})).status).toBe(400);
});
it('launches only fixed development argv in an isolated harmless script and keeps scheduling disabled',async()=>{
 mkdirSync(join(repo,'scripts/automation'),{recursive:true});writeFileSync(join(repo,'scripts/automation/orchestrator.py'),"import sys,json,pathlib\npathlib.Path('.automation/test-development-argv.json').write_text(json.dumps(sys.argv[1:]))\n");
 await login();const state=await (await fetch(url+'/api/state',{headers:{Cookie:cookie}})).json();
 // This path becomes available only when the reviewed DevEngine module is installed.
 if(!state.capabilities.writableExecution){expect((await control({action:'start',workflow:'development',confirmed:true})).status).toBe(400);return;}
 expect(state.capabilities.schedulerActivation).toBe(false);const response=await control({action:'start',workflow:'development',confirmed:true});expect(response.status).toBe(202);const receipt=await response.json();expect(receipt).toMatchObject({workflow:'development',profile:'isolated_development',bounds:{maxTasks:2}});
 for(let i=0;i<30;i++){try{expect(JSON.parse(readFileSync(join(repo,'.automation/test-development-argv.json'),'utf8'))).toEqual(['develop','--max-tasks','2']);return;}catch{await new Promise(resolve=>setTimeout(resolve,25));}}
 throw Error('Harmless fixed development launcher did not publish its argv receipt.');
});
it('owner guidance rebinds only an exact unclaimed writable grant and fails closed on a mismatched grant',async()=>{
 const queuePath=join(repo,'docs/automation/TASK_QUEUE.json'),grantPath=join(repo,'docs/automation/DEVELOPMENT_TASKS.json');const queue=JSON.parse(readFileSync(queuePath,'utf8'));const task=queue.tasks[0];
 task.assigned_role='software_engineer';task.execution_kind='writable_implementation';task.authorization_scope.actions=['implement','run_tests'];task.development={writable_paths:['reports/guidance-fixture.md','tests/guidance-fixture.py'],datasets:[],checks:[{kind:'python_script',path:'tests/guidance-fixture.py'}],budget_kind:'implementation',model_seconds:10,test_seconds:10,push:false};writeFileSync(queuePath,JSON.stringify(queue));
 const fingerprint=()=>execFileSync('/usr/local/bin/python3',['-c',"import json,sys;sys.path.insert(0,sys.argv[1]);from engine import task_fingerprint;print(task_fingerprint(json.load(open(sys.argv[2]))['tasks'][0]))",join(process.cwd(),'scripts/automation'),queuePath],{encoding:'utf8'}).trim();
 const before=fingerprint(),profile=JSON.stringify(task.development),scope=JSON.stringify(task.authorization_scope);writeFileSync(grantPath,JSON.stringify({version:1,tasks:{T1:{task_fingerprint:'0'.repeat(64),development:task.development}}}));
 await login();expect((await control({action:'guidance',taskId:'T1',guidance:'Preserve unknown values.'})).status).toBe(400);expect(fingerprint()).toBe(before);
 writeFileSync(grantPath,JSON.stringify({version:1,tasks:{T1:{task_fingerprint:before,development:task.development}}}));const response=await control({action:'guidance',taskId:'T1',guidance:'Preserve unknown values.'});expect(response.status).toBe(200);expect(await response.json()).toMatchObject({activationReviewRequired:true});
 const after=fingerprint(),updated=JSON.parse(readFileSync(queuePath,'utf8')).tasks[0],grant=JSON.parse(readFileSync(grantPath,'utf8')).tasks.T1;
 expect(after).not.toBe(before);expect(grant.task_fingerprint).toBe(after);expect(JSON.stringify(grant.development)).toBe(profile);expect(JSON.stringify(updated.authorization_scope)).toBe(scope);expect(updated.description).toContain('Preserve unknown values.');expect(JSON.parse(readFileSync(join(repo,'docs/automation/APPROVAL_QUEUE.json'),'utf8')).approvals).toEqual([]);
});
