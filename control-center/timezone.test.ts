import {it,expect} from 'vitest';
import {computerTimeZone,FALLBACK_TIME_ZONE} from './timezone';
import {buildUsageView,buildSubscriptionView} from './usage';
it('detects the current computer zone afresh rather than pinning a previous zone',()=>{
 let current='Asia/Tokyo';const detect=()=>current;
 expect(computerTimeZone(detect)).toBe('Asia/Tokyo');current='Europe/London';expect(computerTimeZone(detect)).toBe('Europe/London');
 expect(computerTimeZone()).toBe(Intl.DateTimeFormat().resolvedOptions().timeZone);
 expect(buildUsageView({},[],[]).timezone).toBe(computerTimeZone());expect(buildSubscriptionView({}).timezone).toBe(computerTimeZone());
});
it('falls back to EST for absent, invalid or failed detection',()=>{
 for(const value of [undefined,null,'','invalid/zone'])expect(computerTimeZone(()=>value)).toBe(FALLBACK_TIME_ZONE);
 expect(computerTimeZone(()=>{throw Error('unavailable');})).toBe(FALLBACK_TIME_ZONE);
 // EST means UTC−05:00 even when daylight saving applies to Eastern cities.
 expect(new Intl.DateTimeFormat('en-US',{timeZone:FALLBACK_TIME_ZONE,hour:'2-digit',hourCycle:'h23'}).format(new Date('2026-07-01T12:00:00Z'))).toBe('07');
});
it('groups usage days and reset times in the selected zone without changing source timestamps',()=>{
 const at=new Date('2026-11-29T02:00:00Z');
 const usage={periodTurns:[{at:'2026-11-28T14:00:00Z'}]};const view=buildUsageView(usage,[],[],'Asia/Tokyo',at);expect(view.timezone).toBe('Asia/Tokyo');expect(view.periods.today.exactTimedTurns.turnCount).toBe(0);expect(buildUsageView(usage,[],[],'Etc/GMT+5',at).periods.today.exactTimedTurns.turnCount).toBe(1);
 const reset='2026-11-29T02:00:00Z';const s=buildSubscriptionView({collectedAt:reset,primary:{resetAt:reset}},'Asia/Tokyo',at);
 expect(s.primary?.resetAt).toBe(new Date(reset).toISOString());expect(s.primary?.resetLabel).toContain('11:00');
});
