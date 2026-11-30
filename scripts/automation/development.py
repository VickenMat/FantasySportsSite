"""Bounded worktree specialist -> local checks -> independent review -> sole integration authority.

No database client, arbitrary shell, inferred product approval or credential copy.
Private checkpoints are durable before each phase. Models cannot reach Git's common
metadata or the owner queue; only this trusted controller can integrate and push.
"""
from __future__ import annotations
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import time
import uuid
from engine import (Engine,SafetyError,BusyError,authorize,atomic_json,read_json,task_fingerprint,
                    fingerprint,child_environment,now,stamp,parse_time,native_telemetry,
                    process_identity,owned_group_members,terminate_group,CHILD_WRAPPER,ID)

from development_activation import CONFIGURATION
BUDGETS=CONFIGURATION['budgets']
DAILY_MODELS=CONFIGURATION['daily_model_launch_limit']
ORDINARY_DEVELOPMENT_POLICY={
    'version':1,'maxDerivedTasks':24,'maxFiles':12,'maxModelSeconds':900,'maxTestSeconds':600,
    'role':'software_engineer','checks':['vitest_unit'],'datasets':[],
    'actions':['read_files','implement','run_tests','git_commit','git_push'],
    'pageFiles':['src/app/dashboard/page.tsx','src/app/leagues/page.tsx','src/app/leagues/[id]/page.tsx',
                 'src/app/leagues/[id]/players/page.tsx','src/app/leagues/[id]/matchups/page.tsx',
                 'src/app/leagues/[id]/standings/page.tsx','src/app/globals.css'],
    'readModelFiles':['src/server/dashboard.ts','src/server/player-browser.ts','src/server/current-player-evidence.ts'],
    'componentPrefix':'src/components/','testPrefix':'tests/unit/',
    'componentDeniedTerms':['auth','admin','delet','remov','purg','finance','salary','trade','waiver','scor','roster','draft',
                            'login','logout','signin','signup','session','permission','account','credential','password','token','access','security'],
    'additionalSpendingUsd':0,
}
# These paths never become model writable even if a queue claims otherwise.
PROTECTED=('data/','Datasets/','.git','.codex/','.automation/','prisma/','src/scoring/','src/server/score-ledger.ts','src/server/score-administration.ts','src/server/competition-scoring.ts','src/simulation/scoring.ts','src/workers/recalculate-score.ts',
           'docs/automation/','control-center/','scripts/automation/',
           'scripts/automation/engine.py','scripts/automation/orchestrator.py',
           'scripts/automation/writable_sandbox.py','scripts/automation/prepare_activation.py',
           'AGENTS.md','PROJECT_STATUS.md','docs/AUTHORIZATION_POLICY.md','docs/DECISION_LOG.md',
           'docs/M4_MASTER','docs/M6_MASTER','docs/M6_APPROVED','package.json','package-lock.json')

class UsageUnavailable(SafetyError): pass
class ModelBudgetExhausted(UsageUnavailable): pass
class Interrupted(SafetyError): pass


def safe_output(name):
    if not isinstance(name,str):raise SafetyError('Output path must be text.')
    p=Path(name)
    if any(part in {'AGENTS.md','AGENTS.override.md'} for part in p.parts):raise SafetyError('Project instruction files are protected.')
    if any(part.startswith('.agent-output') or part in {'.agent-review.json','.agent-review.diff'} for part in p.parts):raise SafetyError('Controller scratch/review artifacts are reserved.')
    normalized=name.replace('/[id]/','/route_id/')
    if not name or p.is_absolute() or any(x in {'..','.'} for x in p.parts) or '\\' in name or not re.fullmatch(r'[A-Za-z0-9_./-]+',normalized):raise SafetyError('Unsafe output path.')
    if any(name==x.rstrip('/') or name.startswith(x) for x in PROTECTED) or any(x.startswith('.env') or x in {'.ssh','.aws','.git','node_modules'} for x in p.parts):raise SafetyError('Protected output path.')
    if p.suffix not in {'.py','.ts','.tsx','.js','.mjs','.json','.md','.css','.txt'}:raise SafetyError('Only reviewed source/report formats may be integrated.')
    return name


def private_output(path):
    return os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb')


def scoped_bytes(tree,name):
    """Copy boundary: do not follow swapped file OR parent symlinks."""
    safe_output(name);parts=Path(name).parts;handles=[]
    try:
        directory=os.open(tree,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW);handles.append(directory)
        for part in parts[:-1]:
            directory=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=directory);handles.append(directory)
        descriptor=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory);handles.append(descriptor)
        before=os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode) or before.st_size>1024*1024:raise SafetyError('Recovery source must remain a bounded regular file.')
        content=b''
        while len(content)<=1024*1024:
            chunk=os.read(descriptor,min(65536,1024*1024+1-len(content)))
            if not chunk:break
            content+=chunk
        after=os.fstat(descriptor)
        if len(content)>1024*1024 or (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise SafetyError('Recovery source changed while copying.')
        return content
    except OSError as error:raise SafetyError('Recovery source path changed or became unsafe.') from error
    finally:
        for handle in reversed(handles):os.close(handle)


def validate_development(value):
    if not isinstance(value,dict) or set(value)!={'writable_paths','datasets','checks','budget_kind','model_seconds','test_seconds','push'}:raise SafetyError('Exact development profile required.')
    paths=value['writable_paths']
    if not isinstance(paths,list) or not 1<=len(paths)<=40 or not all(isinstance(p,str) for p in paths) or len(set(paths))!=len(paths):raise SafetyError('Bounded explicit output files required.')
    for p in paths:safe_output(p)
    if not isinstance(value['budget_kind'],str) or value['budget_kind'] not in BUDGETS or value['budget_kind']=='local':raise SafetyError('Invalid model budget kind.')
    for field,maximum in [('model_seconds',BUDGETS[value['budget_kind']]),('test_seconds',BUDGETS['local'])]:
        if type(value[field]) is not int or not 5<=value[field]<=maximum:raise SafetyError('Task execution budget exceeded.')
    if type(value['push']) is not bool:raise SafetyError('Explicit push policy required.')
    if not isinstance(value['datasets'],list) or len(value['datasets'])>80:raise SafetyError('Bounded read-only data grants required.')
    for d in value['datasets']:
        if not isinstance(d,dict) or set(d)!={'path','sha256'} or not isinstance(d.get('path'),str) or not isinstance(d.get('sha256'),str) or not re.fullmatch(r'data/[A-Za-z0-9_./-]+',d['path']) or '..' in Path(d['path']).parts or not re.fullmatch('[a-f0-9]{64}',d['sha256']):raise SafetyError('Exact read-only dataset fingerprint required.')
    if not isinstance(value['checks'],list) or not 1<=len(value['checks'])<=8:raise SafetyError('Task-specific checks required.')
    for c in value['checks']:
        if not isinstance(c,dict) or set(c)!={'kind','path'} or not isinstance(c.get('kind'),str) or c['kind'] not in {'python_unittest','python_script','node_test','vitest_unit'}:raise SafetyError('Unsupported local check; arbitrary shell is unavailable.')
        safe_output(c['path'])
        if c['kind']=='vitest_unit' and (not c['path'].startswith('tests/unit/') or not c['path'].endswith('.test.ts')):raise SafetyError('Vitest runner accepts unit tests only; database/browser tests have no agent credentials.')
    return value


def ordinary_project_path(name):
    safe_output(name)
    policy=ORDINARY_DEVELOPMENT_POLICY
    if name in policy['pageFiles'] or name in policy['readModelFiles']:return True
    if name.startswith(policy['testPrefix']) and name.endswith('.test.ts'):
        stem=name[len(policy['testPrefix']):].lower()
        return '/' not in stem and not any(term in stem for term in policy['componentDeniedTerms'])
    if name.startswith(policy['componentPrefix']) and name.endswith(('.tsx','.css')):
        stem=name[len(policy['componentPrefix']):].lower()
        return '/' not in stem and not any(term in stem for term in policy['componentDeniedTerms'])
    return False

def verify_project_new_files_absent(engine,task,force=False):
    """Keep owner-reviewed new paths absent until their first isolated checkout."""
    if not task.get('project_policy'):return
    row=engine.state().get('tasks',{}).get(task['id'],{})
    if row.get('worktree_path') and not force:return
    from product_intake import _approved_receipt,safe_path
    binding=task['project_policy']
    _,plan,receipt=_approved_receipt(engine,binding['request_id'],binding['plan_fingerprint'],binding['proposal_fingerprint'])
    if receipt.get('projectTaskFingerprints',{}).get(task['id'])!=task_fingerprint(task) or task['id'] not in receipt.get('taskIds',[]):raise SafetyError('Exact owner-reviewed project task receipt changed.')
    index=receipt['taskIds'].index(task['id'])
    phases=plan.get('phases',[])
    if index>=len(phases) or not isinstance(phases[index],dict):raise SafetyError('Exact owner-reviewed project phase missing.')
    new_files=phases[index].get('newFiles')
    if not isinstance(new_files,list) or len(new_files)>4 or not all(isinstance(name,str) and name.startswith('src/components/') and ordinary_project_path(name) and name in task['development']['writable_paths'] for name in new_files):raise SafetyError('Exact new component paths changed after admission.')
    for name in new_files:
        target=safe_path(engine,engine.owner_root/name)
        if target.exists() or target.is_symlink():raise SafetyError('Proposed new component appeared before its isolated checkout; refresh the exact review.')


def result_schema(task,phase):
    props={'task_id':{'type':'string','enum':[task['id']]},'summary':{'type':'string'},'requires_owner_decision':{'type':'boolean'}}
    if phase=='implementation':props['changed_files']={'type':'array','items':{'type':'string','enum':task['development']['writable_paths']}}
    else:props.update(verdict={'type':'string','enum':['accept','changes_requested','blocked']},findings={'type':'array','items':{'type':'string'}})
    return {'type':'object','additionalProperties':False,'properties':props,'required':list(props)}


def validate_result(result,task,phase):
    schema=result_schema(task,phase)
    if not isinstance(result,dict) or set(result)!=set(schema['required']) or result.get('task_id')!=task['id'] or not isinstance(result.get('summary'),str) or type(result.get('requires_owner_decision')) is not bool:raise SafetyError('Invalid specialist result.')
    if phase=='implementation':
        files=result.get('changed_files')
        if not isinstance(files,list) or not all(isinstance(x,str) and x in task['development']['writable_paths'] for x in files):raise SafetyError('Invalid claimed changes.')
    elif result.get('verdict') not in {'accept','changes_requested','blocked'} or not isinstance(result.get('findings'),list) or not all(isinstance(x,str) for x in result['findings']):raise SafetyError('Invalid independent verdict.')
    return result


def authorized_model_limit(engine):
    receipt=read_json(engine.runtime/'standing-activation.json',{})
    approval_id=receipt.get('approval_id')
    if isinstance(approval_id,str) and approval_id.startswith('DEV-PERSISTENT-'):
        from maintenance_activation import persistent,verify_armed
        if not persistent(approval_id):return DAILY_MODELS
        try:
            plan=verify_armed(engine,approval_id)
        except SafetyError:return DAILY_MODELS
        limit=plan['configuration'].get('daily_model_launch_limit')
        if limit in {16,64}:return limit
    return DAILY_MODELS

class DevEngine(Engine):
    def model_limit(self):return authorized_model_limit(self)
    def profile(self):
        return {'available':True,'maxTasks':2,'maxSpecialists':3,'execution':'serial specialist stages, isolated worktrees','budgets':BUDGETS,'dailyModelLaunchLimit':self.model_limit(),'automaticReview':True,'automaticIntegration':True}
    def activation_plan(self,approval_id='DEV-ACTIVATION-001'):
        from development_activation import development_activation_plan
        from maintenance_activation import persistent
        if approval_id in {'DEV-MAINTENANCE-001','DEV-USABILITY-001'} or persistent(approval_id):
            from maintenance_activation import plan
            return plan(self,approval_id=approval_id)
        if approval_id=='DEV-EXPANSION-001':
            from standing_activation import plan
            return plan(self)
        if approval_id!='DEV-ACTIVATION-001':raise SafetyError('Development proposal ID differs.')
        return development_activation_plan(self)
    def policy(self,task,validate_data=True):
        from product_intake import verify_task_binding
        if task.get('subtask') and task.get('project_policy'):raise SafetyError('Derived task may use only one reviewed grant mechanism.')
        verify_task_binding(self,task)
        denied,reason=authorize(task,self.approvals())
        if denied:raise SafetyError(reason)
        if task['execution_kind']!='writable_implementation' or not {'implement','run_tests'}.issubset(task['authorization_scope']['actions']):raise SafetyError('Explicit writable implementation/test scope required.')
        value=validate_development(task.get('development'))
        if task.get('subtask'):
            from subtasks import authorize_child
            authorize_child(self,task)
        elif task.get('project_policy'):
            binding=task['project_policy'];required={'policy_fingerprint','request_id','request_revision','plan_fingerprint','proposal_fingerprint'}
            if not isinstance(binding,dict) or set(binding)!=required or not all(isinstance(binding[k],str) and re.fullmatch(r'[a-f0-9]{64}',binding[k]) for k in ('policy_fingerprint','plan_fingerprint','proposal_fingerprint')) or type(binding['request_revision']) is not int or binding['request_revision']<1 or not isinstance(binding['request_id'],str) or not re.fullmatch(r'[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}',binding['request_id']):raise SafetyError('Exact product-policy task binding required.')
            from standing_activation import verify_armed
            current=verify_armed(self)
            if current['manifest']['policy'].get('ordinaryDevelopment')!=ORDINARY_DEVELOPMENT_POLICY or binding['policy_fingerprint']!=fingerprint(ORDINARY_DEVELOPMENT_POLICY):raise SafetyError('Current reviewed ordinary development policy required.')
            derived=self.state().get('derived_tasks',{})
            if task['id'] not in derived or task_fingerprint(derived[task['id']])!=task_fingerprint(task) or sum(bool(x.get('project_policy')) for x in derived.values())>ORDINARY_DEVELOPMENT_POLICY['maxDerivedTasks']:raise SafetyError('Unchanged bounded private project task required.')
            record=self.state().get('product_task_bindings',{}).get(task['id'])
            if record!={'requestId':binding['request_id'],'requestRevision':binding['request_revision'],'planFingerprint':binding['plan_fingerprint'],'proposalFingerprint':binding['proposal_fingerprint']}:raise SafetyError('Exact recorded product consent binding required.')
            if task['assigned_role']!=ORDINARY_DEVELOPMENT_POLICY['role'] or task['status']!='ready' or task['execution_kind']!='writable_implementation' or task['authorization_scope']!={'actions':ORDINARY_DEVELOPMENT_POLICY['actions'],'target_fingerprint':None,'approval_id':None}:raise SafetyError('Ordinary task exceeds reviewed role or action scope.')
            if value['budget_kind']!='implementation' or value['model_seconds']>ORDINARY_DEVELOPMENT_POLICY['maxModelSeconds'] or value['test_seconds']>ORDINARY_DEVELOPMENT_POLICY['maxTestSeconds'] or not value['push'] or value['datasets'] or len(value['writable_paths'])>ORDINARY_DEVELOPMENT_POLICY['maxFiles'] or not all(ordinary_project_path(p) for p in value['writable_paths']) or not all(c['kind'] in ORDINARY_DEVELOPMENT_POLICY['checks'] and ordinary_project_path(c['path']) and c['path'] in value['writable_paths'] for c in value['checks']):raise SafetyError('Ordinary task exceeds reviewed files, checks or resource limits.')
            verify_project_new_files_absent(self,task)
        grant=read_json(self.owner_root/'docs/automation/DEVELOPMENT_TASKS.json')
        if not task.get('subtask') and not task.get('project_policy') and (grant.get('version')!=1 or grant.get('tasks',{}).get(task['id'])!={'task_fingerprint':task_fingerprint(task),'development':value}):raise SafetyError('Task lacks unchanged exact owner-maintained development grant.')
        for item in value['datasets'] if validate_data else []:
            source=self.owner_root/item['path']
            if not source.is_file() or source.is_symlink() or not source.resolve().is_relative_to(self.owner_root/'data') or hashlib.file_digest(source.open('rb'),'sha256').hexdigest()!=item['sha256']:raise SafetyError('Dataset grant missing or changed.')
        return value
    def guard(self,task=None):
        control=self.control();mode=control.get('mode')
        lifecycle=read_json(self.runtime/'workspace/lifecycle.json',{})
        if lifecycle.get('ownerPause') or lifecycle.get('drain'):
            row=self.state().get('tasks',{}).get(task['id'],{}) if task else {}
            draining=bool(task and row.get('status')=='running' and row.get('development_workflow') and lifecycle.get('drain') and lifecycle.get('deadline') and parse_time(lifecycle['deadline'])>now() and control.get('mode')=='paused' and lifecycle.get('previousMode') in {'assisted','development_autonomous'})
            if not draining:raise Interrupted('Owner workspace pause/travel/drain prevents new work or reached its checkpoint deadline.')
            mode=lifecycle['previousMode']
        queue_mode=self.queue().get('mode','assisted')
        if mode in {'paused','emergency_stop','approval_required','manual'} or queue_mode in {'paused','emergency_stop','approval_required','manual'}:raise Interrupted('Persistent owner control prevents further phases.')
        if queue_mode not in {'assisted','development_autonomous'}:raise SafetyError('Queue mode is not authorized for development.')
        if mode=='development_autonomous':
            from authorization_persistence import pending as authorization_pending
            if authorization_pending(self).get('push_pending'):raise SafetyError('Authorization publication is pending; no autonomous development claim or integration.')
            if (self.runtime/'standing-activation.json').exists():
                from standing_activation import verify_armed
            else:
                from development_activation import verify_armed
            verify_armed(self)
            if task:
                from standing_duration import assert_task_binding
                assert_task_binding(self,task,self.state())
        elif mode!='assisted' or queue_mode not in {'assisted','development_autonomous'}:raise SafetyError('Only explicit assisted or armed development execution is permitted.')
        if task:
            current=next((x for x in self.queue()['tasks'] if x['id']==task['id']),None)
            if not current or task_fingerprint(current)!=task_fingerprint(task):raise SafetyError('Task definition changed during execution.')
            self.policy(current,validate_data=False)
    def reserve_model(self,state):
        recent=[s for s in state['executions'] if parse_time(s)>now()-dt.timedelta(days=1)]
        if len(recent)>=self.model_limit():raise ModelBudgetExhausted('Rolling model-launch ceiling reached; no reset or inference polling.')
        state['executions']=state['executions']+[stamp()];self.save(state)
    def worktree_create(self,task,row):
        verify_project_new_files_absent(self,task,force=True)
        # A real linked Git worktree; models are denied its .git file/common dir.
        branch=f"automation/dev-{task['id']}-{task_fingerprint(task)[:10]}-{row['attempt_count']}"
        destination=self.runtime/'worktrees'/branch.split('/')[-1]
        if destination.exists():raise SafetyError('Stale worktree preserved; explicit checkpoint recovery required.')
        tracked=self.git('ls-tree','-r','--name-only','HEAD').decode().splitlines()
        if any((p.startswith('.codex/') and not(p.startswith('.codex/agents/') and p.endswith('.toml'))) or p.startswith('.agents/') or p in {'.mcp.json','mcp.json'} for p in tracked):raise SafetyError('Unreviewed project agent/hook/MCP configuration cannot enter execution.')
        if any(p.startswith(('data/','Datasets/','.automation/')) or any(x=='.env' or x.startswith('.env.') and x!='.env.example' for x in Path(p).parts) for p in tracked):raise SafetyError('Tracked sensitive inputs cannot enter agent checkout.')
        links=self.git('ls-tree','-r','HEAD').decode().splitlines()
        if any(line.startswith(('120000','160000')) for line in links):raise SafetyError('Symlinks/submodules require separate review.')
        destination.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        self.git('worktree','add','-b',branch,str(destination),'HEAD')
        (destination/'.agent-output').mkdir(mode=0o700)
        for name in task['development']['writable_paths']:(destination/name).parent.mkdir(parents=True,exist_ok=True)
        row.update(worktree_path=str(destination),branch=branch,base_commit=self.git('rev-parse','HEAD').decode().strip());return destination
    def changes(self,task,tree):
        # Include all untracked files; ignore only controller scratch and Python cache.
        status=self.git('status','--porcelain=v1','-z','--untracked-files=all',cwd=tree)
        names=[]
        parts=status.decode().split('\0');i=0
        while i<len(parts):
            item=parts[i];i+=1
            if not item:continue
            code,name=item[:2],item[3:]
            if 'R' in code or 'C' in code:raise SafetyError('Rename/copy integration requires explicit follow-up.')
            if name.startswith('.agent-output/') or name in {'.agent-review.json','.agent-review.diff'} or '__pycache__' in Path(name).parts:continue
            safe_output(name)
            if name not in task['development']['writable_paths']:raise SafetyError('Change outside exact output grant.')
            p=tree/name
            if p.is_symlink() or not p.is_file() or p.stat().st_size>1024*1024:raise SafetyError('Missing, oversized or unsafe generated source.')
            if any(parent.is_symlink() for parent in p.parents if parent!=tree):raise SafetyError('Output parent cannot be a symlink.')
            names.append(name)
        if not names:raise SafetyError('No implementation change to verify.')
        if sum((tree/p).stat().st_size for p in names)>4*1024*1024:raise SafetyError('Integration output budget exceeded.')
        return sorted(names)
    def project_instructions(self,tree,task):
        directories={tree}
        for name in task['development']['writable_paths']:
            parent=(tree/name).parent
            while parent!=tree:directories.add(parent);parent=parent.parent
        result=[];total=0
        for directory in sorted(directories,key=lambda p:(len(p.parts),str(p))):
            selected=directory/'AGENTS.override.md'
            if not selected.exists():selected=directory/'AGENTS.md'
            if not selected.exists():continue
            if selected.is_symlink() or not selected.is_file():raise SafetyError('Unsafe project instructions.')
            total+=selected.stat().st_size
            if total>256*1024:raise SafetyError('Project instruction budget exceeded.')
            result.append({'path':str(selected.relative_to(tree)),'instructions':selected.read_text()})
        return result
    def quota_check(self):
        # Reuse documented metadata-only RPC collector; never start a model turn.
        previous=read_json(self.runtime/'development-quota.json',{})
        if previous.get('retry_after') and parse_time(previous['retry_after'])>now():raise UsageUnavailable('Bounded subscription recovery backoff remains active.')
        code="import {probeSubscription} from './control-center/telemetry.ts'; console.log(JSON.stringify(await probeSubscription()));"
        result=subprocess.run(['/opt/homebrew/bin/node','--input-type=module','-e',code],cwd=self.owner_root,env=child_environment(),capture_output=True,text=True,timeout=12)
        try:quota=json.loads(result.stdout)
        except ValueError:quota={}
        previous=read_json(self.runtime/'development-quota.json',{})
        if not quota.get('available') or quota.get('authenticationMethod')!='chatgpt':
            failures=min(previous.get('failures',0)+1,3)
            atomic_json(self.runtime/'development-quota.json',{'available':False,'failures':failures,'retry_after':stamp(now()+dt.timedelta(seconds=60*2**failures))})
            raise UsageUnavailable('Subscription availability unavailable; bounded metadata recovery required.')
        blocked=[w for w in [quota.get('primary'),quota.get('secondary')] if w and w.get('usedPercent',0)>=100]
        resets=[w['resetAt'] for w in blocked if w.get('resetAt') and parse_time(w['resetAt'])>now()]
        quota_state={'available':True,'failures':0,'checked_at':stamp(),'blocked':bool(blocked),'windows':[{k:w.get(k) for k in ['usedPercent','windowMinutes','resetAt']} for w in blocked]}
        if blocked:quota_state['retry_after']=min(resets,key=parse_time) if resets else stamp(now()+dt.timedelta(minutes=2))
        atomic_json(self.runtime/'development-quota.json',quota_state)
        if blocked:raise UsageUnavailable('Supported subscription window exhausted.')
    def model(self,task,tree,phase,run_id,timeout,findings=None):
        from writable_sandbox import sandbox_probe
        self.quota_check()
        directory=self.runtime/'runs'/run_id;directory.mkdir(parents=True,mode=0o700)
        binary=Path('/opt/homebrew/bin/codex');env=child_environment()
        auth=subprocess.run([str(binary),'login','status'],env=env,capture_output=True,text=True,timeout=10)
        if auth.returncode or 'chatgpt' not in (auth.stdout+auth.stderr).lower():raise UsageUnavailable('Existing ChatGPT authentication unavailable; no paid fallback.')
        datasets=[self.owner_root/d['path'] for d in task['development']['datasets']]
        if (self.owner_root/'node_modules').is_dir():datasets.append(self.owner_root/'node_modules')
        permissions=sandbox_probe(binary,self.owner_root,tree,[*task['development']['writable_paths'],'.agent-output'],datasets,directory,env,review=phase=='review')
        context=subprocess.run([str(binary),'-C',str(tree),*permissions['flags'],'-c','project_doc_max_bytes=0','-c','skills.include_instructions=false','-c','features.apps=false','-c','features.plugins=false','debug','prompt-input','No-inference instruction preparation probe.'],env={**env,'CODEX_HOME':str(directory/'probe-codex-home')},capture_output=True,timeout=20)
        atomic_json(directory/'context-probe.json',{'passed':context.returncode==0,'modelCalled':False,'projectDocMaxBytes':0,'explicitProjectInstructions':True,'promptBytes':len(context.stdout)})
        if context.returncode:raise SafetyError('No-inference context preparation failed; keep command permissions unchanged.')
        schema=directory/'output-schema.json';atomic_json(schema,result_schema(task,phase));last=directory/'last-message.json'
        flags=permissions['flags']
        command=[str(binary),'-a','never','exec','--ignore-user-config','--json','--color','never',*flags,'-c','project_doc_max_bytes=0','-c','skills.include_instructions=false','-c','features.apps=false','-c','features.plugins=false','-c','web_search="disabled"','-c','features.multi_agent=false','-c','features.multi_agent_v2=false','-C',str(tree),'--output-schema',str(schema),'-o',str(last),'-']
        role='independent_reviewer' if phase=='review' else task['assigned_role']
        from context_package import prepare as prepare_context
        package,context_record=prepare_context(self,task,tree,phase,run_id,self.project_instructions(tree,task),findings)
        prompt={'task_context_package':package,'context_fingerprint':context_record['contextFingerprint'],'read_only_datasets':[str(x) for x in datasets if x.name!='node_modules'],'instructions':('Review the trusted .agent-review.diff/files and .agent-review.json local check receipt independently. Check previous review findings against the current revision; distinguish resolved findings from new supported issues and report contradictory requirements rather than alternately demanding incompatible changes. Do not modify files. Accept only supported ordinary code correctness; flag product decisions as requires_owner_decision. Never authorize a milestone or restricted action.' if phase=='review' else 'Implement only the exact authorized files. Read relevant installed guides if Next code. Do not run git, network, databases, package installation, credentials, migrations, backfills or scheduling. Tests run separately by the controller; implement meaningful tests required by the task. Do not broaden scope. Preserve unknown evidence. Return exact structured result.')}
        out=directory/'events.jsonl';err=directory/'stderr.log';started=time.monotonic()
        failure=None
        try:
            with private_output(out) as stdout,private_output(err) as stderr:
                self.run_process(command,tree,env,json.dumps(prompt).encode(),stdout,stderr,timeout,task,run_id,phase)
        except Interrupted:raise
        except SafetyError as error:failure=error
        data=native_telemetry(out)
        raw=(out.read_text(errors='replace')+err.read_text(errors='replace')).lower()
        if any(s in raw for s in ['usage_limit_reached','usage_limit_exceeded','rate_limit_exceeded','hit your usage limit']):raise UsageUnavailable('Codex reported exhausted allowance.')
        if failure:raise failure
        if not data['turn_completed'] or not data['session_id'] or not last.is_file() or last.stat().st_size>128*1024:raise SafetyError('No bounded completed structured specialist result.')
        return validate_result(read_json(last),task,'implementation' if phase=='implementation' else 'review')
    def run_process(self,command,tree,env,body,stdout,stderr,timeout,task,run_id,phase):
        self.guard(task)
        with self.lock('control',True):
            self.guard(task)
            process=subprocess.Popen([sys.executable,'-c','import os;os.umask(0o077);'+CHILD_WRAPPER,*command],stdin=subprocess.PIPE,stdout=stdout,stderr=stderr,cwd=tree,env=env,start_new_session=True)
            identity=process_identity(process.pid)
            if not identity:
                process.stdin.close();process.wait(timeout=3);raise SafetyError('Cannot verify subprocess ownership.')
            atomic_json(self.run_path,{'task_id':task['id'],'run_id':run_id,'controller':process_identity(os.getpid()),'child':identity,'phase':phase,'worktree_path':str(tree),'started_at':stamp()})
        started=time.monotonic()
        try:
            process.stdin.write(b'G'+body);process.stdin.close()
            while process.poll() is None:
                self.guard(task)
                if shutil.disk_usage(self.runtime).free<512*1024*1024:raise SafetyError('Local checkpoint disk reserve exhausted; preserve work.')
                if time.monotonic()-started>timeout:raise SafetyError('Task phase deadline exceeded; preserve checkpoint.')
                if stdout.tell()+stderr.tell()>8*1024*1024:raise SafetyError('Phase log size exceeded.')
                time.sleep(.5)
            if process.returncode:raise SafetyError('Bounded local process failed.')
        finally:
            terminate_group(identity)
            if process.poll() is None:process.wait(timeout=3)
            if not owned_group_members(identity):self.run_path.unlink(missing_ok=True)
    def prepare_vitest_token(self,tree):
        # Only a fresh isolated worktree-local test token, never an owner token.
        handles=[]
        try:
            parent=os.open(tree,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW);handles.append(parent)
            for name in ['node_modules','.vitest']:
                try:os.mkdir(name,0o700,dir_fd=parent)
                except FileExistsError:pass
                parent=os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=parent);handles.append(parent)
            name='.vitest-secret-token'
            try:fd=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=parent)
            except FileExistsError:
                info=os.stat(name,dir_fd=parent,follow_symlinks=False)
                if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_size>4096:raise SafetyError('Unsafe worktree-local test token.')
            else:
                with os.fdopen(fd,'w') as token:token.write(str(uuid.uuid4())+'\n')
        except OSError as error:raise SafetyError('Cannot prepare isolated Vitest runtime.') from error
        finally:
            for handle in reversed(handles):os.close(handle)
    def checks(self,task,tree,row,state):
        from writable_sandbox import permission_flags,node_libraries
        profile=task['development']
        self.prepare_generated_client(task,tree)
        if any(c['kind']=='vitest_unit' for c in profile['checks']):self.prepare_vitest_token(tree)
        run_id=uuid.uuid4().hex;directory=self.runtime/'runs'/run_id;directory.mkdir(mode=0o700,parents=True)
        datasets=[self.owner_root/d['path'] for d in profile['datasets']]
        if (self.owner_root/'node_modules').is_dir():datasets.append(self.owner_root/'node_modules')
        flags=permission_flags(self.owner_root,tree,['.agent-output'],datasets)
        env={**child_environment(),'PYTHONDONTWRITEBYTECODE':'1'}
        results=[]
        deadline=time.monotonic()+profile['test_seconds']
        for index,check in enumerate(profile['checks']):
            self.guard(task)
            path=tree/check['path']
            if path.is_symlink() or not path.is_file():raise SafetyError('Local check target missing or unsafe.')
            if check['kind']=='python_unittest':args=[str(Path(sys.executable).resolve()),'-B','-I','-m','unittest','discover','-s',str(path.parent),'-p',path.name]
            elif check['kind']=='python_script':args=[str(Path(sys.executable).resolve()),'-B','-I',str(path)]
            elif check['kind']=='node_test':args=['/opt/homebrew/bin/node','--test','--test-reporter=tap',str(path)]
            else:args=['/opt/homebrew/bin/node',str(self.owner_root/'node_modules/vitest/vitest.mjs'),'run',check['path'],'--config',str(tree/'vitest.config.mts'),'--configLoader','runner','--pool','forks','--no-cache','--no-fs-module-cache','--no-file-parallelism','--attachmentsDir',str(tree/'.agent-output/vitest-attachments')]
            if check['kind'] in {'node_test','vitest_unit'}:
                node=Path('/opt/homebrew/bin/node').resolve();args[0]=str(node)
                directories=sorted({str(Path(p).resolve().parent) for p in node_libraries(str(node),node.stat().st_mtime_ns)})
                wrapper="import os,sys;os.environ['DYLD_LIBRARY_PATH']=sys.argv[1];os.environ['OPENSSL_CONF']='/dev/null';os.execv(sys.argv[2],sys.argv[2:])"
                args=[str(Path(sys.executable).resolve()),'-c',wrapper,':'.join(directories),*args]
            # Resolve :tmpdir=deny using the normal system temp location; only
            # after sandbox entry point application temp I/O at allowed scratch.
            bootstrap="import os,sys;os.environ['TMPDIR']=sys.argv[1];os.execv(sys.argv[2],sys.argv[2:])"
            args=[str(Path(sys.executable).resolve()),'-c',bootstrap,str(tree/'.agent-output'),*args]
            command=['/opt/homebrew/bin/codex','sandbox','-P','automation-worktree','-C',str(tree),*flags,'--',*args]
            remaining=deadline-time.monotonic()
            if remaining<=0:raise SafetyError('Total local-check budget exhausted.')
            check_started=time.monotonic()
            try:
                with private_output(directory/f'check-{index}.out') as out,private_output(directory/f'check-{index}.err') as err:
                    self.run_process(command,tree,env,b'',out,err,remaining,task,run_id,'testing')
            except SafetyError as error:
                evidence=''.join((directory/f'check-{index}{suffix}').read_text(errors='replace') for suffix in ('.out','.err') if (directory/f'check-{index}{suffix}').exists())
                if 'generated/prisma' in evidence and ('Cannot find module' in evidence or 'Failed to resolve import' in evidence):
                    raise SafetyError(f'MISSING_DEPENDENCY: Generated Prisma client absent for {check["path"]}.') from error
                if 'AssertionError' in evidence or re.search(r'(?:Tests|Test Files)\s+\d+ failed',evidence) or 'FAIL  ' in evidence:
                    raise SafetyError(f'TEST_ASSERTION_FAILURE: Local acceptance check failed: {check["path"]}.') from error
                raise SafetyError(f'TEMPORARY_PROCESS_FAILURE: Local check exited without accepted test evidence: {check["path"]}.') from error
            reported=None
            if check['kind']!='python_script':
                text=(directory/f'check-{index}.out').read_text(errors='replace')+(directory/f'check-{index}.err').read_text(errors='replace')
                text=re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]','',text)
                pattern={'python_unittest':r'Ran (\d+) tests?','node_test':r'# tests (\d+)','vitest_unit':r'Tests\s+(\d+) passed'}[check['kind']]
                match=re.search(pattern,text)
                if not match or int(match.group(1))<1:raise SafetyError('Unit check did not report a positive test count.')
                reported=int(match.group(1))
            results.append({'testsPassed':reported,'elapsedSeconds':time.monotonic()-check_started,'kind':check['kind'],'path':check['path'],'exitCode':0,'stdoutSha256':hashlib.sha256((directory/f'check-{index}.out').read_bytes()).hexdigest(),'stderrSha256':hashlib.sha256((directory/f'check-{index}.err').read_bytes()).hexdigest()})
        return results
    def prepare_generated_client(self,task,tree):
        if not any(c['kind']=='vitest_unit' for c in task['development']['checks']):return
        self.guard(task)
        generated=tree/'src/generated/prisma/client.ts'
        if generated.is_file() and not generated.is_symlink():return
        config=tree/'prisma7.config.ts';cli=self.owner_root/'node_modules/prisma/build/index.js'
        if config.is_symlink() or not config.is_file() or cli.is_symlink() or not cli.is_file():raise SafetyError('MISSING_DEPENDENCY: Prisma generator or configuration unavailable.')
        before=self.git('status','--porcelain',cwd=tree)
        try:
            result=subprocess.run(['/opt/homebrew/bin/node',str(cli),'generate','--config',str(config)],cwd=tree,env={**os.environ,'DATABASE_URL':'postgresql://localhost/unused_generation_only'},capture_output=True,timeout=120,check=False)
        except (OSError,subprocess.TimeoutExpired) as error:
            raise SafetyError('MISSING_DEPENDENCY: Prisma generation could not start or timed out.') from error
        if result.returncode or not generated.is_file() or generated.is_symlink():raise SafetyError('MISSING_DEPENDENCY: Prisma client generation failed; verify the installed package and generator configuration.')
        if self.git('status','--porcelain',cwd=tree)!=before:raise SafetyError('Generated dependency changed tracked worktree files.')
    def phase(self,task,row,state,tree,phase,executor=None,findings=None):
        self.guard(task);self.policy(task)
        if shutil.disk_usage(self.runtime).free<512*1024*1024:raise SafetyError('Insufficient local checkpoint disk space.')
        run_id=uuid.uuid4().hex;row.update(status='running',phase=phase,run_id=run_id,phase_started_at=stamp());self.save(state);self.event('development_phase_started',task_id=task['id'],run_id=run_id,phase=phase)
        from subtasks import reserve_resources
        reserve_resources(self,task,state,phase,run_id)
        self.reserve_model(state);started=time.monotonic()
        try:return validate_result((executor or self.model)(task,tree,phase,run_id,min(task['development']['model_seconds'],BUDGETS['review']) if phase=='review' else task['development']['model_seconds'],findings),task,'implementation' if phase=='implementation' else 'review')
        finally:
            telemetry=native_telemetry(self.runtime/'runs'/run_id/'events.jsonl')
            entry={'run_id':run_id,'phase':phase,'role':'independent_reviewer' if phase=='review' else task['assigned_role'],'session_id':telemetry['session_id'],'usage':telemetry['usage'],'elapsed_seconds':time.monotonic()-started,'native_turn_completed':telemetry['turn_completed'],'native_log_truncated':telemetry['log_truncated']}
            row.setdefault('execution_history',[]).append(entry);row.update(session_id=telemetry['session_id'],usage=telemetry['usage'],elapsed_seconds=entry['elapsed_seconds']);self.save(state)
    def integrate(self,task,tree,row,state,context):
        self.guard(task);names=self.changes(task,tree)
        actual=fingerprint({n:hashlib.sha256((tree/n).read_bytes()).hexdigest() for n in names})
        if row.get('verification',{}).get('output_fingerprint')!=actual:raise SafetyError('Reviewed output changed before integration.')
        if self.repository_context()!=context or self.git('status','--porcelain').strip():raise SafetyError('Primary checkout changed or dirty; preserve branch for conflict review.')
        # Tests/reviewer cannot update the index/common Git dir; trusted controller does.
        self.git('add','--',*names,cwd=tree);self.git('diff','--cached','--check',cwd=tree)
        staged=self.git('diff','--cached','--name-only',cwd=tree).decode().splitlines()
        if set(staged)!=set(names):raise SafetyError('Staged scope differs from verified output files.')
        self.git('-c','commit.gpgsign=false','-c','user.name=Fantasy Evolution Automation','-c','user.email=automation@fantasyevolution.invalid','commit','-m',f"feat(automation-task): {task['id']} verified implementation",cwd=tree)
        commit=self.git('rev-parse','HEAD',cwd=tree).decode().strip();row.update(phase='integrating',integration_commit=commit);self.save(state)
        self.guard(task)
        if self.git('rev-parse','HEAD').decode().strip()!=row['base_commit'] or self.git('status','--porcelain').strip():raise SafetyError('Integration conflict: main no longer at exact clean base.')
        self.git('merge','--ff-only','--no-edit',row['branch'])
        row.update(associated_commit=commit,integration_complete=True,push_pending=task['development']['push']);self.save(state)
        if task['development']['push']:self.push_verified(row,state)
        return commit
    def push_verified(self,row,state):
        task_id=next((k for k,v in state.get('tasks',{}).items() if v is row),None)
        task=next((t for t in self.queue()['tasks'] if t['id']==task_id),None)
        self.guard(task)
        branch=self.git('branch','--show-current').decode().strip();remote=self.git('remote','get-url','origin').decode().strip()
        if branch!='main' or remote not in {'https://github.com/VickenMat/FantasySportsSite.git','git@github.com:VickenMat/FantasySportsSite.git'}:raise SafetyError('Push only to configured authorized main/upstream; no alternate remotes.')
        commit=row.get('integration_commit') or row.get('associated_commit')
        if not isinstance(commit,str) or not re.fullmatch(r'[0-9a-f]{40}',commit) or not row.get('integration_complete') or self.git('rev-parse','HEAD').decode().strip()!=commit:raise SafetyError('Exact verified integrated commit required for publication.')
        for attempt in range(3):
            self.guard(task)
            try:self.git('-c','credential.helper=osxkeychain','push','origin',commit+':refs/heads/main');break
            except SafetyError:
                if attempt==2:raise
                time.sleep(2**attempt)
        row['push_pending']=False;self.save(state)
    def pause_for_limit(self,local):
        with self.lock('control',True):
            control=self.control()
            if control.get('mode') in {'emergency_stop','approval_required'} or (control.get('mode')=='paused' and control.get('reason') not in {'MODEL_LAUNCH_BUDGET','CODEX_USAGE_LIMIT'}):return
            resume=control.get('resume_mode') or ('development_autonomous' if control.get('mode')=='development_autonomous' else 'assisted')
            atomic_json(self.control_path,{'version':1,'mode':'paused','reason':'MODEL_LAUNCH_BUDGET' if local else 'CODEX_USAGE_LIMIT','resume_mode':resume,'updated_at':stamp()})
    def maybe_resume_managed_pause(self,state):
        lifecycle=read_json(self.runtime/'workspace/lifecycle.json',{})
        if lifecycle.get('ownerPause') or lifecycle.get('drain'):return False
        control=self.control()
        if control.get('mode')!='paused':return True
        if control.get('reason') not in {'MODEL_LAUNCH_BUDGET','CODEX_USAGE_LIMIT'} or control.get('resume_mode') not in {'assisted','development_autonomous'}:return False
        if self.queue().get('mode','assisted') not in {'assisted','development_autonomous'}:return False
        recent=[s for s in state['executions'] if parse_time(s)>now()-dt.timedelta(days=1)]
        if len(recent)>=self.model_limit():return False
        try:
            self.quota_check()
            if control['resume_mode']=='development_autonomous':
                if (self.runtime/'standing-activation.json').exists():
                    from standing_activation import verify_armed
                else:
                    from development_activation import verify_armed
                verify_armed(self)
        except (SafetyError,OSError,subprocess.SubprocessError):return False
        with self.lock('control',True):
            if self.control()!=control:return False
            atomic_json(self.control_path,{'version':1,'mode':control['resume_mode'],'reason':'SUPPORTED_AVAILABILITY_RECOVERY','updated_at':stamp()})
        self.event('development_usage_recovered',status='ready');return True
    def recover_usage(self,state):
        affected=[(key,row) for key,row in state['tasks'].items() if row.get('blocker_classification') in {'USAGE_LIMIT_REQUIRES_SUPPORTED_RECOVERY','MODEL_BUDGET_REQUIRES_SUPPORTED_RECOVERY'} and row.get('attempt_count',0)<3]
        if not affected:return
        if len([s for s in state['executions'] if parse_time(s)>now()-dt.timedelta(days=1)])>=self.model_limit():raise ModelBudgetExhausted('Rolling local ceiling remains exhausted.')
        self.quota_check()
        for key,row in affected:
            task=next((x for x in self.queue()['tasks'] if x['id']==key),None)
            if not task or row.get('definition_fingerprint')!=task_fingerprint(task):continue
            self.policy(task);tree=Path(row['worktree_path']) if row.get('worktree_path') else None
            modified=False
            if tree and tree.is_dir():
                try:self.changes(task,tree);modified=True
                except SafetyError:
                    # A clean pre-model checkpoint may be retried fresh; a scope
                    # violation must stay blocked for exact human inspection.
                    if self.git('status','--porcelain',cwd=tree).strip():continue
            row.update(status='ready',resume_checkpoint=modified,blocker_classification=None)
        self.save(state)
    def retry_pending_pushes(self,state,max_tasks):
        recovered=[]
        for key,row in state['tasks'].items():
            if len(recovered)>=max_tasks:break
            if not(row.get('integration_complete') and row.get('push_pending')):continue
            task=next((x for x in self.queue()['tasks'] if x['id']==key),None)
            if not task or row.get('definition_fingerprint')!=task_fingerprint(task):continue
            self.guard(task)
            if self.git('rev-parse','HEAD').decode().strip()!=row.get('integration_commit') or self.git('status','--porcelain').strip():continue
            try:self.push_verified(row,state)
            except SafetyError:continue
            gated=key in {'M61-INVENTORY-002','M61-COMPLETION-003','M62-PARTICIPATION-004','M62-NHL-STATS-005','M61-ACCEPT-006','M63-BASELINE-007','M63-ACCEPT-008'}
            row.update(status='verification' if gated else 'completed',phase='completed',blocker_classification='HISTORICAL_EVIDENCE_ACCEPTANCE_REQUIRED' if gated else None)
            self.save(state);recovered.append({'id':key,'status':row['status'],'recovered':'verified_pending_push_only','commit':row['integration_commit']})
        return recovered
    def recover_development(self,state):
        active=read_json(self.run_path,{})
        if active.get('child') and owned_group_members(active['child']):raise BusyError('An exact owned group is still running; do not duplicate it.')
        for key,row in state['tasks'].items():
            if row.get('development_workflow') and row.get('status')=='running':
                # Do not replay arbitrary commands/session IDs. Keep branch+diff and
                # require explicit checkpoint inspection before a fresh scoped attempt.
                row.update(status='blocked',blocker_classification='INTERRUPTED_CHECKPOINT_REVIEW_REQUIRED',interrupted_phase=row.get('phase'))
                self.event('development_interrupted',task_id=key)
        if active:self.run_path.unlink(missing_ok=True)
        self.save(state)
    def recover_checkpoint(self,task_id,expected_tree,expected_head):
        if os.environ.get('AUTOMATION_AGENT_CONTEXT')=='1':raise SafetyError('Agents cannot accept recovery checkpoints.')
        with self.lock():
            state=self.state();row=state['tasks'].get(task_id,{})
            if row.get('blocker_classification') not in {'INTERRUPTED_CHECKPOINT_REVIEW_REQUIRED','FAILED_IMPLEMENTATION_REVIEW_OR_CONFLICT','MISSING_DEPENDENCY','TEST_ASSERTION_FAILURE','TEMPORARY_PROCESS_FAILURE'} or row.get('worktree_path')!=expected_tree:raise SafetyError('Exact interrupted checkpoint required.')
            tree=Path(expected_tree)
            if tree.is_symlink() or not tree.resolve().is_relative_to(self.runtime/'worktrees') or self.git('rev-parse','HEAD',cwd=tree).decode().strip()!=expected_head:raise SafetyError('Checkpoint changed; no recovery.')
            task=next(x for x in self.queue()['tasks'] if x['id']==task_id);self.policy(task)
            if row.get('definition_fingerprint')!=task_fingerprint(task):raise SafetyError('Recovery scope changed.')
            try:self.changes(task,tree);has_changes=True
            except SafetyError as error:
                if str(error)!='No implementation change to verify.':raise
                has_changes=False
            row.update(status='ready',resume_checkpoint=has_changes,blocker_classification=None);self.save(state);return {'task_id':task_id,'status':'ready','preservedWorktree':True}
    def reconcile_integrated_feature_021(self,commit,reviewer_run_id):
        """Record the independently reviewed trusted integration of the preserved 021 checkpoint."""
        if os.environ.get('AUTOMATION_AGENT_CONTEXT')=='1':raise SafetyError('Agents cannot reconcile integration authority.')
        if not re.fullmatch(r'[0-9a-f]{40}',commit) or not reviewer_run_id or len(reviewer_run_id)>100:raise SafetyError('Exact commit and independent reviewer identity required.')
        with self.lock():
            state=self.state();row=state['tasks'].get('APP-FEATURE-021',{})
            task=next((t for t in self.queue()['tasks'] if t['id']=='APP-FEATURE-021'),None)
            if not task or row.get('status')!='blocked' or row.get('phase')!='testing' or row.get('definition_fingerprint')!=task_fingerprint(task):raise SafetyError('Exact preserved testing checkpoint required.')
            implementations=[h for h in row.get('execution_history',[]) if h.get('phase')=='implementation' and h.get('native_turn_completed')]
            if not implementations or reviewer_run_id in {str(h.get('run_id')) for h in implementations}:raise SafetyError('Completed implementation and distinct review required.')
            tree=Path(row.get('worktree_path',''))
            if tree.is_symlink() or not tree.resolve().is_relative_to(self.runtime/'worktrees'):raise SafetyError('Preserved worktree required.')
            names=self.changes(task,tree)
            if set(names)!={'src/server/draft.ts','tests/unit/multi-sport-leagues.test.ts'}:raise SafetyError('Recovered application diff changed.')
            if self.git('status','--porcelain').strip():raise SafetyError('Clean primary checkout required for reconciliation.')
            self.git('merge-base','--is-ancestor',commit,'HEAD')
            changed=set(self.git('diff','--name-only',commit+'^',commit).decode().splitlines())
            if changed!=set(names)|{'tests/integration/draft-plans.test.ts'}:raise SafetyError('Integrated commit contains unexpected paths.')
            for name in names:
                if self.git('show',commit+':'+name)!=scoped_bytes(tree,name):raise SafetyError('Integrated file differs from preserved implementation.')
            if row.get('integration_complete'):raise SafetyError('Integration already recorded.')
            receipt={'task_id':'APP-FEATURE-021','commit':commit,'worktree_path':str(tree),'implementation_run_id':implementations[-1]['run_id'],'reviewer_run_id':reviewer_run_id,'reviewer_distinct':True,'checks':['18 focused unit tests','6 isolated-schema draft integration tests','TypeScript noEmit'],'recorded_at':stamp(),'route':'trusted_checkpoint_integration'}
            row.update(status='completed',phase='completed',blocker_classification=None,associated_commit=commit,integration_commit=commit,integration_complete=True,push_pending=False,verification=receipt)
            self.save(state);self.event('development_reconciled',task_id='APP-FEATURE-021',commit=commit,reviewer_run_id=reviewer_run_id)
            return {'task_id':'APP-FEATURE-021','status':'completed','commit':commit,'preservedWorktree':str(tree)}
    def develop(self,execute=False,max_tasks=2,executor=None,checker=None,integrator=None):
        if os.environ.get('AUTOMATION_AGENT_CONTEXT')=='1':raise SafetyError('Managed specialists cannot operate the integration authority.')
        if type(max_tasks) is not int or not 1<=max_tasks<=2:raise SafetyError('At most two bounded continuations per cycle.')
        with self.lock():
            state=self.state();self.recover_development(state);results=[]
            if execute and not self.maybe_resume_managed_pause(state):return {'executed':0,'blocked':True,'mode':self.control()['mode'],'reason':self.control().get('reason')}
            self.guard()
            if not execute:return {'dry_run':True,'candidates':[r['id'] for r in self.ready(self.queue(),state) if r['execution_kind']=='writable_implementation'],'profile':self.profile()}
            self.recover_usage(state)
            from standing_duration import one_time,use_record,claim_once,finish_once
            once=one_time(self)
            if once:
                if use_record(self,once):return {'executed':0,'blocked':True,'reason':'ONE_TIME_EXECUTION_ALREADY_BOUND'}
                if any(r.get('blocker_classification')=='PUSH_RETRY_REQUIRED' for r in state.get('tasks',{}).values()):raise SafetyError('Retained push recovery needs review before a one-time task.')
                max_tasks=1
            else:results.extend(self.retry_pending_pushes(state,max_tasks))
            for _ in range(max_tasks-len(results)):
                self.guard()
                if len([s for s in state['executions'] if parse_time(s)>now()-dt.timedelta(days=1)])>=self.model_limit():
                    self.pause_for_limit(True)
                    return {'executed':len(results),'results':results,'blocked':True,'mode':self.control()['mode'],'reason':'MODEL_LAUNCH_BUDGET'}
                queue=self.queue();candidates=self.ready(queue,state);selected=None
                # Dependencies are re-evaluated after every integration, not frozen at start.
                for row in candidates:
                    if row['execution_kind']!='writable_implementation':continue
                    task=next(t for t in queue['tasks'] if t['id']==row['id'])
                    try:
                        self.policy(task)
                        from subtasks import assert_admission,required_complete
                        assert_admission(self,task,state)
                        if not task.get('subtask') and not required_complete(self,task['id'],state):continue
                    except SafetyError as error:
                        target=state['tasks'].setdefault(task['id'],{});target.update(status='approval_required' if authorize(task,self.approvals())[0]=='approval_required' else 'blocked',definition_fingerprint=task_fingerprint(task),blocker_classification='DEVELOPMENT_SCOPE_REQUIRES_REVIEW');self.save(state);continue
                    selected=task;break
                if selected is None:break
                task=selected;row=state['tasks'].setdefault(task['id'],{});context=self.repository_context()
                if self.git('status','--porcelain').strip():raise SafetyError('Dirty primary checkout; no claim or integration.')
                if once:
                    try:self.quota_check()
                    except UsageUnavailable as error:
                        self.pause_for_limit(isinstance(error,ModelBudgetExhausted));return {'executed':0,'blocked':True,'reason':self.control().get('reason')}
                once_receipt=claim_once(self,task['id'],row.get('attempt_count',task.get('attempt_count',0))+1)
                resume=row.pop('resume_checkpoint',False)
                verified_implementation=resume and row.get('phase')=='testing' and any(h.get('phase')=='implementation' and h.get('native_turn_completed') for h in row.get('execution_history',[]))
                row.update(development_workflow=True,definition_fingerprint=task_fingerprint(task),status='running',phase='claim',attempt_count=row.get('attempt_count',task.get('attempt_count',0))+1,last_execution_time=stamp(),associated_commit=context['commit'],blocker_classification=None)
                self.save(state);self.event('task_claimed',task_id=task['id'],attempt=row['attempt_count'])
                try:
                    if resume:
                        previous=Path(row['worktree_path']);names=self.changes(task,previous)
                        if self.git('rev-parse','HEAD').decode().strip()!=row['base_commit']:
                            self.git('merge-base','--is-ancestor',row['base_commit'],'HEAD')
                            if self.git('diff','--name-only',row['base_commit'],'HEAD','--',*task['development']['writable_paths']).strip():raise SafetyError('Checkpoint target files changed on main; preserve both versions for review.')
                            row.setdefault('preserved_checkpoints',[]).append({'path':str(previous),'base_commit':row['base_commit']})
                            tree=self.worktree_create(task,row)
                            for name in names:(tree/name).write_bytes(scoped_bytes(previous,name))
                        else:tree=previous
                    else:tree=self.worktree_create(task,row)
                    self.prepare_generated_client(task,tree)
                    self.save(state)
                    feedback=row.get('pending_review_findings')
                    if resume and not feedback:
                        reviews=[h for h in row.get('execution_history',[]) if h.get('phase')=='review']
                        if reviews:
                            prior=read_json(self.runtime/'runs'/reviews[-1]['run_id']/'last-message.json',{})
                            if prior.get('verdict')=='changes_requested':feedback=prior.get('findings',[])
                    for revision in range(2):
                        if not (verified_implementation and revision==0 and not feedback):
                            result=self.phase(task,row,state,tree,'implementation',executor,feedback)
                            if result['requires_owner_decision']:raise SafetyError('Implementation reports an unresolved owner decision.')
                        names=self.changes(task,tree)
                        pinned=fingerprint({n:hashlib.sha256((tree/n).read_bytes()).hexdigest() for n in names})
                        row.update(phase='testing');self.save(state)
                        from subtasks import reserve_resources
                        reserve_resources(self,task,state,'testing',uuid.uuid4().hex)
                        checks=(checker or self.checks)(task,tree,row,state)
                        if not checks or any(c.get('exitCode')!=0 for c in checks):raise SafetyError('TEST_ASSERTION_FAILURE: Local acceptance check returned a failed result.')
                        if self.changes(task,tree)!=names or fingerprint({n:hashlib.sha256((tree/n).read_bytes()).hexdigest() for n in names})!=pinned:raise SafetyError('Implementation changed during local checks.')
                        import difflib
                        patches=[]
                        for name in names:
                            try:old=self.git('show','HEAD:'+name,cwd=tree).decode().splitlines(keepends=True)
                            except SafetyError:old=[]
                            patches.extend(difflib.unified_diff(old,(tree/name).read_text().splitlines(keepends=True),fromfile='a/'+name,tofile='b/'+name))
                        (tree/'.agent-review.diff').write_text(''.join(patches))
                        atomic_json(tree/'.agent-review.json',{'task_id':task['id'],'base_commit':row['base_commit'],'changed_files':names,'output_fingerprint':pinned,'diff_file':'.agent-review.diff','checks':checks,'acceptance_criteria':task['acceptance_criteria'],'revision':revision})
                        review=self.phase(task,row,state,tree,'review',executor,feedback)
                        if self.changes(task,tree)!=names or fingerprint({n:hashlib.sha256((tree/n).read_bytes()).hexdigest() for n in names})!=pinned:raise SafetyError('Implementation changed during independent review.')
                        if review['requires_owner_decision'] or review['verdict']=='blocked':raise SafetyError('Independent review requires owner/evidence resolution.')
                        if review['verdict']=='accept':break
                        feedback=review['findings'];row['pending_review_findings']=feedback;self.save(state)
                    else:raise SafetyError('Bounded independent review findings remain unresolved.')
                    implementation=next(x for x in reversed(row['execution_history'][:-1]) if x['phase']=='implementation')
                    independent=row['execution_history'][-1]
                    distinct=implementation['run_id']!=independent['run_id'] and independent['role']=='independent_reviewer' and (not implementation['session_id'] or implementation['session_id']!=independent['session_id'])
                    if not distinct:raise SafetyError('Independent reviewer identity differs from implementation required.')
                    row['verification']={'file_hashes':{n:hashlib.sha256((tree/n).read_bytes()).hexdigest() for n in names},'context_hashes':{n:hashlib.sha256((tree/n).read_bytes()).hexdigest() for n in task['development']['writable_paths'] if (tree/n).is_file() and not (tree/n).is_symlink()},'checks':checks,'review_run_id':row['run_id'],'review_verdict':'accept','revision':revision,'output_fingerprint':pinned,'implementation_run_id':implementation['run_id'],'review_session_id':independent['session_id'],'implementation_session_id':implementation['session_id'],'reviewer_distinct':distinct}
                    row.update(phase='integrating');self.save(state)
                    commit=(integrator or self.integrate)(task,tree,row,state,context)
                    gated=task['id'] in {'M61-INVENTORY-002','M61-COMPLETION-003','M62-PARTICIPATION-004','M62-NHL-STATS-005','M61-ACCEPT-006','M63-BASELINE-007','M63-ACCEPT-008'}
                    row.update(status='verification' if gated else 'completed',phase='completed',blocker_classification='HISTORICAL_EVIDENCE_ACCEPTANCE_REQUIRED' if gated else None,associated_commit=commit);self.save(state);self.event('development_completed',task_id=task['id'],status=row['status'])
                except UsageUnavailable as error:
                    local=isinstance(error,ModelBudgetExhausted)
                    row.update(status='blocked',blocker_classification='MODEL_BUDGET_REQUIRES_SUPPORTED_RECOVERY' if local else 'USAGE_LIMIT_REQUIRES_SUPPORTED_RECOVERY')
                    self.pause_for_limit(local);self.save(state)
                except Interrupted:
                    row.update(status='blocked',blocker_classification='INTERRUPTED_CHECKPOINT_REVIEW_REQUIRED');self.save(state)
                except (SafetyError,OSError,subprocess.SubprocessError) as error:
                    detail=str(error)
                    cause=next((code for code in ('MISSING_DEPENDENCY','TEST_ASSERTION_FAILURE','TEMPORARY_PROCESS_FAILURE') if detail.startswith(code+':')),None)
                    classification='PUSH_RETRY_REQUIRED' if row.get('integration_complete') else (cause or 'FAILED_IMPLEMENTATION_REVIEW_OR_CONFLICT')
                    row.update(status='blocked',blocker_classification=classification,last_error=type(error).__name__,failure_phase=row.get('phase'),failure_detail=detail[:300] if cause else None);self.save(state)
                    if cause in {'TEST_ASSERTION_FAILURE','TEMPORARY_PROCESS_FAILURE'} and row.get('phase')=='testing' and row.get('automatic_recovery_count',0)<1 and row.get('attempt_count',0)<3:
                        row.update(status='ready',resume_checkpoint=True,automatic_recovery_count=1,blocker_classification=cause+'_RECOVERY_SCHEDULED')
                        if cause=='TEST_ASSERTION_FAILURE':row['pending_review_findings']=[detail[:300]]
                        self.save(state);self.event('development_recovery_scheduled',task_id=task['id'],cause=cause)
                finish_once(self,once_receipt)
                results.append({'id':task['id'],'status':row['status'],'reason':row.get('blocker_classification'),'commit':row.get('associated_commit')})
                if self.control()['mode'] in {'paused','emergency_stop','approval_required'}:break
            return {'executed':len(results),'results':results,'mode':self.control()['mode']}
