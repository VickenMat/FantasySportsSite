import { expect,it } from 'vitest';
import { operationalGameClock, type OperationalGameClaim } from '@/ingestion/operational-game-events';
const at=(hour:number)=>`2036-01-20T${String(hour).padStart(2,'0')}:00:00.000Z`;
const claim=(extra:Partial<OperationalGameClaim>={}):OperationalGameClaim=>({status:'SCHEDULED',observedAt:at(8),scheduledStartsAt:at(10),actualStartsAt:null,completedAt:null,...extra});
it('locks at scheduled fallback while preserving unknown actual timestamps',()=>{expect(operationalGameClock(claim())).toMatchObject({operationalLockAt:at(10),actualStartsAt:null,actualCompletedAt:null,lockPrecision:'SCHEDULED_FALLBACK',started:false});});
it('locks immediately on observed LIVE when the schedule is later or unknown',()=>{for(const scheduledStartsAt of [null,at(12)])expect(operationalGameClock(claim({status:'LIVE',observedAt:at(9),scheduledStartsAt}))).toMatchObject({operationalLockAt:at(9),lockPrecision:'OBSERVED_IN_PROGRESS',actualStartsAt:null,started:true});});
it('uses an earlier actual start and never moves a necessary lock later',()=>{const started=operationalGameClock(claim({status:'LIVE',observedAt:at(11),actualStartsAt:at(9)}));expect(started.operationalLockAt).toBe(at(9));expect(operationalGameClock(claim({status:'LIVE',observedAt:at(12),actualStartsAt:at(11),scheduledStartsAt:at(13)}),started).operationalLockAt).toBe(at(9));});
it('permits a verified pregame delay but not an unverified revision to defer the fallback',()=>{const scheduled=operationalGameClock(claim());expect(operationalGameClock(claim({observedAt:at(9),scheduledStartsAt:at(12)}),scheduled).operationalLockAt).toBe(at(10));expect(operationalGameClock(claim({status:'POSTPONED',observedAt:at(9),scheduledStartsAt:at(12),pregameVerified:true}),scheduled).operationalLockAt).toBe(at(12));});
it('suspension/rescheduling cannot unlock a game after observed play',()=>{const started=operationalGameClock(claim({status:'LIVE',observedAt:at(11)}));for(const status of ['SUSPENDED','POSTPONED','SCHEDULED'] as const)expect(operationalGameClock(claim({status,observedAt:at(12),scheduledStartsAt:at(13),pregameVerified:true}),started)).toMatchObject({operationalLockAt:at(10),started:true});});
it('preserves bounded precision and uses lower start/upper completion boundaries',()=>{expect(operationalGameClock(claim({status:'FINAL',observedAt:at(15),scheduledStartsAt:null,startBounds:{earliest:at(9),latest:at(10)},completionBounds:{earliest:at(12),latest:at(13)}}))).toMatchObject({operationalLockAt:at(9),operationalCompletedAt:at(13),lockPrecision:'BOUNDED_START',completionPrecision:'BOUNDED_COMPLETION',actualStartsAt:null,actualCompletedAt:null});});
it('persists first observed FINAL through JSON restart and unchanged refetch/failover',()=>{const final=operationalGameClock(claim({status:'FINAL',observedAt:at(14)}));const restarted=JSON.parse(JSON.stringify(final));expect(operationalGameClock(claim({status:'FINAL',observedAt:at(16)}),restarted)).toMatchObject({operationalCompletedAt:at(14),completionPrecision:'OBSERVED_FINAL',actualCompletedAt:null});});
it('prefers exact completion initially and never shortens an established conservative hold',()=>{expect(operationalGameClock(claim({status:'FINAL',observedAt:at(14),completedAt:at(13)}))).toMatchObject({operationalCompletedAt:at(13),completionPrecision:'EXACT_VERIFIED'});const observed=operationalGameClock(claim({status:'FINAL',observedAt:at(14)}));expect(operationalGameClock(claim({status:'FINAL',observedAt:at(15),completedAt:at(13)}),observed)).toMatchObject({operationalCompletedAt:at(14),actualCompletedAt:at(13)});expect(operationalGameClock(claim({status:'FINAL',observedAt:at(16),completedAt:at(15)}),observed).operationalCompletedAt).toBe(at(15));});
it('cancelled and suspended games never establish a completion clock',()=>{for(const status of ['CANCELLED','SUSPENDED','POSTPONED'] as const)expect(operationalGameClock(claim({status,observedAt:at(14)})).operationalCompletedAt).toBeNull();});
it('rejects fabricated future event precision, inverted bounds and pre-policy observations',()=>{expect(()=>operationalGameClock(claim({observedAt:'2020-01-01T00:00:00Z'}))).toThrow(/adoption/);expect(()=>operationalGameClock(claim({status:'LIVE',actualStartsAt:at(9)}))).toThrow(/later than/);expect(()=>operationalGameClock(claim({observedAt:at(14),startBounds:{earliest:at(12),latest:at(11)}}))).toThrow(/reversed/);});

it('requires audited completion review when a final game subsequently appears live and does not silently clear it',()=>{const final=operationalGameClock(claim({status:'FINAL',observedAt:at(14)}));const reopened=operationalGameClock(claim({status:'LIVE',observedAt:at(15)}),final);expect(reopened.completionReviewPending).toBe(true);expect(operationalGameClock(claim({status:'FINAL',observedAt:at(16)}),reopened)).toMatchObject({completionReviewPending:true,operationalCompletedAt:at(14)});});

it('prefers available exact actual start over an unresolved interval before an earlier operational lock exists',()=>{expect(operationalGameClock(claim({status:'LIVE',observedAt:at(12),scheduledStartsAt:null,actualStartsAt:at(10),startBounds:{earliest:at(9),latest:at(11)}}))).toMatchObject({operationalLockAt:at(10),lockPrecision:'EXACT_VERIFIED'});});

it('preserves the played lock through a cross-week postponement, restart and resumption', () => {
 const makeup = '2036-01-28T10:00:00.000Z';
 const resumed = '2036-01-29T12:00:00.000Z';
 const scheduled = operationalGameClock(claim());
 const postponed = operationalGameClock(claim({
  status: 'POSTPONED', observedAt: at(9), scheduledStartsAt: makeup, pregameVerified: true,
 }), scheduled);
 expect(postponed).toMatchObject({
  started: false, operationalLockAt: makeup, lockPrecision: 'SCHEDULED_FALLBACK',
  actualStartsAt: null, actualCompletedAt: null,
 });

 const live = operationalGameClock(claim({
  status: 'LIVE', observedAt: '2036-01-28T11:00:00.000Z', scheduledStartsAt: makeup,
 }), postponed);
 let clock: typeof live = JSON.parse(JSON.stringify(live));
 expect(clock).toMatchObject({
  started: true, operationalLockAt: makeup, lockPrecision: 'SCHEDULED_FALLBACK',
  actualStartsAt: null, operationalCompletedAt: null, completionPrecision: null, actualCompletedAt: null,
 });
 for (const observation of [
  claim(),
  claim({ status: 'POSTPONED', observedAt: at(9), scheduledStartsAt: resumed, pregameVerified: true }),
  claim({ status: 'SUSPENDED', observedAt: '2036-01-28T12:00:00.000Z', scheduledStartsAt: resumed }),
  claim({ status: 'LIVE', observedAt: resumed, scheduledStartsAt: resumed }),
 ]) {
  clock = operationalGameClock(observation, clock);
  expect(clock).toEqual(live);
 }
});

it('keeps open start evidence observational and retains bounded endpoints through stale replays', () => {
 const live = operationalGameClock(claim({
  status: 'LIVE', observedAt: at(11), scheduledStartsAt: null,
  startBounds: { earliest: null, latest: at(10) },
 }));
 expect(live).toMatchObject({
  operationalLockAt: at(11), lockPrecision: 'OBSERVED_IN_PROGRESS', actualStartsAt: null,
 });

 const suspended = operationalGameClock(claim({
  status: 'SUSPENDED', observedAt: at(12), scheduledStartsAt: null,
  startBounds: { earliest: at(9), latest: at(10) },
 }), live);
 expect(suspended).toMatchObject({
  operationalLockAt: at(9), lockPrecision: 'BOUNDED_START', actualStartsAt: null,
  operationalCompletedAt: null, completionPrecision: null, actualCompletedAt: null,
 });

 const final = operationalGameClock(claim({
  status: 'FINAL', observedAt: at(15), scheduledStartsAt: null,
  completionBounds: { earliest: null, latest: at(14) },
 }), suspended);
 expect(final).toMatchObject({
  operationalLockAt: at(9), lockPrecision: 'BOUNDED_START', actualStartsAt: null,
  operationalCompletedAt: at(14), completionPrecision: 'BOUNDED_COMPLETION', actualCompletedAt: null,
 });
 const restarted: typeof final = JSON.parse(JSON.stringify(final));
 const staleFinal = claim({ status: 'FINAL', observedAt: at(9), scheduledStartsAt: null });
 expect(operationalGameClock(staleFinal, restarted)).toEqual(final);
});

it('assigns precision only to evidence that supports the selected lock', () => {
 const unscheduled = operationalGameClock(claim({ scheduledStartsAt: null }));
 expect(unscheduled).toMatchObject({ operationalLockAt: null, lockPrecision: null, actualStartsAt: null });

 const scheduled = operationalGameClock(claim({ observedAt: at(10) }));
 expect(scheduled).toMatchObject({
  started: false, operationalLockAt: at(10), lockPrecision: 'SCHEDULED_FALLBACK', actualStartsAt: null,
 });

 const live = operationalGameClock(claim({ status: 'LIVE', observedAt: at(11), actualStartsAt: at(10) }), scheduled);
 const suspended = operationalGameClock(claim({
  status: 'SUSPENDED', observedAt: at(12), startBounds: { earliest: at(10), latest: at(11) },
 }), live);
 expect(suspended).toMatchObject({
  started: true, operationalLockAt: at(10), lockPrecision: 'EXACT_VERIFIED', actualStartsAt: at(10),
 });
});
