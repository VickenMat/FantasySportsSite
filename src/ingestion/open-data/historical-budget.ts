import {randomUUID} from 'node:crypto';
import type {PrismaClient} from '@/generated/prisma/client';
import {reserveProviderRequest} from '../request-budget';
import {releaseRequestWindows} from './registry';
import {withSerializableRetry} from '@/server/serializable-retry';
import type {HistoricalManifest} from './historical-contracts';
/** Same provider namespace, lease checks, policy and rolling reservations as
 * synchronizeRelease. Future authorized runtime writes bookkeeping only. */
export async function historicalSharedBudget(db:PrismaClient,manifest:HistoricalManifest,manifestFingerprint:string,clock=()=>new Date()){
 const provider=`open-release:${manifest.product.provider}`,token=randomUUID(),at=clock(),key={provider,sport:manifest.product.sport,stream:`HISTORICAL:${manifestFingerprint}`};
 const claim=await db.$transaction(async tx=>{
  await tx.$executeRaw`SELECT pg_advisory_xact_lock(hashtextextended(${provider},0))`;
  if(await tx.professionalSyncState.findFirst({where:{provider,OR:[{leaseUntil:{gt:at}},{lastFailure:'HTTP_429',nextPollAt:{gt:at}}]}}))throw Error('Shared provider concurrency/backoff prohibits acquisition.');
  const state=await tx.professionalSyncState.upsert({where:{provider_sport_stream:key},create:{...key,nextPollAt:at},update:{}});
  if(state.nextPollAt>at)throw Error('Historical acquisition backoff remains active.');
  return tx.professionalSyncState.update({where:{id:state.id},data:{leaseToken:token,leaseUntil:new Date(+at+manifest.transport.deadlineMs+1000)}});
 });
 return{
  reserve:()=>withSerializableRetry(()=>db.$transaction(async tx=>{
   const owner=await tx.professionalSyncState.findUniqueOrThrow({where:{id:claim.id}}),now=clock();if(owner.leaseToken!==token||!owner.leaseUntil||owner.leaseUntil<=now)throw Error('Historical provider lease lost.');
   const result=await reserveProviderRequest(tx,provider,releaseRequestWindows,now);if(result.status!=='RESERVED')throw Error('Shared60/minute600/hour provider budget unavailable.');await tx.professionalSyncState.update({where:{id:claim.id},data:{requests:{increment:1}}});
  },{isolationLevel:'Serializable'})),
  finish:async(failureStatus:number|null=null,retryAfterMs=0)=>{const now=clock();await db.professionalSyncState.updateMany({where:{id:claim.id,leaseToken:token},data:{leaseToken:null,leaseUntil:null,lastFailure:failureStatus===429?'HTTP_429':failureStatus===null?null:'HISTORICAL_ACQUISITION_FAILED',nextPollAt:new Date(+now+retryAfterMs)}});},
 };
}
