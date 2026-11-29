import {it,expect,vi} from 'vitest';
import {ProviderUsageService,sanitizeProviderUsage} from './provider-usage';

const observation={available:true,ordinaryUsageAllowed:true,primary:{usedPercent:52,remainingPercent:48,windowDurationMins:10080,resetsAt:'2026-12-02T20:25:07Z'},secondary:null,limitsById:[{limitId:'codex',primary:{usedPercent:52,remainingPercent:48,windowDurationMins:10080,resetsAt:'2026-12-02T20:25:07Z'},secondary:null,spendControlReached:false}],credits:{hasCredits:false,unlimited:false,balance:'0'},spendControlReached:false,rateLimitReachedType:null,freeResetAvailableCount:1,observation:{observedAt:'2026-11-29T04:46:06Z',stale:false},accountId:'private-account',installationId:'private-install',resetCreditId:'private-reset'};

it('publishes only validated provider metrics and never private identifiers',()=>{
 const value=sanitizeProviderUsage(observation);
 expect(value.primary.remainingPercent).toBe(48);
 expect(value.secondary).toBeNull();
 expect(value.limitsById[0].primary?.usedPercent).toBe(52);
 expect(value.freeResetAvailableCount).toBe(1);
 const encoded=JSON.stringify(value);
 for(const privateValue of ['private-account','private-install','private-reset'])expect(encoded).not.toContain(privateValue);
 expect(()=>sanitizeProviderUsage({...observation,primary:{usedPercent:'52'}})).toThrow();
 expect(()=>sanitizeProviderUsage({...observation,observation:{stale:true,observedAt:'2026-11-29T04:46:06Z'}})).toThrow();
});

it('refreshes at five minutes and coalesces simultaneous reads',async()=>{
 let now=1_800_000_000_000;const probe=vi.fn(async()=>observation),service=new ProviderUsageService(probe,()=>now);
 const [a,b]=await Promise.all([service.sample(),service.sample()]);expect(a.retrievalStatus).toBe('fresh');expect(b.primary?.usedPercent).toBe(52);expect(probe).toHaveBeenCalledTimes(1);
 now+=299_000;await service.sample();expect(probe).toHaveBeenCalledTimes(1);
 now+=1_000;await service.sample();expect(probe).toHaveBeenCalledTimes(2);
});

it('labels failed refresh stale, fails closed, and backs off retries',async()=>{
 let now=1_800_000_000_000,calls=0;const service=new ProviderUsageService(async()=>{calls++;if(calls>1)throw Error('private provider response');return observation;},()=>now);
 expect((await service.sample()).available).toBe(true);
 now+=300_000;const stale=await service.sample();expect(stale.retrievalStatus).toBe('stale');expect(stale.available).toBe(false);expect(stale.primary?.usedPercent).toBe(52);expect(JSON.stringify(stale)).not.toContain('private provider response');
 await service.sample();expect(calls).toBe(2);
 now+=60_000;await service.sample();expect(calls).toBe(3);
});

it('reports unavailable without fabricating zero when no observation succeeds',async()=>{
 const service=new ProviderUsageService(async()=>{throw Error('expired authentication');});
 const result=await service.sample();expect(result.retrievalStatus).toBe('unavailable');expect(result.available).toBe(false);expect(result.primary).toBeNull();expect(result.credits.balance).toBeNull();
});
