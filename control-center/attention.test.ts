import {describe, expect, it} from 'vitest';
import {attentionCount, attentionItems} from './ui/NeedsAttention';
import type {State} from './ui/types';
import type {ProductSnapshot} from './ui/product.types';
const state = (): State => ({generatedAt: new Date().toISOString(), approvals: [
 {id:'current',status:'pending'}, {id:'old',status:'pending',stale:true},
 {id:'expired',status:'pending',changeDetails:{expired:true}},
 {id:'superseded',status:'pending',changeDetails:{superseded:true}},
 {id:'accepted',status:'approved'},
]});
describe('current owner action inbox', () => {
 it('lists only current exact approvals and verified pending implementation tests', () => {
  const product: ProductSnapshot = {requests:[{id:'qa',title:'QA',verificationOnly:true,status:'plan_ready'}],manualPackets:[
   {id:'ready',status:'pending',implementationVerified:true},
   {id:'proposal',status:'pending',implementationVerified:false},
   {id:'accepted',status:'passed',implementationVerified:true},
   {id:'qa-packet',requestId:'qa',status:'pending',implementationVerified:true},
  ]};
  const items = attentionItems(state(),product);
  expect(items.approvals.map(a=>a.id)).toEqual(['current']);
  expect(items.packets.map(p=>p.id)).toEqual(['ready']);
  expect(items.decisions).toEqual([]);
  expect(attentionCount(state(), product)).toBe(2);
 });
 it('does not turn approved capability holds or completed historical notifications into permission requests', () => {
  const data = state(); data.automation = {tasks:[{id:'done',title:'Complete',status:'completed'},{id:'qa-task',title:'QA',status:'failed'},{id:'failed',title:'Failed',status:'failed'}]};
  const product: ProductSnapshot = {requests:[
   {id:'held',title:'Already approved',status:'authorized_execution_capability_held'},
   {id:'plan',title:'Review plan',status:'managed_plan_ready'},
   {id:'qa',title:'QA',verificationOnly:true,status:'plan_ready',taskIds:['qa-task']},
  ],notifications:[
   {id:'old',taskId:'done',severity:'critical',requiredAction:'Review old failure'},
   {id:'qa',taskId:'qa-task',severity:'critical',requiredAction:'Review QA'},
   {id:'failure',taskId:'failed',severity:'critical',requiredAction:'Review failure'},
   {id:'orphan',severity:'critical',requiredAction:'Historical problem'},
   {id:'approval-notification',kind:'restricted_approval',severity:'decision'},
  ]};
  const items = attentionItems(data,product);
  expect(items.decisions).toEqual([]); // Routine planning is internal until an exact build proposal exists.
  expect(items.builds).toEqual([]);
  expect(items.problems).toEqual([]); // A failed task is an operational recovery item until explicit owner intervention is verified.
 });
 it('requires current corroboration for critical service/recovery problems and preserves an emergency stop', () => {
  const data = state(); data.automation = {mode:'emergency_stop'};
  data.workspace = {services:[{id:'postgres',status:'healthy'}]};
  data.expansion = {recovery:{interventionRequired:false}};
  const product: ProductSnapshot = {notifications:[
   {id:'service:postgres:unavailable',kind:'service_degradation',severity:'critical',requiredAction:'Inspect health'},
   {id:'recovery:intervention',kind:'failed_recovery',severity:'critical',requiredAction:'Inspect recovery'},
  ]};
  expect(attentionItems(data,product).problems).toEqual([]);
  expect(attentionCount(data,product)).toBe(2); // Current proposal plus emergency stop.
  data.workspace.services![0].status = 'unavailable';
  data.expansion.recovery!.interventionRequired = true;
  expect(attentionItems(data,product).problems.map(n=>n.id)).toEqual(['recovery:intervention']);
 });
});

it('keeps service observations out of the decision inbox until recovery explicitly requires the owner',()=>{const data={generatedAt:new Date().toISOString(),workspace:{services:[{id:'postgres',status:'unavailable'},{id:'fantasy-web',status:'degraded'}]}};expect(attentionItems(data,null).problems).toEqual([]);});

it('shows one build decision for a prepared proposal and bundles its standing review',()=>{
 const data=state();data.approvals!.push({id:'DEV-PERSISTENT-011',status:'pending'});
 const product:ProductSnapshot={requests:[{id:'feature',title:'Faster draft',status:'plan_ready',preparedBuild:{requestId:'feature',requestRevision:1,planFingerprint:'a'.repeat(64),proposalFingerprint:'b'.repeat(64),taskIds:['APP-1'],ready:true,standingApprovalId:'DEV-PERSISTENT-011'}}]};
 const items=attentionItems(data,product);
 expect(items.builds.map(row=>row.id)).toEqual(['feature']);
 expect(items.approvals.map(row=>row.id)).toEqual(['current']);
 expect(items.decisions).toEqual([]);
 expect(attentionCount(data,product)).toBe(2);
 product.requests![0].status='queued';
 expect(attentionItems(data,product).builds.map(row=>row.id)).toEqual(['feature']);
});
