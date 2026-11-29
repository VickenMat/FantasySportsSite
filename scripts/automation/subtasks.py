"""Derived definitions in the existing canonical state, never specialist grants."""
from __future__ import annotations
import copy
import json
from engine import SafetyError,atomic_json,fingerprint,stamp,task_fingerprint,validate_queue,ALLOWED,ROLES

LIMITS={'maxDepth':1,'maxChildrenPerParent':4,'maxQueueTasks':128,'maxAttemptsPerFamily':3,'maxModelLaunchesPerFamily':12,'childRetryLimit':1}
SPEC_FIELDS={'title','description','assigned_role','expected_deliverable','acceptance_criteria','dependencies','actions','development','required'}

def family(engine,task):
 parent_id=task.get('subtask',{}).get('parent_id',task['id'])
 parent=next((t for t in engine.queue()['tasks'] if t['id']==parent_id),None)
 if not parent or parent.get('subtask'):raise SafetyError('Only one derived depth is authorized.')
 return parent

def envelope(parent):
 d=parent['development'];attempts=LIMITS['maxAttemptsPerFamily']
 return {'modelSeconds':attempts*(2*d['model_seconds']+2*min(d['model_seconds'],300)),'localSeconds':attempts*2*d['test_seconds'],'modelLaunches':LIMITS['maxModelLaunchesPerFamily']}

def children(engine,parent_id):return [t for t in engine.queue()['tasks'] if t.get('subtask',{}).get('parent_id')==parent_id]

def definition(task):
 value=copy.deepcopy(task);value['subtask'].pop('definition_fingerprint',None)
 for key in ('status','attempt_count','last_execution_time','associated_commit','blocker_classification'):value.pop(key,None)
 return fingerprint(value)

def validate_child(engine,parent,spec,created_at=None,authorization_fingerprint=None):
 from development import validate_development
 if not isinstance(spec,dict) or set(spec)!=SPEC_FIELDS:raise SafetyError('Exact bounded subtask specification fields required.')
 try:bounded=len(json.dumps(spec,ensure_ascii=False).encode())<=65536
 except (TypeError,ValueError):raise SafetyError('Subtask specification must be bounded JSON.') from None
 if not bounded or not isinstance(spec['actions'],list) or not spec['actions'] or not all(isinstance(x,str) for x in spec['actions']) or not isinstance(spec['acceptance_criteria'],list) or not 1<=len(spec['acceptance_criteria'])<=24 or not all(isinstance(x,str) and 1<=len(x)<=2000 for x in spec['acceptance_criteria']):raise SafetyError('Bounded explicit action and acceptance lists required.')
 if parent.get('subtask') or parent['execution_kind']!='writable_implementation':raise SafetyError('No recursive or ungranted parent scope.')
 # Reuse the original owner grant validation, including protected outputs.
 from development import DevEngine
 DevEngine(engine.owner_root).policy(parent,validate_data=False)
 state=engine.state();row={**parent,**state['tasks'].get(parent['id'],{})}
 if row['status'] not in {'ready','running','verification'}:raise SafetyError('Blocked or exhausted parent cannot spawn replacements.')
 inherited=parent['development'];d=validate_development(spec['development'])
 if set(spec['actions'])-set(parent['authorization_scope']['actions']) or set(spec['actions'])-ALLOWED:raise SafetyError('Subtask actions cannot expand parent authority.')
 if set(d['writable_paths'])-set(inherited['writable_paths']):raise SafetyError('Writable paths must be exact inherited entries.')
 if any(x not in inherited['datasets'] for x in d['datasets']):raise SafetyError('Dataset path/hash authority cannot expand.')
 if any(x not in inherited['checks'] for x in d['checks']):raise SafetyError('Check commands cannot expand.')
 if d['budget_kind']!=inherited['budget_kind'] or d['model_seconds']>inherited['model_seconds'] or d['test_seconds']>inherited['test_seconds'] or d['push'] and not inherited['push']:raise SafetyError('Resource/integration authority cannot expand.')
 if spec['assigned_role']!=parent['assigned_role'] or spec['assigned_role'] not in ROLES:raise SafetyError('Role inheritance cannot expand.')
 if type(spec['required']) is not bool:raise SafetyError('Required/optional must be explicit.')
 deps=spec['dependencies'];siblings=children(engine,parent['id']);allowed_deps=set(parent['dependencies'])|{t['id'] for t in siblings}
 if not isinstance(deps,list) or not set(parent['dependencies']).issubset(deps) or not set(deps).issubset(allowed_deps):raise SafetyError('Inherited dependencies cannot be bypassed.')
 normalized=copy.deepcopy(spec)
 for key in ['title','description','expected_deliverable']:
  if not isinstance(spec[key],str):raise SafetyError('Subtask text must be bounded strings.')
  normalized[key]=' '.join(spec[key].split())
 normalized['acceptance_criteria']=sorted(set(' '.join(x.split()) for x in spec['acceptance_criteria']))
 d=copy.deepcopy(d);d['writable_paths']=sorted(set(d['writable_paths']));d['datasets']=sorted(d['datasets'],key=fingerprint);d['checks']=sorted(d['checks'],key=fingerprint)
 normalized.update(actions=sorted(set(spec['actions'])),dependencies=sorted(set(deps)),development=d)
 semantic=fingerprint({'parent':task_fingerprint(parent),'spec':normalized})
 task_id='SUB-'+parent['id'][:42]+'-'+semantic[:16]
 task={'id':task_id,'title':normalized['title'],'description':normalized['description'],'milestone':parent['milestone'],'priority':parent['priority'],'dependencies':normalized['dependencies'],'assigned_role':spec['assigned_role'],'authorization_scope':{'actions':normalized['actions'],'target_fingerprint':None,'approval_id':None},'execution_kind':'writable_implementation','expected_deliverable':normalized['expected_deliverable'],'acceptance_criteria':normalized['acceptance_criteria'],'development':d,'status':'proposed','attempt_count':0,'last_execution_time':None,'associated_commit':None,'blocker_classification':None,'subtask':{'parent_id':parent['id'],'root_id':parent['id'],'depth':1,'required':spec['required'],'retry_limit':1,'semantic_fingerprint':semantic,'parent_fingerprint':task_fingerprint(parent),'created_at':created_at or stamp(),'provenance':'trusted_controller_monotonic_inheritance','authorization_fingerprint':authorization_fingerprint}}
 task['subtask']['definition_fingerprint']=definition(task)
 return task

def required_complete(engine,parent_id,state=None):
 state=state or engine.state()
 return all(state['tasks'].get(t['id'],t).get('status')=='completed' and state['tasks'].get(t['id'],{}).get('verification',{}).get('reviewer_distinct') for t in children(engine,parent_id) if t['subtask']['required'])

def assert_admission(engine,task,state=None):
 state=state or engine.state();p=family(engine,task);members=[p,*children(engine,p['id'])]
 total=sum(state['tasks'].get(t['id'],t).get('attempt_count',0) for t in members)
 if total>=LIMITS['maxAttemptsPerFamily']:raise SafetyError('Shared parent attempts exhausted; splitting cannot reset them.')
 if task.get('subtask') and state['tasks'].get(task['id'],task).get('attempt_count',0)>=1:raise SafetyError('Child retry envelope exhausted.')

def authorize_child(engine,task):
 from standing_activation import verify_subtasks
 verify_subtasks(engine)
 meta=task['subtask'];parent=family(engine,task)
 if meta.get('parent_fingerprint')!=task_fingerprint(parent) or meta.get('definition_fingerprint')!=definition(task):raise SafetyError('Derived definition or parent authority changed.')
 saved=engine.state().get('derived_tasks',{}).get(task['id'])
 if saved!=task:raise SafetyError('No exact canonical derived definition.')
 spec={key:task[key] for key in ['title','description','assigned_role','expected_deliverable','acceptance_criteria','dependencies','development']};spec.update(actions=task['authorization_scope']['actions'],required=meta['required'])
 rebuilt=validate_child(engine,parent,spec,meta['created_at'],meta.get('authorization_fingerprint'))
 if rebuilt['subtask']['definition_fingerprint']!=meta['definition_fingerprint']:raise SafetyError('Inheritance revalidation failed.')
 return task['development']

def create(engine,parent_id,spec):
 from standing_activation import owner
 owner()
 with engine.lock():return _create_locked(engine,parent_id,spec)

def _create_locked(engine,parent_id,spec,product_binding=None):
 from standing_activation import verify_subtasks,owner
 owner()
 grant=verify_subtasks(engine);state=engine.state();parent=next((t for t in engine.queue()['tasks'] if t['id']==parent_id),None)
 if not parent:raise SafetyError('Unknown parent.')
 task=validate_child(engine,parent,spec,authorization_fingerprint=grant['target_fingerprint']);existing=state.get('derived_tasks',{}).get(task['id'])
 if existing:
  if existing['subtask']['semantic_fingerprint']!=task['subtask']['semantic_fingerprint']:raise SafetyError('Deterministic identifier collision; no task replaced.')
  return {'task':existing,'deduplicated':True,'modelCalled':False}
 assert_admission(engine,parent,state)
 if len(children(engine,parent_id))>=LIMITS['maxChildrenPerParent'] or len(engine.queue()['tasks'])>=LIMITS['maxQueueTasks']:raise SafetyError('Lifetime derived count/queue ceiling reached.')
 if any(state['tasks'].get(t['id'],t).get('status') in {'failed','blocked','interrupted'} for t in children(engine,parent_id)):raise SafetyError('Failed child evidence requires review; no replacement task.')
 candidate=copy.deepcopy(engine.queue());candidate['tasks'].append(task);validate_queue(candidate)
 state.setdefault('family_local_baselines',{}).setdefault(parent_id,sum(state['tasks'].get(t['id'],t).get('attempt_count',0) for t in [parent,*children(engine,parent_id)])*2*parent['development']['test_seconds'])
 task['status']='ready';state.setdefault('derived_tasks',{})[task['id']]=task
 if product_binding is not None:state.setdefault('product_task_bindings',{})[task['id']]=product_binding
 state.setdefault('subtask_events',[]).extend([{'at':stamp(),'event':event,'taskId':task['id'],'parentId':parent_id,'authorizationFingerprint':grant['target_fingerprint']} for event in ('proposed','validated','ready')]);engine.save(state)
 engine.event('subtask_created',task_id=task['id'],parent_id=parent_id,definition_fingerprint=task['subtask']['definition_fingerprint'])
 return {'task':task,'deduplicated':False,'modelCalled':False}

def reserve_resources(engine,task,state,kind,run_id):
 p=family(engine,task)
 if not task.get('subtask') and not children(engine,p['id']):return
 caps=envelope(p);d=task['development'];model=kind!='testing';seconds=min(d['model_seconds'],300) if kind=='review' else d['model_seconds'] if model else d['test_seconds']
 records=state.setdefault('family_resource_reservations',{}).setdefault(p['id'],[])
 if any(x['runId']==run_id for x in records):raise SafetyError('Duplicate family resource reservation.')
 # Include already consumed parent/child history conservatively when splitting later.
 ids={p['id'],*(t['id'] for t in children(engine,p['id']))};recorded_ids={x['runId'] for x in records}
 prior=[h for key,row in state['tasks'].items() if key in ids for h in row.get('execution_history',[]) if h['run_id'] not in recorded_ids]
 prior_seconds=sum(min(p['development']['model_seconds'],300) if h['phase']=='review' else p['development']['model_seconds'] for h in prior)
 used_seconds=sum(x['seconds'] for x in records if x['model']==model)+(prior_seconds if model else state.get('family_local_baselines',{}).get(p['id'],0))
 used_launches=sum(x['model'] for x in records)+len(prior)
 if used_seconds+seconds>caps['modelSeconds' if model else 'localSeconds'] or model and used_launches>=caps['modelLaunches']:raise SafetyError('Shared parent resource envelope exhausted.')
 records.append({'at':stamp(),'runId':run_id,'taskId':task['id'],'kind':kind,'model':model,'seconds':seconds});engine.save(state)

def status(engine):
 state=engine.state();items=[]
 for t in engine.queue()['tasks']:
  if not t.get('subtask'):continue
  m=t['subtask'];row={**t,**state['tasks'].get(t['id'],{})};items.append({'id':t['id'],'parentId':m['parent_id'],'milestone':t['milestone'],'status':row['status'],'required':m['required'],'definitionFingerprint':m['definition_fingerprint'],'provenance':m['provenance'],'authorizationFingerprint':m.get('authorization_fingerprint'),'actions':t['authorization_scope']['actions'],'writablePaths':t['development']['writable_paths'],'datasets':t['development']['datasets'],'attemptCount':row['attempt_count'],'createdAt':m['created_at']})
 return {'items':items,'events':state.get('subtask_events',[])[-100:],'limits':LIMITS,'coverage':'canonical_task_queue_and_existing_state'}
