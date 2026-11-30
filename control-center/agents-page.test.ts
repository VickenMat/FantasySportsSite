import {expect,it} from 'vitest';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {AgentsPage} from './ui/AgentsPage';
import type {State} from './ui/types';

const now=new Date().toISOString();
const fixture=():State=>({generatedAt:now,coverage:{processLivenessVerified:true},automation:{mode:'development_autonomous',tasks:[
 {id:'APP-FEATURE-021',title:'Complete NFL/NBA draft and league-entry reliability',status:'completed',execution_kind:'writable_implementation',associated_commit:'abc',integration_complete:true,push_pending:false,verification:{checks:[{status:'passed'}],reviewer_distinct:true,recorded_at:now}},
 {id:'APP-FEATURE-022',title:'Roster eligibility, waivers and cross-sport transactions',status:'running',phase:'review',execution_kind:'writable_implementation',assigned_role:'software_engineer',execution_history:[{run_id:'implementation-1',phase:'implementation',native_turn_completed:true}],verification:{checks:[{status:'passed'}]}},
 {id:'APP-FEATURE-023',title:'Player locks, standings, playoffs and season rollover',status:'ready',execution_kind:'writable_implementation',priority:2,dependencies:['APP-FEATURE-022']},
 {id:'APP-FEATURE-024',title:'Playable website usability, accessibility and mobile flow',status:'ready',execution_kind:'writable_implementation',priority:3,dependencies:['APP-FEATURE-021']},
 {id:'APP-FEATURE-025',title:'Trusted two-account feature acceptance',status:'blocked',execution_kind:'implementation_handoff',blocker_classification:'TRUSTED_DB_BROWSER_EXECUTION_PROFILE_UNAVAILABLE'},
 {id:'AUTO-PERSISTENT-008',title:'Authorization review',status:'approval_required'}
 ]},agents:[
 {runId:'review-1',sessionId:'native-review',taskId:'APP-FEATURE-022',role:'independent_reviewer',phase:'review',state:'running',active:true,managed:true,startedAt:now,elapsedSeconds:48},
 {runId:'old-run',sessionId:'old-session',taskId:'APP-FEATURE-021',role:'software_engineer',phase:'implementation',state:'interrupted',active:false,managed:true,startedAt:'2026-11-28T00:00:00Z'},
 {runId:'external',sessionId:'external-session',role:'software_engineer',state:'running',active:true,managed:false}
 ],roles:[{name:'software_engineer',description:'Can implement approved tasks'}],approvals:[]});

it('shows verified live review separately from the assigned implementer and keeps history collapsed',()=>{
 const html=renderToStaticMarkup(React.createElement(AgentsPage,{data:fixture(),product:null}));
 expect(html).toContain('Agent overview');expect(html).toContain('Working now');expect(html).toContain('Independent Reviewer');expect(html).toContain('Developed by Software Engineer');expect(html).toContain('48 seconds');expect(html).toContain('Review');
 expect(html).toContain('Execution history');expect(html).toContain('Configured roles');expect(html).not.toContain('Needs your attention');
 expect(html).toContain('Reviewed and published');expect(html).toContain('Draft auto-picks now reject stale turns');expect(html).toContain('Completed '+new Date(now).toLocaleString([], {dateStyle:'medium',timeStyle:'short'}));
 expect(html).not.toContain('1 completed agent session');
});

it('orders eligible work and explains dependencies without counting historical or configured agents',()=>{
 const state=fixture();state.agents=[];const html=renderToStaticMarkup(React.createElement(AgentsPage,{data:state,product:null}));
 expect(html).toContain('No agent is currently verified as working.');expect(html).toContain('After Roster eligibility, waivers and cross-sport transactions is complete.');expect(html).toContain('No unfinished task dependency.');
 expect(html.indexOf('Player locks, standings')).toBeLessThan(html.indexOf('Playable website usability'));
 expect(html).not.toContain('Needs your attention');
});

it('shows only current owner decisions as attention and hides stale or approved proposals',()=>{
 const state=fixture();state.approvals=[{id:'pending',status:'pending',question:'Review the changed source',why_approval_required:'New source bytes need review.',expected_consequences:'Development remains paused.'},{id:'old',status:'pending',stale:true,question:'Old review'},{id:'done',status:'approved',question:'Already approved'}];
 const html=renderToStaticMarkup(React.createElement(AgentsPage,{data:state,product:null}));
 expect(html).toContain('Needs your attention');expect(html).toContain('Review the changed source');expect(html).toContain('Development remains paused.');expect(html).not.toContain('Old review');expect(html).not.toContain('Already approved');
});

it('does not present a stale active receipt as current work',()=>{
 const state=fixture();state.generatedAt='2026-11-28T00:00:00Z';const html=renderToStaticMarkup(React.createElement(AgentsPage,{data:state,product:null}));
 expect(html).toContain('Live observation is out of date');expect(html).not.toContain('Developed by Software Engineer');
});
