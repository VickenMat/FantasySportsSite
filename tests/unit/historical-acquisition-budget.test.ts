import {it,expect} from 'vitest';
import type {PrismaClient} from '@/generated/prisma/client';
import {fingerprint} from '@/ingestion/contracts';
import {historicalSharedBudget} from '@/ingestion/open-data/historical-budget';
import type {HistoricalManifest} from '@/ingestion/open-data/historical-contracts';
function storage(prior:number,age:number){
 const at=new Date('2026-11-28T12:00:00Z'),provider='open-release:sportsdataverse',prefix=`professional-request:${fingerprint(provider)}:`,rows:{key:string;windowStart:Date;count:number;expiresAt:Date}[]=Array.from({length:prior},(_,i)=>({key:prefix+i,windowStart:new Date(+at-age),count:1,expiresAt:new Date(+at+3600000)}));
 const state={id:'state',leaseToken:null as string|null,leaseUntil:null as Date|null,nextPollAt:at,requests:0},tx={$executeRaw:async()=>0,professionalSyncState:{findFirst:async()=>null,upsert:async()=>state,findUniqueOrThrow:async()=>state,update:async(args:{data:Record<string,unknown>})=>{if(args.data.leaseToken)state.leaseToken=String(args.data.leaseToken);if(args.data.leaseUntil instanceof Date)state.leaseUntil=args.data.leaseUntil;if(args.data.requests)state.requests++;return state;},updateMany:async()=>({count:1})},rateLimitBucket:{findFirst:async(args:{where:{key:{startsWith:string}}})=>rows.find(r=>r.key.startsWith(args.where.key.startsWith))??null,findMany:async(args:{where:{key:{startsWith:string};windowStart:{gt:Date}}})=>rows.filter(r=>r.key.startsWith(args.where.key.startsWith)&&r.windowStart>args.where.windowStart.gt).sort((a,b)=>+a.windowStart-+b.windowStart),create:async(args:{data:typeof rows[number]})=>{rows.push(args.data);return args.data;}}};
 const db={$transaction:async<T>(f:(value:typeof tx)=>Promise<T>)=>f(tx)} as unknown as PrismaClient;
 const manifest={product:{provider:'sportsdataverse',sport:'NHL'},transport:{deadlineMs:10000}} as HistoricalManifest;
 return{db,at,rows,prefix,manifest,state};
}
it.each([{prior:59,age:100,label:'minute60'},{prior:599,age:120000,label:'hour600'}])('charges the same existing rolling provider quota at $label rather than a fresh per-acquisition budget',async({prior,age})=>{
 const f=storage(prior,age),gate=await historicalSharedBudget(f.db,f.manifest,'a'.repeat(64),()=>f.at);await gate.reserve();expect(f.rows.filter(r=>r.key.startsWith(f.prefix))).toHaveLength(prior+1);expect(f.state.requests).toBe(1);await expect(gate.reserve()).rejects.toThrow(/60\/minute600\/hour/);expect(f.rows.filter(r=>r.key.startsWith(f.prefix))).toHaveLength(prior+1);
});
it('retains the provider lease fence before any quota reservation',async()=>{const f=storage(0,0),gate=await historicalSharedBudget(f.db,f.manifest,'a'.repeat(64),()=>f.at);f.state.leaseToken='replacement-owner';await expect(gate.reserve()).rejects.toThrow(/lease lost/);expect(f.rows).toHaveLength(0);});
