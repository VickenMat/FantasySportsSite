import {test,expect} from 'vitest';
import {buildUsageView,buildSubscriptionView} from './usage';
const measured={inputTokens:10,cachedInputTokens:4,outputTokens:2,reasoningTokens:1,totalTokens:12};
const at=new Date('2026-11-28T08:30:00Z');
test('local calendar day, rolling periods and session attribution remain distinct',()=>{
 const usage={...measured,sessions:1,turns:3,periodTurns:[{...measured,sessionId:'s',at:'2026-11-28T07:00:00Z'},{...measured,sessionId:'s',at:'2026-11-28T08:10:00Z'}],sessionRecords:[{sessionId:'s',usage:measured,startedAt:'2026-11-28T08:00:00Z',endedAt:'2026-11-28T08:20:00Z',phase:'review',taskId:'task',model:'observed-model',outcome:'failed'}]};
 const v=buildUsageView(usage,[],[{id:'task',milestone:'M6.1'}],'America/Los_Angeles',at);
 expect(v.periods.today.exactTimedTurns.totalTokens).toBe(12);expect(v.periods.last24Hours.exactTimedTurns.totalTokens).toBe(24);expect(v.periods.today.sessionAttributed.totalTokens).toBe(12);expect(v.periods.today.coverage.untimedTurns).toBe(1);expect(v.breakdowns.byMilestone[0].id).toBe('M6.1');expect(v.breakdowns.byOutcome[0].id).toBe('failed');expect(v.dailyChart).toHaveLength(2);
});
test('untimed session receipts stay available separately without fabricated turn dates or zeros',()=>{
 const v=buildUsageView({sessions:1,turns:1,byTurn:[{...measured,sessionId:'s',at:null}],sessionRecords:[{sessionId:'s',usage:measured,startedAt:'2026-11-28T08:00:00Z',endedAt:'2026-11-28T08:05:00Z'}]},[],[],'America/Los_Angeles',at);
 expect(v.periods.today.exactTimedTurns.totalTokens).toBeNull();expect(v.periods.today.sessionAttributed.totalTokens).toBe(12);expect(v.periods.today.coverage.untimedTurns).toBe(1);expect(v.currentSession).toEqual([]);
});
test('cross-boundary sessions are withheld rather than allocated to the ending date',()=>{
 const v=buildUsageView({turns:0,sessionRecords:[{sessionId:'s',usage:measured,startedAt:'2026-11-28T07:59:00Z',endedAt:'2026-11-28T08:05:00Z'}]},[],[],'America/Los_Angeles',at);
 expect(v.periods.today.sessionAttributed.totalTokens).toBeNull();expect(v.periods.today.coverage.crossBoundarySessions).toBe(1);expect(v.periods.last24Hours.sessionAttributed.totalTokens).toBe(12);
});
test('shared duplicate session rows count once and cached/reasoning are subsets',()=>{
 const record={sessionId:'s',usage:measured,phase:'implementation',outcome:'completed'};
 const v=buildUsageView({sessionRecords:[record,record],...measured},[],[],'UTC',at);
 expect(v.breakdowns.byPhase[0].totalTokens).toBe(12);expect(v.breakdowns.byPhase[0].cachedInputTokens).toBe(4);expect(v.breakdowns.byPhase[0].reasoningTokens).toBe(1);
});
test('month and DST calendar semantics use actual instants, with missing metrics remaining null',()=>{
 const v=buildUsageView({periodTurns:[{...measured,at:'2026-11-01T08:30:00Z'},{...measured,at:'2026-11-01T09:30:00Z'}],turns:2},[],[],'America/Los_Angeles',new Date('2026-11-01T10:30:00Z'));
 expect(v.periods.today.exactTimedTurns.totalTokens).toBe(24);expect(v.periods.month.exactTimedTurns.totalTokens).toBe(24);expect(v.periods.lifetime.totalTokens).toBeNull();expect(buildUsageView({},[],[],'not/a-zone',at).timezone).toBe('Etc/GMT+5');
});
test('subscription windows show genuine percentage remaining, seven-day duration and stale refresh',()=>{
 const v=buildSubscriptionView({available:true,authenticationMethod:'chatgpt',collectedAt:'2026-11-28T08:00:00Z',provenance:'supported_app_server',primary:{usedPercent:37,windowMinutes:10080,resetAt:'2026-12-02T20:25:07Z'},secondary:null},'America/Los_Angeles',at);
 expect(v.primary?.remainingPercent).toBe(63);expect(v.primary?.windowLabel).toBe('7 days');expect(v.primary?.freshness).toBe('stale');expect(v.primary?.secondsUntilReset).toBeGreaterThan(0);expect(v.secondary).toBeNull();expect(v.exactRemainingTokens).toBeNull();expect(v.secondaryMessage).toMatch(/No secondary/);
});
test('unavailable and expired subscription observations do not fabricate remaining tokens',()=>{
 const v=buildSubscriptionView({primary:{usedPercent:150,resetAt:'2020-01-01T00:00:00Z'},collectedAt:null},'UTC',at);expect(v.primary?.usedPercent).toBeNull();expect(v.primary?.remainingPercent).toBeNull();expect(v.primary?.secondsUntilReset).toBe(0);expect(v.primary?.freshness).toBe('unavailable');expect(v.exactRemainingTokens).toBeNull();
});
test('current execution requires verified managed activity rather than a persisted running state',()=>{const view=buildUsageView({sessionRecords:[{sessionId:'old',state:'running',usage:measured}]},[{runId:'live',sessionId:'session',managed:true,active:true,usage:measured},{runId:'old',sessionId:'old',managed:true,active:null,state:'running'}],[],'UTC',at);expect(view.currentExecution).toHaveLength(1);expect(view.currentExecution[0].runId).toBe('live');expect(view.currentSession[0].sessionId).toBe('session');});
