import {describe,it,expect} from 'vitest';
import {planComputerLineup} from '@/rosters/computer-lineup';
import {defaultSlots} from '@/simulation/config';
import type {Sport} from '@/generated/prisma/enums';
const row=(id:string,slot='BENCH',slotIndex=1,positions:string[]=[],rosterId='target',locked=false)=>({id,rosterId,slot,slotIndex,locked,positions:new Set(positions)});
const input=(sport:Sport='NBA')=>({sport,rosterId:'target',starters:[...defaultSlots[sport]],bench:5,universalBench:5,entries:[] as ReturnType<typeof row>[]});

describe('computer lineup capacity and evidence',()=>{
 it('reproduces the old14unknown→BENCH14 defect but refuses a new illegal placement',()=>{
  const fixture=input();fixture.entries=Array.from({length:14},(_,i)=>row(`p${i}`,i<9?fixture.starters[i]:'BENCH',i<9?1:i-8));
  // Old fallback wrote each unassigned athlete to ++benchIndex, ignoring five-slot capacity.
  const prior=fixture.entries.map((entry,index)=>({...entry,slot:'BENCH',slotIndex:index+1}));
  expect(prior.filter(entry=>entry.slot==='BENCH')).toHaveLength(14);
  expect(planComputerLineup(fixture)).toBeNull();
  expect(fixture.entries.filter(entry=>entry.slot==='BENCH')).toHaveLength(5);
 });
 it.each(['NFL','MLB','NBA','NHL'] as Sport[])('bounds unknown reserve placements independently for %s',sport=>{
  const fixture=input(sport);fixture.entries=Array.from({length:10},(_,i)=>row(`p${i}`,i<5?'BENCH':'UNIVERSAL_BENCH',i%5+1));
  const plan=planComputerLineup(fixture)!;
  expect(plan.filter(entry=>entry.slot==='BENCH')).toHaveLength(5);expect(plan.filter(entry=>entry.slot==='UNIVERSAL_BENCH')).toHaveLength(5);
  expect(plan.every(entry=>entry.slotIndex<=5)).toBe(true);
  fixture.entries.push(row('eleventh','UNIVERSAL_BENCH',6));expect(planComputerLineup(fixture)).toBeNull();
 });
 it('reserves locked starters and shared bench positions owned in another sport',()=>{
  const fixture=input();fixture.starters=['C'];fixture.bench=1;fixture.universalBench=1;
  fixture.entries=[row('locked','C',1,['C'],'target',true),row('center','BENCH',1,['C']),row('other','UNIVERSAL_BENCH',1,[],'other'),row('unknown','UNIVERSAL_BENCH',2)];
  expect(planComputerLineup(fixture)).toBeNull();
  fixture.entries.pop();const plan=planComputerLineup(fixture)!;
  expect(plan).toEqual([{id:'center',slot:'BENCH',slotIndex:1}]);
 });
 it('preserves IR and rookie overflow rather than silently promoting them',()=>{
  const fixture=input();fixture.starters=['C'];fixture.entries=[row('ir','UNIVERSAL_IR',1,['C']),row('rookie','ROOKIE_OVERFLOW',1,['C'])];
  expect(planComputerLineup(fixture)).toEqual([]);
 });
 it('matches flexible athletes without stranding a specialist',()=>{
  const fixture=input();fixture.starters=['PG','SG'];fixture.bench=0;fixture.universalBench=0;
  fixture.entries=[row('flex','PG',1,['PG','SG']),row('only-pg','SG',1,['PG'])];
  const plan=planComputerLineup(fixture)!;
  expect(plan.find(entry=>entry.id==='flex')?.slot).toBe('SG');expect(plan.find(entry=>entry.id==='only-pg')?.slot).toBe('PG');
 });
 it('agrees with an independent exhaustive legal maximum for every tiny two-position graph',()=>{
  const choices=[[],['PG'],['SG'],['PG','SG']];
  const brute=(positions:string[][],player=0,occupied=0):number=>{
   if(player===positions.length)return 0;
   let best=brute(positions,player+1,occupied);
   for(const [slot,mask] of [['PG',1],['SG',2]] as const)if(!(occupied&mask)&&positions[player].includes(slot))best=Math.max(best,1+brute(positions,player+1,occupied|mask));
   return best;
  };
  for(const a of choices)for(const b of choices)for(const c of choices){
   const fixture=input();fixture.starters=['PG','SG'];fixture.bench=3;fixture.universalBench=0;
   fixture.entries=[a,b,c].map((positions,index)=>row(`p${index}`,'BENCH',index+1,positions));
   const plan=planComputerLineup(fixture)!;
   expect(plan.filter(entry=>entry.slot!=='BENCH')).toHaveLength(brute([a,b,c]));
   expect(new Set(plan.map(entry=>entry.id)).size).toBe(3);
   expect(new Set(plan.map(entry=>`${entry.slot}:${entry.slotIndex}`)).size).toBe(3);
  }
 });
 it('rejects an out-of-range locked starter instead of adding further starters around it',()=>{
  const fixture=input();fixture.starters=['C'];fixture.entries=[row('legacy-locked','C',2,['C'],'target',true),row('available','BENCH',1,['C'])];
  expect(planComputerLineup(fixture)).toBeNull();
 });
 it('honors zero/custom bench capacity without borrowing IR',()=>{
  const fixture=input();fixture.starters=['PG'];fixture.bench=0;fixture.universalBench=0;fixture.entries=[row('unknown')];
  expect(planComputerLineup(fixture)).toBeNull();fixture.bench=1;expect(planComputerLineup(fixture)).toEqual([{id:'unknown',slot:'BENCH',slotIndex:1}]);
 });
});
