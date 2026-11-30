import {it,expect} from 'vitest';
import {publicAutomation,publicApproval,validateControl} from './security';
it('projects allowlisted public fields and redacts credential-shaped text',()=>{const result=publicAutomation({mode:'assisted',apiKey:'secret',tasks:[{id:'t',title:'Test',description:'password=hunter2',privateDatabaseRows:[1],result_path:'/private/logs'}]});expect(JSON.stringify(result)).not.toContain('hunter2');expect(JSON.stringify(result)).not.toContain('privateDatabase');expect(JSON.stringify(result)).not.toContain('result_path');expect(publicApproval({id:'a',rawAuthorization:'secret'})).not.toHaveProperty('rawAuthorization');});
it('refuses shell actions, injected fields and credential guidance',()=>{expect(()=>validateControl({action:'exec',command:'anything'})).toThrow();expect(()=>validateControl({action:'pause',actor:'human'})).toThrow();expect(()=>validateControl({action:'guidance',taskId:'t',guidance:'api_key=private'})).toThrow();expect(validateControl({action:'pause'})).toBe('pause');});

it('allows only two fixed start workflows and never interprets arbitrary arguments',async()=>{
 const {executionArguments,publicDevelopmentProfile}=await import('./security');
 expect(validateControl({action:'start',workflow:'development',confirmed:true})).toBe('start');
 expect(executionArguments(undefined,false)).toEqual(['cycle','--execute-read-only','--max-tasks','1','--timeout-seconds','180']);
 expect(executionArguments('development',true)).toEqual(['develop','--max-tasks','2']);
 expect(()=>executionArguments('development',false)).toThrow();
 for(const workflow of ['shell','development --max-tasks 999',{},1])expect(()=>validateControl({action:'start',workflow,confirmed:true})).toThrow();
 expect(()=>validateControl({action:'start',workflow:'development',command:'ignored'})).toThrow();
 expect(publicDevelopmentProfile({available:false,budgets:{implementation:1800},credential:'private'})).toMatchObject({available:false,budgets:{implementation:1800}});
 expect(JSON.stringify(publicDevelopmentProfile({available:true,credential:'private'}))).not.toContain('private');
});
it('exposes bounded task phase and scope without raw model messages or credentials',()=>{
 const data=publicAutomation({active_run:{run_id:'r',phase:'reviewing',child:{pid:42,secret:'never'}},tasks:[{id:'t',phase:'testing',worktree_path:'/private/tmp/reviewed-worktree',implementation_scope:['reports/fixture.json'],execution_budget:{implementation_seconds:1800},rawMessages:'secret'}]});
 expect(data.active_run).toMatchObject({phase:'reviewing',child:{pid:42}});expect(data.tasks[0]).toMatchObject({phase:'testing',implementation_scope:['reports/fixture.json']});expect(JSON.stringify(data)).not.toContain('secret');
});
it('keeps distinct model phases and independent historical sessions separate from live managed PIDs',async()=>{
 const {agentProjection}=await import('./server');
 const state={process_observation_available:true,active_run_observed_alive:true,active_run:{run_id:'review',task_id:'t',child:{pid:42},controller:{pid:21}},tasks:[{id:'t',run_id:'review',phase:'reviewing',status:'running',worktree_path:'/tmp/isolated',branch:'automation/t',implementation_scope:['reports/test.json'],execution_history:[{run_id:'implementation',phase:'implementation'}]}]};
 const result=agentProjection(state,[{runId:'implementation',taskId:'t',state:'completed'},{runId:'review',taskId:'t',state:'running'},{runId:'history:external',sessionId:'external',state:'historical'}],()=>({worktree:null,lastActivity:null}));
 expect(result).toHaveLength(3);expect(result[0]).toMatchObject({phase:'implementation',active:false,state:'completed'});
 expect(result[1]).toMatchObject({phase:'reviewing',active:true,state:'reviewing',childPid:42,controllerPid:21,scope:['reports/test.json']});
 expect(result[2]).toMatchObject({managed:false,active:false,state:'historical',provenance:'independent_historical_codex_session',childPid:null});
 const unavailable=agentProjection({...state,process_observation_available:false,active_run_observed_alive:false},[{runId:'review',taskId:'t',state:'running'}],()=>({worktree:null,lastActivity:null}));expect(unavailable[0]).toMatchObject({active:null,state:'unavailable',childPid:null});
});

it('restricts V2 controls to fixed operations and bounded fields',()=>{
 expect(validateControl({action:'workspace',operation:'drain',timeoutSeconds:300,confirmed:true})).toBe('workspace');
 expect(validateControl({action:'workspace',operation:'resume',acknowledgeStop:true,confirmed:true})).toBe('workspace');
 expect(validateControl({action:'service',serviceId:'postgres',operation:'refresh',confirmed:true})).toBe('service');
 for(const payload of [{action:'workspace',operation:'shell'},{action:'workspace',operation:'drain',timeoutSeconds:901},{action:'service',serviceId:'postgres',operation:'exec'},{action:'service',serviceId:'postgres',operation:'stop',command:'anything'},{action:'workspace',operation:'resume',acknowledgeStop:'true'},{action:'prepareReview',approvalId:'DEV-ACTIVATION-001',target:'arbitrary'}])expect(()=>validateControl(payload)).toThrow();
});

it('exposes only request-binding references needed for live owner stages',()=>{const result=publicAutomation({tasks:[{id:'task',product_request:{requestId:'request',requestRevision:2,planFingerprint:'a'.repeat(64),privateConversation:'never publish'}}]});expect(result.tasks[0].product_request).toEqual({requestId:'request',requestRevision:2,planFingerprint:'a'.repeat(64)});expect(JSON.stringify(result)).not.toContain('privateConversation');});
it('projects only safe phase and completion receipts for the Agents page',()=>{const result=publicAutomation({tasks:[{id:'APP-FEATURE-021',status:'completed',verification:{checks:[{name:'unit',status:'passed',privateOutput:'secret'}],reviewer_distinct:true,recorded_at:'2026-11-30T18:24:27Z'},integration_complete:true,push_pending:false,execution_history:[{run_id:'private-run',phase:'implementation',role:'software_engineer',native_turn_completed:true,privateOutput:'secret'}]}]});const task=result.tasks[0];expect(task.verification).toEqual({checks:true,reviewer_distinct:true,recorded_at:'2026-11-30T18:24:27Z'});expect(task.integration_complete).toBe(true);expect(task.execution_history).toEqual([{phase:'implementation',role:'software_engineer',native_turn_completed:true}]);expect(JSON.stringify(task)).not.toContain('secret');expect(JSON.stringify(task)).not.toContain('private-run');});

it('accepts only exact standing duration decisions and supported temporary presets',()=>{
 const base={action:'approve',approvalId:'DEV-PERSISTENT-001',targetFingerprint:'a'.repeat(64),taskFingerprint:'b'.repeat(64),confirmed:true};
 for(const duration of ['until_revoked','one_time'])expect(validateControl({...base,duration})).toBe('approve');
 for(const durationPreset of ['1h','24h','7d','30d'])expect(validateControl({...base,duration:'temporary',durationPreset})).toBe('approve');
 for(const extra of [{},{duration:'forever'},{duration:['until_revoked']},{duration:'temporary'},{duration:'temporary',durationPreset:['1h']},{duration:'temporary',durationPreset:'365d'},{duration:'one_time',durationPreset:'1h'},{duration:'until_revoked',expiresAt:'2030-01-01'},{duration:'until_revoked',confirmed:false},{duration:'until_revoked',targetFingerprint:'unbound'}])expect(()=>validateControl({...base,...extra})).toThrow();
 expect(()=>validateControl({...base,approvalId:'DEV-ACTIVATION-001',duration:'until_revoked'})).toThrow();
 expect(validateControl({...base,approvalId:'DEV-ACTIVATION-001',expiresAt:'2030-01-01'})).toBe('approve');
});
it('requires exact confirmed revocation without accepting duration or activation fields',()=>{
 const base={action:'revokeAuthorization',approvalId:'DEV-PERSISTENT-001',targetFingerprint:'a'.repeat(64),taskFingerprint:'b'.repeat(64),confirmed:true};
 expect(validateControl(base)).toBe('revokeAuthorization');
 for(const extra of [{confirmed:false},{confirmed:'true'},{approvalId:undefined},{targetFingerprint:undefined},{taskFingerprint:'not-a-hash'},{duration:'until_revoked'},{activate:true}])expect(()=>validateControl({...base,...extra})).toThrow();
});
it('requires exact owner confirmation for new standing review and separate resume',()=>{
 const exact={targetFingerprint:'a'.repeat(64),taskFingerprint:'b'.repeat(64),confirmed:true};
 expect(validateControl({action:'prepareReauthorization',previousApprovalId:'DEV-PERSISTENT-001',...exact})).toBe('prepareReauthorization');
 expect(validateControl({action:'approve',approvalId:'DEV-PERSISTENT-002',duration:'until_revoked',...exact})).toBe('approve');
 expect(validateControl({action:'resumeDevelopment',approvalId:'DEV-PERSISTENT-002',...exact})).toBe('resumeDevelopment');
 for(const action of ['prepareReauthorization','resumeDevelopment']){
  const id=action==='prepareReauthorization'?{previousApprovalId:'DEV-PERSISTENT-001'}:{approvalId:'DEV-PERSISTENT-002'};
  for(const extra of [{confirmed:false},{targetFingerprint:'bad'},{command:'launchctl bootstrap'},{duration:'until_revoked'}])expect(()=>validateControl({action,...id,...exact,...extra})).toThrow();
 }
});
it('requires two explicit decisions for approve and resume while preserving exact duration and target checks',()=>{
 const base={action:'approveAndResumeDevelopment',approvalId:'DEV-PERSISTENT-010',targetFingerprint:'a'.repeat(64),taskFingerprint:'b'.repeat(64),duration:'until_revoked',confirmed:true,resumeConfirmed:true};
 expect(validateControl(base)).toBe('approveAndResumeDevelopment');
 for(const extra of [{resumeConfirmed:false},{resumeConfirmed:undefined},{confirmed:false},{targetFingerprint:'bad'},{approvalId:'DEV-MAINTENANCE-001'},{duration:'temporary'},{duration:'until_revoked',durationPreset:'1h'},{command:'resume'}])expect(()=>validateControl({...base,...extra})).toThrow();
});
it('projects duration and revocation history without exposing private authorization fields',()=>{
 const result=publicApproval({id:'standing',duration:'one_time',one_time_run_id:'bounded-run',consumed_at:'2026-11-28T12:00:00Z',status:'revoked',revoked_at:'2026-11-28T13:00:00Z',revoked_by:'owner',revocation_reason:'password=private-secret',rawAuthorization:'never publish',revocation:{privateContext:'never publish'}});
 expect(result).toMatchObject({duration:'one_time',one_time_run_id:'bounded-run',status:'revoked',revoked_by:'owner'});
 expect(JSON.stringify(result)).not.toContain('private-secret');expect(JSON.stringify(result)).not.toContain('never publish');
 expect(publicApproval({duration:'invalid'}).duration).toBeNull();expect(publicApproval({duration:['until_revoked']}).duration).toBeNull();
});
