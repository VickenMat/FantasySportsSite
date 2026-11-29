/** Presentation-only registry. Each adapter reads its own project's existing state. */
import type {Agent,State,Task} from './types';
import type {ProductSnapshot} from './product.types';
import {cleanTaskTitle,waitingReason} from './owner-language';

export type ProjectSummary={id:string;name:string;description:string;website:string|null;repository:string|null;status:string;currentMilestone:string|null;currentActivity:string;nextTask:string|null;verifiedProgress:string;requiresOwnerAction:boolean;blocker:string|null;authorization:string;tasks:Task[];agents:Agent[];instructions:{title:string;url:string}[]};
export interface ProjectAdapter{readonly id:string;readonly name:string;read(state:State,product:ProductSnapshot|null):ProjectSummary;}

export const fantasyEvolutionAdapter:ProjectAdapter={
 id:'fantasy-evolution',name:'Fantasy Evolution',
 read(state,product){
  const tasks=state.automation?.tasks??[],completed=tasks.filter(t=>t.status==='completed'),active=(state.agents??[]).filter(a=>a.managed===true&&a.active===true&&state.coverage?.processLivenessVerified===true),activeTask=tasks.find(t=>active.some(a=>a.taskId===t.id));
  const next=tasks.filter(t=>t.status==='ready'&&t.execution_kind==='writable_implementation'&&t.dependencies?.every(id=>tasks.some(d=>d.id===id&&d.status==='completed'))).sort((a,b)=>(a.priority??1000)-(b.priority??1000))[0];
  const ownerPause=state.workspace?.lifecycle?.ownerPause===true,approval=(state.approvals??[]).find(a=>a.status==='pending'&&!a.stale),standing=state.standingAuthorization;
  const blocked=tasks.find(t=>t.status==='blocked'&&t.blocker_classification&&!['MODEL_BUDGET_REQUIRES_SUPPORTED_RECOVERY','USAGE_LIMIT_REQUIRES_SUPPORTED_RECOVERY'].includes(t.blocker_classification));
  const local=state.localBudget?.available===0,provider=state.providerUsage?.retrievalStatus==='fresh'&&state.providerUsage.available===false;
  const blocker=ownerPause?'Development is paused by you.':approval?'An authorization decision is waiting in Inbox.':local?'The local launch window is full.':provider?'The provider reports no ordinary usage capacity.':blocked?waitingReason(blocked.blocker_classification):null;
  const status=ownerPause?'Paused by owner':active.length?'Working now':approval?'Needs authorization':local||provider?'Waiting for capacity':state.automation?.mode==='development_autonomous'?'Ready for scheduled work':'Waiting';
  return {id:'fantasy-evolution',name:'Fantasy Evolution',description:'Build and verify the Fantasy Evolution sports website.',website:'http://localhost:3000',repository:'https://github.com/VickenMat/FantasySportsSite',status,currentMilestone:activeTask?.milestone??next?.milestone??completed.at(-1)?.milestone??null,currentActivity:activeTask?cleanTaskTitle(activeTask.title):'No verified agent is working now',nextTask:next?cleanTaskTitle(next.title):null,verifiedProgress:`${completed.length} completed tasks recorded · ${tasks.length} total task records`,requiresOwnerAction:Boolean(approval)||state.automation?.mode==='emergency_stop',blocker,authorization:standing?.active?'Active':standing?.status==='approved'?'Approved; current source review required':standing?.status??'Unavailable',tasks,agents:active,instructions:[{title:'Project status',url:'https://github.com/VickenMat/FantasySportsSite/blob/main/PROJECT_STATUS.md'},{title:'Master roadmap',url:'https://github.com/VickenMat/FantasySportsSite/blob/main/docs/MASTER_ROADMAP.md'},{title:'Authorization policy',url:'https://github.com/VickenMat/FantasySportsSite/blob/main/docs/AUTHORIZATION_POLICY.md'}]};
 }
};

/** Additional independent projects register their own adapter; none are inferred. */
export const projectRegistry:readonly ProjectAdapter[]=[fantasyEvolutionAdapter];
export const projectSummaries=(state:State,product:ProductSnapshot|null)=>projectRegistry.map(adapter=>adapter.read(state,product));
