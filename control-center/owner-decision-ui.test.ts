import {describe,expect,it} from 'vitest';
import {requiresTypedApproval} from './ui/ApprovalInbox';
import {developmentBlocker,developmentNextAction} from './ui/DevelopmentControls';
import {canApproveRecommendedPlan,productDecisionChoices} from './ui/NeedsAttention';
import type {State} from './ui/types';

describe('owner decision presentation gates',()=>{
 it('uses authenticated buttons for ordinary exact development grants but retains typed confirmation for sensitive actions',()=>{
  expect(requiresTypedApproval({id:'DEV-PERSISTENT-010',exact_proposed_action:'Authorize bounded application tasks under unchanged spending',spendingImpact:'$0'})).toBe(false);
  expect(requiresTypedApproval({id:'DELETE-001',exact_proposed_action:'Delete production league'})).toBe(true);
  expect(requiresTypedApproval({id:'DATA-001',changeDetails:{permissionChange:'new provider access'}})).toBe(true);
  expect(requiresTypedApproval({id:'SPEND-001',spendingImpact:'$50'})).toBe(true);
 });
 it('explains the exact next action when a new standing successor is pending',()=>{
  const state:State={generatedAt:new Date().toISOString(),automation:{mode:'paused'},workspace:{lifecycle:{ownerPause:true}},approvals:[{id:'DEV-PERSISTENT-009',status:'approved'},{id:'DEV-PERSISTENT-010',status:'pending'}],standingAuthorization:{approvalId:'DEV-PERSISTENT-009',active:false,sourceValid:false}};
  expect(developmentBlocker(state)).toContain('Inbox');
  expect(developmentNextAction(state)).toEqual({label:'Open Inbox',destination:'inbox'});
  state.approvals![1].status='approved';
  expect(developmentBlocker(state)).toBeNull();
 });
 it('routes publication retry and emergency stop to project controls',()=>{
  const state:State={generatedAt:new Date().toISOString(),automation:{mode:'paused'},workspace:{lifecycle:{ownerPause:true}},standingAuthorization:{persistence:{push_pending:true}}};
  expect(developmentBlocker(state)).toContain('Retry publication');
  expect(developmentNextAction(state)).toEqual({label:'Retry publication',destination:'projectSettings'});
  state.automation!.mode='emergency_stop';
  expect(developmentBlocker(state)).toContain('Emergency stop');
  expect(developmentNextAction(state)).toEqual({label:'Review stop',destination:'projectSettings'});
 });
 it('records open product questions as answers rather than prematurely approving a plan',()=>{
  const plan={fingerprint:'a'.repeat(64),recommendedApproach:'Use the documented method',questions:['Which projection source?']};
  expect(canApproveRecommendedPlan({id:'trade',title:'Trade evaluator',status:'product_decision_required',plan})).toBe(false);
  expect(canApproveRecommendedPlan({id:'trade',title:'Trade evaluator',status:'plan_ready',plan})).toBe(false);
  expect(canApproveRecommendedPlan({id:'settings',title:'Settings',status:'plan_ready',plan:{...plan,questions:[]}})).toBe(true);
  expect(productDecisionChoices({id:'trade',title:'Trade evaluator',status:'product_decision_required',plan:{...plan,alternatives:['Approve plan','Request changes']}})).toEqual([]);
  expect(productDecisionChoices({id:'trade',title:'Trade evaluator',status:'product_decision_required',plan:{...plan,design:{ownerDecisionOptions:[{label:'Redraft only',consequence:'Dynasty estimates remain unavailable.',recommended:true}]}}})).toEqual([{label:'Redraft only',consequence:'Dynasty estimates remain unavailable.',recommended:true}]);
 });
});
