import 'dotenv/config';
import {randomUUID} from 'node:crypto';
import {afterAll,it,expect} from 'vitest';
import {getDatabase} from '@/lib/db';
import {createLeague} from '@/server/league';
import {createDraft,makePick} from '@/server/draft';
import {setComputerLineups,currentCompliance} from '@/server/rosters';
import {recordPositionEvidence} from '@/server/positions';
import {defaultSlots} from '@/simulation/config';
const db=getDatabase();
afterAll(()=>db.$disconnect());
async function fixture(format:'REDRAFT'|'DYNASTY'='DYNASTY'){
 const user=await db.user.findUniqueOrThrow({where:{email:process.env.DEMO_EMAIL}});
 const league=await createLeague(user.id,{name:`Computer capacity ${randomUUID()}`,sports:['NFL','NBA'],maxTeams:2,fillWithComputers:true,historical:true,seasonYear:2096,format});
 const team=await db.fantasyTeam.findFirstOrThrow({where:{leagueId:league.id,isComputer:true}});
 const roster=await db.fantasyRoster.findFirstOrThrow({where:{teamId:team.id,sport:'NBA'},include:{leagueSport:true}});
 return{user,league,team,roster};
}
async function populate(f:Awaited<ReturnType<typeof fixture>>,allBench=false){
 const rows=[];
 for(let i=0;i<14;i++){
  const player=await db.player.create({data:{sport:'NBA',displayName:`Computer ${String(i).padStart(2,'0')} ${randomUUID()}`,isSynthetic:true}});
  const slot=allBench||i>=9?'BENCH':defaultSlots.NBA[i];
  const slotIndex=allBench?i+1:i>=9?i-8:i===7?2:1;
  rows.push(await db.rosterEntry.create({data:{leagueId:f.league.id,teamId:f.team.id,rosterId:f.roster.id,seasonId:f.roster.leagueSport.seasonId,playerId:player.id,sport:'NBA',slot,slotIndex}}));
 }
 return rows;
}
it.each(['REDRAFT','DYNASTY'] as const)('preserves a capacity-compliant14-player %s NBA roster when positions cannot support a legal replacement lineup',async format=>{
 const f=await fixture(format);
 try{
  await populate(f);
  const before=await db.rosterEntry.findMany({where:{rosterId:f.roster.id},orderBy:{id:'asc'}});
  expect((await currentCompliance(db,f.team.id,new Date())).state).toBe('COMPLIANT');
  await expect(setComputerLineups(f.league.id,'NBA')).rejects.toThrow(/capacity-preserving/);
  expect(await db.rosterEntry.findMany({where:{rosterId:f.roster.id},orderBy:{id:'asc'}})).toEqual(before);
  expect(await db.rosterAssignmentEvent.count({where:{leagueId:f.league.id}})).toBe(0);
  expect((await currentCompliance(db,f.team.id,new Date())).state).toBe('COMPLIANT');
 }finally{await db.league.delete({where:{id:f.league.id}});}
});
it('uses accepted position evidence and records legal atomic computer swaps without changing ownership',async()=>{
 const f=await fixture();
 try{
  const rows=await populate(f),codes=['SG','PG','SG','SF','PF','SF','C','C','PG'];
  const known=new Date(Date.now()-3600000);
  for(let i=0;i<9;i++)await recordPositionEvidence({playerId:rows[i].playerId,seasonId:f.roster.leagueSport.seasonId,code:codes[i],kind:'LISTED',effectiveAt:known,knownAt:known,provider:'computer-capacity-fixture',externalId:randomUUID()});
  const locked=await db.rosterEntry.update({where:{id:rows[6].id},data:{lockedAt:new Date()}});
  const other=await db.fantasyRoster.findFirstOrThrow({where:{teamId:f.team.id,sport:'NFL'},include:{leagueSport:true}});
  const reservePlayer=await db.player.create({data:{sport:'NFL',displayName:`Shared reserve ${randomUUID()}`,isSynthetic:true}});
  const reserve=await db.rosterEntry.create({data:{leagueId:f.league.id,teamId:f.team.id,rosterId:other.id,seasonId:other.leagueSport.seasonId,playerId:reservePlayer.id,sport:'NFL',slot:'UNIVERSAL_BENCH',slotIndex:1}});
  expect(await setComputerLineups(f.league.id,'NBA')).toBe(8);
  expect(await db.rosterEntry.findUniqueOrThrow({where:{id:locked.id}})).toEqual(locked);
  expect(await db.rosterEntry.findUniqueOrThrow({where:{id:reserve.id}})).toEqual(reserve);
  const after=await db.rosterEntry.findMany({where:{rosterId:f.roster.id,releasedAt:null}});
  expect(after.map(e=>e.playerId).sort()).toEqual(rows.map(e=>e.playerId).sort());
  expect(after.filter(e=>e.slot==='BENCH')).toHaveLength(5);
  expect(after.find(e=>e.id===rows[0].id)?.slot).not.toBe('PG');
  expect(after.find(e=>e.id===rows[1].id)?.slot).not.toBe('SG');
  expect((await currentCompliance(db,f.team.id,new Date())).state).toBe('COMPLIANT');
  expect(await db.rosterAssignmentEvent.count({where:{leagueId:f.league.id,reason:'Computer lineup optimization'}})).toBeGreaterThan(0);
 }finally{await db.league.delete({where:{id:f.league.id}});}
});
it('refuses existing14/5 legacy overflow without silently repairing, releasing or appending moves',async()=>{
 const f=await fixture();
 try{
  await populate(f,true);
  const before=await db.rosterEntry.findMany({where:{rosterId:f.roster.id},orderBy:{id:'asc'}});
  await expect(setComputerLineups(f.league.id,'NBA')).rejects.toThrow(/existing compliant roster/);
  expect(await db.rosterEntry.findMany({where:{rosterId:f.roster.id},orderBy:{id:'asc'}})).toEqual(before);
  expect(await db.rosterAssignmentEvent.count({where:{leagueId:f.league.id}})).toBe(0);
 }finally{await db.league.delete({where:{id:f.league.id}});}
});
it('allows an NBA pick despite unrelated NFL overflow while preserving the visible NFL violation',async()=>{
 const f=await fixture();
 try{
  const draft=await createDraft(f.user.id,f.league.id,'NBA');
  const current=await db.draft.findUniqueOrThrow({where:{id:draft.id}}),teamId=current.pickOrder[current.currentPick-1];
  const nfl=await db.fantasyRoster.findFirstOrThrow({where:{teamId,sport:'NFL'},include:{leagueSport:true}});
  for(let i=1;i<=14;i++){
   const player=await db.player.create({data:{sport:'NFL',displayName:`Legacy NFL ${randomUUID()}`,isSynthetic:true}});
   await db.rosterEntry.create({data:{leagueId:f.league.id,teamId,rosterId:nfl.id,seasonId:nfl.leagueSport.seasonId,playerId:player.id,sport:'NFL',slot:'BENCH',slotIndex:i}});
  }
  const candidate=await db.player.create({data:{sport:'NBA',displayName:`Unselected ${randomUUID()}`,isSynthetic:true}});
  const picks=await db.draftPick.count({where:{draftId:draft.id}}),transactions=await db.fantasyTransaction.count({where:{leagueId:f.league.id}});
  await makePick({userId:f.user.id,draftId:draft.id,playerId:candidate.id,automatic:true});
  expect(await db.draftPick.count({where:{draftId:draft.id}})).toBe(picks+1);
  expect(await db.fantasyTransaction.count({where:{leagueId:f.league.id}})).toBe(transactions+1);
  expect(await db.rosterEntry.count({where:{leagueId:f.league.id,playerId:candidate.id,releasedAt:null}})).toBe(1);
  expect((await db.draft.findUniqueOrThrow({where:{id:draft.id}})).currentPick).toBe(current.currentPick+1);
  expect((await currentCompliance(db,teamId,new Date())).reasons.join(' ')).toMatch(/14\/5 bench/);
 }finally{await db.league.delete({where:{id:f.league.id}});}
});
