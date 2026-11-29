import {it,expect} from 'vitest';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {GlobalOverview,ProjectHome,VerifiedAgents,CompletedSessionActivity,activityHeadline} from './ui/V3';
import {projectRegistry,projectSummaries} from './ui/project-registry';
import type {State} from './ui/types';

const state={generatedAt:'2026-11-29T05:00:00Z',automation:{mode:'paused',reason:'WORKSPACE_PAUSE',tasks:[{id:'APP-AUTH-005',title:'Account recovery',status:'completed',milestone:'M6',associated_commit:'24291f1'},{id:'APP-FIN-008',title:'Reservation settlement',status:'blocked',phase:'review',milestone:'M6',blocker_classification:'MODEL_BUDGET_REQUIRES_SUPPORTED_RECOVERY'}]},workspace:{lifecycle:{ownerPause:true}},coverage:{processLivenessVerified:true},agents:[{runId:'run-1',managed:true,active:false,state:'completed',phase:'implementation',taskId:'APP-AUTH-005',role:'software_engineer',startedAt:'2026-11-28T04:00:00Z',sessionId:'session-1'}],providerUsage:{retrievalStatus:'fresh',available:true,primary:{remainingPercent:48,usedPercent:52,resetsAt:'2026-12-02T20:25:07Z'}},approvals:[],activity:[]} as unknown as State;
const noop=()=>{};

it('registers only the real project and never promotes a retained session to working',()=>{
 expect(projectRegistry).toHaveLength(1);const project=projectSummaries(state,null)[0];
 expect(project.name).toBe('Fantasy Evolution');expect(project.agents).toHaveLength(0);expect(project.status).toBe('Paused by owner');expect(project.verifiedProgress).toContain('1 completed tasks recorded');
 const html=renderToStaticMarkup(React.createElement(GlobalOverview,{data:state,product:null,onProjects:noop,onInbox:noop,onActivity:noop}));
 expect(html).toContain('Codex provider usage');expect(html).toContain('48%');expect(html).toContain('Development is paused by you.');expect(html).not.toContain('session-1');
});

it('keeps project work and technical session evidence available on demand',()=>{
 const project=projectSummaries(state,null)[0];const home=renderToStaticMarkup(React.createElement(ProjectHome,{project,onWork:noop,onProduct:noop,onSettings:noop,onRoadmap:noop}));
 expect(home).toContain('Repository');expect(home).toContain('Roadmap');expect(home).toContain('Completed work');
 const agents=renderToStaticMarkup(React.createElement(VerifiedAgents,{data:state}));expect(agents).toContain('No agent is currently verified as working.');
 const activity=renderToStaticMarkup(React.createElement(CompletedSessionActivity,{data:state}));expect(activity).toContain('Completed agent sessions');expect(activity).toContain('session-1');
});

it('summarizes only meaningful activity without raw approval or task identifiers',()=>{
 const tasks=state.automation!.tasks!;
 expect(activityHeadline({id:'1',kind:'approval_required',summary:'Observed pending owner decision: DEV-PERSISTENT-004'},tasks)).toBe('An authorization review is ready');
 expect(activityHeadline({id:'2',kind:'task_state',summary:'Observed APP-FIN-008: blocked'},tasks)).toContain('Reservation settlement');
 expect(activityHeadline({id:'3',kind:'owner_login',summary:'Owner authenticated locally'},tasks)).toBeNull();
 const withActivity={...state,activity:[{id:'1',kind:'approval_required',summary:'Observed pending owner decision: DEV-PERSISTENT-004',at:'2026-11-29T05:00:00Z'},{id:'2',kind:'owner_login',summary:'Owner authenticated locally',at:'2026-11-29T04:00:00Z'}]} as State;
 const html=renderToStaticMarkup(React.createElement(GlobalOverview,{data:withActivity,product:null,onProjects:noop,onInbox:noop,onActivity:noop}));
 expect(html).toContain('An authorization review is ready');expect(html).not.toContain('DEV-PERSISTENT-004');
});
