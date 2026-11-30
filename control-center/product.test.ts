import {DatabaseSync} from 'node:sqlite';
import {createHash,randomUUID} from 'node:crypto';
import {mkdtempSync,mkdirSync,writeFileSync,readFileSync,realpathSync,rmSync,symlinkSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join,dirname} from 'node:path';
import {spawnSync} from 'node:child_process';
import {afterEach,describe,it,expect} from 'vitest';
import {ProductStore,productFingerprint,type Json,type ProductRequest} from './product';
const cleanup:(()=>void)[]=[];
afterEach(()=>{for(const dispose of cleanup.splice(0).reverse())dispose();});
function fixture(){
 const repo=realpathSync(mkdtempSync(join(tmpdir(),'product-store-test-'))),dbPath=join(repo,'product.sqlite');
 cleanup.push(()=>rmSync(repo,{recursive:true,force:true}));
 const databases:DatabaseSync[]=[];
 const open=()=>{const db=new DatabaseSync(dbPath);databases.push(db);return db;};
 const db=open();cleanup.push(()=>{for(const database of databases)try{database.close();}catch{/* A restart fixture already closed this handle. */}});
 const put=(name:string,value:unknown)=>{const p=join(repo,name);mkdirSync(dirname(p),{recursive:true});writeFileSync(p,typeof value==='string'?value:JSON.stringify(value));};
 put('src/server/widget.ts','export const widget = "original";\n');
 const parent={id:'EXACT-PARENT',status:'ready',execution_kind:'writable_implementation',development:{writable_paths:['src/server/widget.ts'],checks:[],datasets:[]},authorization_scope:{actions:['implement','run_tests']}};
 put('docs/automation/TASK_QUEUE.json',{tasks:[parent]});put('docs/automation/DEVELOPMENT_TASKS.json',{tasks:{'EXACT-PARENT':{fixture:true}}});
 const store=new ProductStore(db,repo);
 const call=(action:string,data:Json={})=>store.mutate({action,...data,mutationId:randomUUID()});
 const create=(overrides:Json={})=>{const result=call('create',{request:{title:'Widget label',description:'Correct the widget label while preserving existing gameplay.',category:'minor_change',priority:10,affectedPages:['/dashboard'],expectedBehavior:'The widget displays the requested label and retains session state.',...overrides}});return store.request(result.requestId);};
 const plan=(request:ProductRequest)=>request.plans.at(-1)!;
 const approve=(request:ProductRequest)=>call('approvePlan',{requestId:request.id,planFingerprint:plan(request).fingerprint,confirmed:true});
 const observe=(tasks:Json[]=[])=>store.observe({tasks},{services:[]},[],{},{});
 const digest=()=>createHash('sha256').update(readFileSync(join(repo,'src/server/widget.ts'))).digest('hex');
 const verified=(request:ProductRequest)=>{
  const p=plan(request),taskId='SUB-WIDGET',output=productFingerprint({'src/server/widget.ts':digest()});
  store.recordAdmission(request.id,{admitted:true,taskId,planFingerprint:p.fingerprint,requestRevision:request.revision});
  const binding={requestId:request.id,planFingerprint:p.fingerprint,requestRevision:request.revision};
  const task:Json={id:taskId,title:'Widget correction',status:'completed',associated_commit:'a'.repeat(40),product_request:binding,verification:{reviewer_distinct:true,review_verdict:'accept',output_fingerprint:output,context_hashes:{'src/server/widget.ts':digest()},checks:[{kind:'unit',path:'tests/widget.test.ts',exitCode:0,stdoutSha256:'b'.repeat(64)}]}};
  put('.automation/state.json',{tasks:{[taskId]:task},product_task_bindings:{[taskId]:binding}});
  return {task,taskId,binding,output};
 };
 return {repo,db,store,put,call,create,plan,approve,observe,verified,open,digest};
}
describe('persistent product intent and exact acceptance boundaries',()=>{
 it('persists requests, conversation and revision history across a store restart',()=>{
  const f=fixture(),r=f.create({attachments:[{name:'notes.txt',type:'text/plain',text:'Owner-visible requirements note.'}]});
  f.call('message',{requestId:r.id,text:'Keep the existing navigation and add a shorter widget label.'});
  f.db.close();const reopened=new ProductStore(f.open(),f.repo),actual=reopened.request(r.id);
  expect(actual.revision).toBe(2);expect(actual.thread.some(m=>m.actor==='owner'&&m.text.includes('shorter widget'))).toBe(true);
  expect(actual.plans).toHaveLength(2);expect(actual.attachments[0].text).toBe('Owner-visible requirements note.');
  expect(actual.plans[0].method).toBe('deterministic_repository_context');
 });
 it('deduplicates an exact mutation and rejects reuse for different content',()=>{
  const f=fixture(),r=f.create(),payload={action:'message',requestId:r.id,text:'Keep the widget accessible.',mutationId:randomUUID()};
  const first=f.store.mutate(payload);expect(f.store.mutate(payload)).toEqual(first);expect(f.store.request(r.id).revision).toBe(2);
  expect(()=>f.store.mutate({...payload,text:'Different content'})).toThrow(/different content/);
 });
 it.each([
  {title:'A fake credential',description:'authorization=secret-example-value'},
  {category:'unsupported'},
  {priority:1.5},
  {unknownField:'never accepted'},
  {attachments:[{name:'binary',type:'application/octet-stream',text:'not allowed'}]},
 ])('rejects unsafe or unsupported input without partial persistence: %j',overrides=>{
  const f=fixture();expect(()=>f.create(overrides)).toThrow();expect(f.store.snapshot().requests).toHaveLength(0);
  expect(f.db.prepare('SELECT count(*) n FROM cc_product_events').get()?.n).toBe(0);
 });
 it('rejects malformed affected-page arrays rather than silently discarding owner intent',()=>{
  const f=fixture();expect(()=>f.create({affectedPages:'/dashboard'})).toThrow();
  expect(()=>f.create({affectedPages:Array.from({length:31},()=>'/dashboard')})).toThrow();
  expect(f.store.snapshot().requests).toHaveLength(0);
 });
 it('invalidates reviewed plans after feedback or affected-source changes',()=>{
  const f=fixture(),r=f.create(),fp=f.plan(r).fingerprint;expect(f.plan(r).implementationFiles).toEqual(['src/server/widget.ts']);
  f.approve(r);f.call('message',{requestId:r.id,text:'Keep keyboard navigation intact.'});
  expect(()=>f.call('approvePlan',{requestId:r.id,planFingerprint:fp,confirmed:true})).toThrow(/changed/);
  const current=f.store.request(r.id);f.put('src/server/widget.ts','export const widget = "new source";\n');
  expect(()=>f.approve(current)).toThrow(/implementation changed/);
 });
 it('rejects a stored plan whose semantics were changed without refreshing its fingerprint',()=>{
  const f=fixture(),r=f.create();r.plans[0].acceptanceCriteria=['Tampered criteria'];
  f.db.prepare('UPDATE cc_product_requests SET record=? WHERE id=?').run(JSON.stringify(r),r.id);
  expect(()=>f.approve(r)).toThrow(/plan changed/);
 });
 it('keeps verification-only plan approval nonexecutable even for matching parent paths',()=>{
  const f=fixture(),r=f.create({verificationOnly:true});expect(f.plan(r).authority.status).toBe('within_existing_exact_grant');
  f.approve(r);const result=f.call('admit',{requestId:r.id,planFingerprint:f.plan(r).fingerprint,parentTaskId:'EXACT-PARENT',confirmed:true});
  expect(result.admitted).toBe(false);expect(result.admit).toBeUndefined();expect(f.store.snapshot().intakeAuthority.active).toBe(false);
 });
 it('requires an exact current plan and keeps gameplay/restricted requests outside ordinary admission',()=>{
  const f=fixture();
  for(const overrides of [{category:'gameplay'},{title:'Activate V10 for widget'}]){
   const r=f.create(overrides);f.approve(r);const result=f.call('admit',{requestId:r.id,planFingerprint:f.plan(r).fingerprint,parentTaskId:'EXACT-PARENT',confirmed:true});
   expect(result.admitted).toBe(false);
  }
  const r=f.create();expect(()=>f.call('admit',{requestId:r.id,planFingerprint:f.plan(r).fingerprint,parentTaskId:'EXACT-PARENT',confirmed:true})).toThrow(/approve/);
 });
 it('deduplicates persistent notifications and preserves a read state during unchanged polling',()=>{
  const f=fixture(),task={id:'READ-PLAN',title:'Read-only planning',status:'completed',execution_kind:'read_only_review',phase:'planning'};
  f.observe([task]);const n=f.store.snapshot().notifications.find(x=>x.taskId===task.id)!;
  expect(n.kind).toBe('completed_analysis');f.call('readNotification',{notificationId:n.id,read:true});f.observe([task]);
  const again=f.store.snapshot().notifications.filter(x=>x.taskId===task.id);expect(again).toHaveLength(1);expect(again[0].read).toBe(true);expect(again[0].updatedAt).toBe(n.updatedAt);
 });
 it('paginates retained conversation and plan history while returning an explicit bounded view',()=>{
  const f=fixture(),r=f.create();for(let i=0;i<36;i++)f.call('message',{requestId:r.id,text:`Widget feedback revision ${i}: retain the requested behavior.`});
  const full=f.store.request(r.id),page=f.store.detail(r.id);expect(page.thread.length).toBeLessThanOrEqual(30);expect(page.plans.length).toBeLessThanOrEqual(3);
  expect(page.history.messagesRetained).toBe(full.thread.length);expect(page.history.partial).toBe(true);expect(page.history.messageBefore).not.toBeNull();
  const earlier=f.store.detail(r.id,page.history.messageBefore!,page.history.planBefore!);expect(earlier.thread.at(-1)?.id).not.toBe(page.thread.at(-1)?.id);
  expect(f.store.requestIndex().retained).toBe(1);expect(()=>f.store.detail(r.id,-1)).toThrow(/cursor/);
 });
 it('rejects unverified owner Pass, retains feedback, and creates a new revision for requested changes',()=>{
  const f=fixture(),r=f.create(),result=f.call('manualPacket',{requestId:r.id,planFingerprint:f.plan(r).fingerprint});
  expect(()=>f.call('acceptance',{packetId:result.packetId,decision:'pass'})).toThrow(/verified evidence/);
  f.call('acceptance',{packetId:result.packetId,decision:'changes',feedback:'The widget still wraps badly on mobile.'});
  expect(f.store.request(r.id).revision).toBe(2);expect(f.store.snapshot().manualPackets[0].feedback[0].text).toContain('wraps badly');
  expect(()=>f.call('acceptance',{packetId:result.packetId,decision:'pass'})).toThrow(/changed/);
 });
 it('never turns external or backslash-normalized pages into a local acceptance link',()=>{
  const f=fixture(),r=f.create({affectedPages:['/\\example.invalid','//example.invalid','https://example.invalid']});
  f.call('manualPacket',{requestId:r.id,planFingerprint:f.plan(r).fingerprint});expect(f.store.snapshot().manualPackets[0].url).toBe('http://localhost:3000');
 });
 it('rejects changed bytes before first packet creation, then only permits explicit owner acceptance of current verified output',()=>{
  const f=fixture(),r=f.create();f.approve(r);const proof=f.verified(r),original=readFileSync(join(f.repo,'src/server/widget.ts'),'utf8');
  f.put('src/server/widget.ts','export const widget = "untested edit";\n');f.observe([proof.task]);expect(f.store.snapshot().manualPackets).toHaveLength(0);
  f.put('src/server/widget.ts',original);f.observe([proof.task]);let packet=f.store.snapshot().manualPackets[0];expect(packet.implementationVerified).toBe(true);expect(packet.status).toBe('pending');
  f.put('.automation/state.json',{tasks:{[proof.taskId]:{...proof.task,status:'failed'}},product_task_bindings:{[proof.taskId]:proof.binding}});
  expect(()=>f.call('acceptance',{packetId:packet.id,decision:'pass'})).toThrow(/verified evidence/);
  f.put('.automation/state.json',{tasks:{[proof.taskId]:proof.task},product_task_bindings:{[proof.taskId]:proof.binding}});
  f.call('acceptance',{packetId:packet.id,decision:'pass',feedback:'Verified with the isolated fixture.'});packet=f.store.snapshot().manualPackets[0];expect(packet.status).toBe('passed');
 });
 it('does not follow symlinked catalogue ancestors or source files outside the sanitized repository',()=>{
  const f=fixture();mkdirSync(join(f.repo,'outside'),{recursive:true});writeFileSync(join(f.repo,'outside','catalogue.json'),JSON.stringify({privateSentinel:'must not load'}));
  mkdirSync(join(f.repo,'docs'),{recursive:true});symlinkSync(join(f.repo,'outside'),join(f.repo,'docs/product'));
  expect(f.store.snapshot().catalogue).toEqual({});
  const source=join(f.repo,'src/server/widget.ts');rmSync(source);symlinkSync(join(f.repo,'outside/catalogue.json'),source);
  const r=f.create();expect(f.plan(r).implementationFiles).toEqual([]);
 });
 it('imports only a fixed hash-bound root delivery packet, keeps it pending and deduplicates polling',()=>{
  const f=fixture(),evidence='reports/product-fixture.json';f.put(evidence,{testCount:18,passed:true});
  const evidenceHash=createHash('sha256').update(readFileSync(join(f.repo,evidence))).digest('hex');
  f.put('docs/product/delivery-acceptance.json',{automatedVerificationPassed:true,sources:[{path:'src/server/widget.ts',sha256:f.digest()}],evidence:[{path:evidence,sha256:evidenceHash}],packets:[{key:'widget-delivery',title:'Widget delivery',expectedBehavior:'The delivered widget retains its existing accessibility behavior.',fixture:'Use only the disposable widget fixture.',url:'/dashboard',steps:[{action:'Open the widget panel.',expected:'The requested label is visible.'}]}]});
  const first=f.store.snapshot();expect(first.manualPackets).toHaveLength(1);expect(first.manualPackets[0].status).toBe('pending');expect(first.manualPackets[0].deliveryProof).toMatch(/^[a-f0-9]{64}$/);
  expect(first.manualPackets[0].limitations.join(' ')).toContain('distinct from an autonomous controller receipt');
  const second=f.store.snapshot();expect(second.manualPackets).toHaveLength(1);expect(second.requests).toHaveLength(1);expect(second.notifications).toHaveLength(first.notifications.length);
  expect(()=>f.call('importDelivery',{path:evidence})).toThrow(/Unsupported/);
  f.call('acceptance',{packetId:first.manualPackets[0].id,decision:'pass',feedback:'Owner verified the fixture steps.'});
  expect(f.store.snapshot().manualPackets[0].status).toBe('passed');expect(f.store.request(first.manualPackets[0].requestId).status).toBe('owner_accepted');
 });
 it.each(['source','evidence'] as const)('rejects delivery Pass when the exact %s bytes change after publication',kind=>{
  const f=fixture(),evidence='reports/product-fixture.json';f.put(evidence,{passed:true});
  f.put('docs/product/delivery-acceptance.json',{automatedVerificationPassed:true,sources:[{path:'src/server/widget.ts',sha256:f.digest()}],evidence:[{path:evidence,sha256:createHash('sha256').update(readFileSync(join(f.repo,evidence))).digest('hex')}],packets:[{key:'widget-delivery',title:'Widget delivery',expectedBehavior:'The widget displays the verified output.',fixture:'Isolated fixture only.',url:'/dashboard',steps:[{action:'Read the widget.',expected:'Verified output is shown.'}]}]});
  const packet=f.store.snapshot().manualPackets[0];expect(packet.status).toBe('pending');
  f.put(kind==='source'?'src/server/widget.ts':evidence,kind==='source'?'export const widget = "unverified";\n':{passed:false});
  expect(()=>f.call('acceptance',{packetId:packet.id,decision:'pass'})).toThrow(/verified evidence/);
  expect(f.store.snapshot().manualPackets[0].status).toBe('stale_evidence');expect(f.store.snapshot().manualPackets[0].implementationVerified).toBe(false);
 });
 it('binds delivery acceptance to the tested stylesheet bytes as well as executable code',()=>{
  const f=fixture(),evidence='reports/product-fixture.json',style='control-center/ui/styles.css';f.put(evidence,{passed:true});f.put(style,'body { color: white; }');
  const hash=(path:string)=>createHash('sha256').update(readFileSync(join(f.repo,path))).digest('hex');
  f.put('docs/product/delivery-acceptance.json',{automatedVerificationPassed:true,sources:[{path:style,sha256:hash(style)}],evidence:[{path:evidence,sha256:hash(evidence)}],packets:[{key:'style-delivery',title:'Style delivery',expectedBehavior:'The tested typography remains readable.',fixture:'Local disposable fixture only.',url:'http://localhost:3100/',steps:[{action:'Read the panel.',expected:'Readable contrast.'}]}]});
  const packet=f.store.snapshot().manualPackets[0];expect(packet.implementationVerified).toBe(true);f.put(style,'body { color: black; }');expect(f.store.snapshot().manualPackets[0].implementationVerified).toBe(false);expect(()=>f.call('acceptance',{packetId:packet.id,decision:'pass'})).toThrow(/verified evidence/);
 });
 it('fails closed on invalid root-delivery evidence and paths without synthesizing acceptance',()=>{
  const f=fixture(),evidence='reports/product-fixture.json';f.put(evidence,{passed:true});
  const good={automatedVerificationPassed:true,sources:[{path:'src/server/widget.ts',sha256:f.digest()}],evidence:[{path:evidence,sha256:createHash('sha256').update(readFileSync(join(f.repo,evidence))).digest('hex')}],packets:[{key:'widget-delivery',title:'Widget delivery',expectedBehavior:'Verified widget result.',fixture:'Disposable fixture.',url:'/dashboard',steps:[{action:'Read.',expected:'The result is present.'}]}]};
  for(const override of [{automatedVerificationPassed:false},{evidence:[]},{sources:[{path:'../owner-auth.json',sha256:'a'.repeat(64)}]},{evidence:[{path:evidence,sha256:'f'.repeat(64)}]}]){
   f.put('docs/product/delivery-acceptance.json',{...good,...override});expect(f.store.snapshot().manualPackets).toHaveLength(0);expect(f.store.snapshot().requests).toHaveLength(0);
  }
 });

 it('keeps stale managed-source receipts out of current plans and imports a matching receipt once without granting authority',()=>{
  const f=fixture(),r=f.create(),original=readFileSync(join(f.repo,'src/server/widget.ts'),'utf8');
  f.call('managedAnalysis',{requestId:r.id,confirmed:true});const waiting=f.store.request(r.id),runId='c'.repeat(32),taskId='PMPLAN-FIXTURE';
  f.put('.automation/state.json',{tasks:{[taskId]:{status:'completed',run_id:runId,product_request_id:r.id}}});
  f.put(`.automation/product-plans/${r.id}-${waiting.revision}.json`,{requestId:r.id,requestRevision:waiting.revision,runId,taskId,executionAuthorityGranted:false,contextFiles:[{path:'src/server/widget.ts',sha256:f.digest()}],summary:'Inspect the verified widget context and retain the current gameplay rules.',findings:['A separate owner decision is required before changing behavior.'],requiresOwnerDecision:true,phases:[]});
  f.put('src/server/widget.ts','export const widget = "changed during planning";\n');
  const stale=f.store.snapshot();expect(f.store.request(r.id).revision).toBe(waiting.revision);expect(f.store.request(r.id).plans.at(-1)?.method).toBe('deterministic_repository_context');
  expect(stale.notifications.some(n=>n.title==='Planning handoff needs inspection')).toBe(true);
  f.put('src/server/widget.ts',original);f.store.snapshot();const imported=f.store.request(r.id);
  expect(imported.revision).toBe(waiting.revision+1);expect(imported.plans.at(-1)?.method).toBe('managed_orchestrator');expect(imported.plans.at(-1)?.authority.status).toBe('requires_product_decision');expect(imported.approvedPlanFingerprint).toBeUndefined();
  f.store.snapshot();expect(f.store.request(r.id).revision).toBe(imported.revision);
  expect(()=>f.call('admit',{requestId:r.id,planFingerprint:imported.plans.at(-1)?.fingerprint,parentTaskId:'EXACT-PARENT',confirmed:true})).toThrow(/approve/);
 });

});

it('withdraws ordinary packet readiness when current source proof changes while retaining packet history',()=>{const f=fixture(),r=f.create();f.approve(r);const proof=f.verified(r);f.observe([proof.task]);const original=f.store.snapshot().manualPackets[0];expect(original.implementationVerified).toBe(true);f.put('src/server/widget.ts','changed after verification');const packet=f.store.snapshot().manualPackets.find(p=>p.id===original.id)!;expect(packet.implementationVerified).toBe(false);expect(packet.status).toBe('stale_evidence');expect(()=>f.call('acceptance',{packetId:packet.id,decision:'pass'})).toThrow(/verified evidence/);});

it('prepares one exact standing proposal for an already approved canonical initiative and replays consent safely',()=>{
 const f=fixture(),created=f.create(),id='863446b7-d18e-48f0-aa76-3137deb6aa15',r={...created,id,approvedPlanFingerprint:f.plan(created).fingerprint};
 f.db.prepare('DELETE FROM cc_product_requests WHERE id=?').run(created.id);
 f.db.prepare('INSERT INTO cc_product_requests VALUES(?,?)').run(id,JSON.stringify(r));
 const taskIds=['APP-BATCH-B1-003','APP-BATCH-B2-004','APP-BATCH-C-005'];
 const task=(name:string):Json=>({id:name,title:name,description:'Exact canonical fixture',milestone:'MAINTENANCE',dependencies:[],assigned_role:'software_engineer',authorization_scope:{actions:['implement','run_tests']},execution_kind:'writable_implementation',expected_deliverable:'Reviewed change',acceptance_criteria:['Pass focused checks'],development:{writable_paths:['src/server/widget.ts'],checks:[],datasets:[]},status:'ready'});
 const fp=(t:Json)=>productFingerprint(Object.fromEntries(['id','title','description','milestone','dependencies','assigned_role','authorization_scope','execution_kind','expected_deliverable','acceptance_criteria','development'].map(k=>[k,t[k]??null])));
 const tasks=taskIds.map(task),standing=task('AUTO-PERSISTENT-011');
 f.put('docs/automation/TASK_QUEUE.json',{tasks:[...tasks,standing]});
 f.put('docs/automation/DEVELOPMENT_TASKS.json',{tasks:Object.fromEntries(tasks.map(t=>[t.id,{task_fingerprint:fp(t),development:t.development}]))});
 f.put(`docs/product/accepted/${id}-${f.plan(r).fingerprint.slice(0,16)}.json`,{requestId:id,planFingerprint:f.plan(r).fingerprint});
 f.put('AGENTS.md','bounded project instructions');f.put('.automation/launchd/development.plist','scheduler');
 const hash=(path:string)=>createHash('sha256').update(readFileSync(join(f.repo,path))).digest('hex');
 const policy={actions:['read_files','implement','run_tests','git_commit','git_push'],maxDerivedTasks:24,maxFiles:12,maxModelSeconds:900,maxTestSeconds:600};
 const manifest={approvalId:'DEV-PERSISTENT-011',files:{'AGENTS.md':hash('AGENTS.md'),'src/server/widget.ts':f.digest()},scheduler:{path:'.automation/launchd/development.plist',sha256:hash('.automation/launchd/development.plist')},configuration:{daily_model_launch_limit:64,additional_spending_usd:0},policy:{ordinaryDevelopment:policy}};
 f.put('docs/automation/PERSISTENT_ACTIVATION_MANIFEST-011.json',manifest);
 f.put('docs/automation/APPROVAL_QUEUE.json',{approvals:[{id:'DEV-PERSISTENT-011',status:'pending',target_fingerprint:productFingerprint(manifest),task_fingerprint:fp(standing)}]});
 f.store.snapshot();const linked=f.store.request(id);expect(linked.taskIds).toEqual(taskIds);
 f.store.snapshot();expect(f.store.request(id).thread.filter(m=>m.kind==='canonical_reconciliation')).toHaveLength(1);
 const prepared=f.store.preparedBuild(id);expect(prepared.ready).toBe(true);expect(prepared.taskIds).toEqual(taskIds);expect(prepared.standingApprovalId).toBe('DEV-PERSISTENT-011');expect(prepared.authorizationSummary?.rollingReservations).toBe(64);
 const mutationId=randomUUID(),payload={action:'approveBuild',requestId:id,proposalFingerprint:prepared.proposalFingerprint,confirmed:true,mutationId};
 const approved=f.store.mutate(payload);expect(f.store.mutate(payload)).toEqual(approved);expect(f.store.request(id).approvedBuildReceipt?.proposalFingerprint).toBe(prepared.proposalFingerprint);
 expect(()=>f.store.mutate({...payload,mutationId:randomUUID()})).toThrow(/already has an owner decision/);
 f.call('message',{requestId:id,text:'Follow up with a revised widget behavior.'});expect(f.store.request(id).priorBuildReceipts).toHaveLength(1);
 expect(f.store.preparedBuild(id).ready).toBe(false);
});

it('prepares bounded exact managed phases and denies stale source or proposal consent',()=>{
 const f=fixture(),r=f.create({title:'Dashboard and player card',description:'Improve the dashboard and player card views.',expectedBehavior:'Both views show current league details.'});
 f.put('src/app/dashboard/page.tsx','export default function Dashboard(){return null;}');f.put('src/components/player-card.tsx','export function PlayerCard(){return null;}');
 const hash=(path:string)=>createHash('sha256').update(readFileSync(join(f.repo,path))).digest('hex');
 const p=f.plan(r);p.method='managed_orchestrator';p.questions=[];p.dependencies=[];p.authority={status:'within_existing_exact_grant',reason:'Existing parent covers an earlier discovery file.',parentTaskIds:['EXACT-PARENT']};p.implementationFiles=['src/server/widget.ts'];
 p.contextFiles=[{path:'src/app/dashboard/page.tsx',sha256:hash('src/app/dashboard/page.tsx')},{path:'src/components/player-card.tsx',sha256:hash('src/components/player-card.tsx')}];
 p.phases=[{title:'Improve dashboard',kind:'ordinary_application',sourceFiles:['src/app/dashboard/page.tsx'],newFiles:[],testFiles:['tests/unit/dashboard.test.ts'],dependsOn:[],existingTaskIds:[],acceptanceCriteria:['Dashboard shows current league']},{title:'Create player card',kind:'ordinary_application',sourceFiles:[],newFiles:['src/components/new-player-card.tsx'],testFiles:['tests/unit/player-card.test.ts'],dependsOn:[0],existingTaskIds:[],acceptanceCriteria:['Card fits mobile layout']}];
 p.fingerprint=productFingerprint({...p,id:undefined,fingerprint:undefined});r.plans=[p];r.analysisRequested=false;
 f.db.prepare('UPDATE cc_product_requests SET record=? WHERE id=?').run(JSON.stringify(r),r.id);
 const policy={pageFiles:['src/app/dashboard/page.tsx'],readModelFiles:[],componentPrefix:'src/components/',componentDeniedTerms:['delete'],testPrefix:'tests/unit/',actions:['read_files','implement','run_tests','git_commit','git_push'],maxFiles:12,maxModelSeconds:900,maxTestSeconds:600};
 f.put('AGENTS.md','instructions');f.put('.automation/launchd/development.plist','scheduler');
 const manifest={approvalId:'DEV-PERSISTENT-011',files:{'AGENTS.md':hash('AGENTS.md')},scheduler:{path:'.automation/launchd/development.plist',sha256:hash('.automation/launchd/development.plist')},configuration:{daily_model_launch_limit:64,additional_spending_usd:0},policy:{ordinaryDevelopment:policy}};
 f.put('docs/automation/PERSISTENT_ACTIVATION_MANIFEST-011.json',manifest);
 const standing={id:'AUTO-PERSISTENT-011',title:'Standing approval',description:'Exact fixture',milestone:'MAINTENANCE',dependencies:[],assigned_role:'orchestrator',authorization_scope:{actions:['review_code']},execution_kind:'read_only_review',expected_deliverable:'Consent',acceptance_criteria:['Exact scope']};
 const fp=productFingerprint(Object.fromEntries(['id','title','description','milestone','dependencies','assigned_role','authorization_scope','execution_kind','expected_deliverable','acceptance_criteria'].map(k=>[k,(standing as Json)[k]??null])));
 const parent={id:'EXACT-PARENT',title:'Old exact parent',description:'Widget file',milestone:'MAINTENANCE',dependencies:[],assigned_role:'software_engineer',authorization_scope:{actions:['implement','run_tests']},execution_kind:'writable_implementation',expected_deliverable:'Widget',acceptance_criteria:['Widget works'],development:{writable_paths:['src/server/widget.ts'],checks:[],datasets:[]},status:'ready'};
 const parentFp=productFingerprint(Object.fromEntries(['id','title','description','milestone','dependencies','assigned_role','authorization_scope','execution_kind','expected_deliverable','acceptance_criteria','development'].map(k=>[k,(parent as Json)[k]??null])));
 f.put('docs/automation/TASK_QUEUE.json',{tasks:[parent,standing]});f.put('docs/automation/DEVELOPMENT_TASKS.json',{tasks:{'EXACT-PARENT':{task_fingerprint:parentFp,development:parent.development}}});f.put('docs/automation/APPROVAL_QUEUE.json',{approvals:[{id:'DEV-PERSISTENT-011',status:'pending',target_fingerprint:productFingerprint(manifest),task_fingerprint:fp}]});
 const prepared=f.store.preparedBuild(r.id);expect(prepared.ready).toBe(true);expect(prepared.projectTasks).toHaveLength(2);expect(prepared.parentTaskId).toBeNull();expect(prepared.taskIds).toHaveLength(2);expect(prepared.taskIds).not.toContain('EXACT-PARENT');expect((prepared.projectTasks![1].development as Json).writable_paths).toContain('src/components/new-player-card.tsx');
 const crossLanguage=spawnSync('python3',['-c',`import sys,json;sys.path.insert(0,'scripts/automation');from engine import fingerprint,task_fingerprint;d=json.load(sys.stdin);base={k:v for k,v in d.items() if k not in {'proposalFingerprint','projectTaskFingerprints'}};binding={'policy_fingerprint':d['policyFingerprint'],'request_id':d['requestId'],'request_revision':d['requestRevision'],'plan_fingerprint':d['planFingerprint'],'proposal_fingerprint':d['proposalFingerprint']};print(json.dumps({'proposal':fingerprint(base),'tasks':{t['id']:task_fingerprint({**t,'project_policy':binding}) for t in d['projectTasks']}}))`],{cwd:process.cwd(),input:JSON.stringify(prepared),encoding:'utf8'});
 expect(crossLanguage.status).toBe(0);expect(JSON.parse(crossLanguage.stdout)).toEqual({proposal:prepared.proposalFingerprint,tasks:prepared.projectTaskFingerprints});
 expect((prepared.projectTasks![1].dependencies as string[])).toEqual([prepared.projectTasks![0].id]);
 expect(Object.keys(prepared.projectTaskFingerprints!)).toEqual(prepared.taskIds);
 f.put('src/app/dashboard/page.tsx','export default function Dashboard(){return "changed";}');
 expect(f.store.preparedBuild(r.id).ready).toBe(false);
 expect(()=>f.call('approveBuild',{requestId:r.id,proposalFingerprint:prepared.proposalFingerprint,confirmed:true})).toThrow(/changed|not ready/);
});

it.each(['league deletion','remove existing league data','purge player records'])('holds destructive intent phrased as %s outside ordinary build',title=>{
 const f=fixture(),r=f.create({title,description:'Apply this change to the existing league.',expectedBehavior:'The requested operation completes.'});
 expect(f.plan(r).authority.status).toBe('restricted');expect(f.store.preparedBuild(r.id).ready).toBe(false);
});
