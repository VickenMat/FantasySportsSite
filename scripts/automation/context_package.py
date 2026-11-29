"""Minimum task context with immutable authority, provenance and no inference."""
from __future__ import annotations
import hashlib
from pathlib import Path
from engine import SafetyError,atomic_json,fingerprint,stamp,task_fingerprint

BOUNDARIES=('Ordinary code only within exact task/file/data grants. No new gameplay, scoring, methodology approximation, V10, contract automation, M7, migrations, backfills, provider permission, production deployment or unattended activation. Preserve all accepted sources, 56 V9 weights and approved D1–D6. Unknown evidence remains unknown. No credentials, purchases, top-ups, API billing fallback, force-push or destructive operations. The controller runs fixed tests, independent review and verified integration; a model cannot approve restricted actions or self-complete. Shared checkout/Git metadata and operational DB access are denied. Additional spending authorization is $0. Pause/stop and exact ownership controls remain authoritative.')

def source(tree,name,max_bytes=65536):
 p=tree/name
 if not p.exists():return None
 if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(tree.resolve()):raise SafetyError('Unsafe context source.')
 size=p.stat().st_size
 if size>max_bytes:
  with p.open('rb') as handle:digest=hashlib.file_digest(handle,'sha256').hexdigest()
  return {'path':name,'sha256':digest,'bytes':size,'content':None,'coverage':'Read exact relevant sections if needed; not embedded because size bound.'}
 body=p.read_text();return {'path':name,'sha256':hashlib.sha256(body.encode()).hexdigest(),'bytes':size,'content':body}

def prepare(engine,task,tree,phase,run_id,project_instructions,findings):
 # Full applicable AGENTS remain authoritative. Coordinator-level indexes have
 # already been inspected; specialists receive only relevant domain context.
 files=[];budget=128*1024
 for name in dict.fromkeys([*task['development']['writable_paths'],*(c['path'] for c in task['development']['checks'])]):
  item=source(tree,name)
  if item:
   if item['content'] is not None and item['bytes']<=budget:budget-=item['bytes']
   else:item['content']=None
   files.append(item)
 if task['milestone'].startswith('M6'):
  for name in ['docs/M6_APPROVED_METHODOLOGY.md','docs/M6_STARTER_RECONCILIATION_REPORT.md']:
   item=source(tree,name,max_bytes=24576)
   if item:files.append(item)
 role='independent_reviewer' if phase=='review' else task['assigned_role']
 value={'version':2,'task_id':task['id'],'taskFingerprint':task_fingerprint(task),'role':role,'phase':phase,'applicable_project_instructions':project_instructions,'authorization_boundaries':BOUNDARIES,'requirements':task['description'],'acceptance_criteria':task['acceptance_criteria'],'permitted_outputs':task['development']['writable_paths'],'read_only_dataset_manifest':task['development']['datasets'],'checks':task['development']['checks'],'previous_findings':findings or [],'relevant_sources':files,'scope_note':'The primary orchestrator inspected project-memory indexes. Do not bulk reload unrelated unchanged documents. Inspect original authoritative sources when a task-specific decision is not covered; omission never grants authority.'}
 if task.get('subtask'):
  parent=next((p for p in engine.queue()['tasks'] if p['id']==task['subtask']['parent_id']),None)
  if not parent:raise SafetyError('Inherited parent context unavailable.')
  value['inherited_parent_requirements']={'id':parent['id'],'description':parent['description'],'acceptance_criteria':parent['acceptance_criteria'],'fingerprint':task_fingerprint(parent)}
 key=fingerprint(value)
 record={'taskId':task['id'],'phase':phase,'runId':run_id,'contextFingerprint':key,'instructionBytes':sum(len(x['instructions'].encode()) for x in project_instructions),'taskBytes':len(task['description'].encode()),'sourceFiles':[{'path':x['path'],'sha256':x['sha256'],'bytes':x['bytes'],'embedded':x['content'] is not None} for x in files],'sourceBytes':sum(x['bytes'] for x in files if x['content'] is not None),'unchangedReviewReused':False,'createdAt':stamp()}
 atomic_json(engine.runtime/'context-packages'/(run_id+'.json'),record)
 return value,record
