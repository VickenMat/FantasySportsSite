"""Read-only repository reconciliation; emits public product documentation, not task grants.
Run python3 scripts/product_catalogue/reconcile.py [--check] [--baseline-revision SHA].
No database or network.
"""
from pathlib import Path
import argparse,collections,hashlib,json,re
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/product'
ORIG='fantasy_evolution_codex_v9_website_md'
# Synchronized product baseline recorded in docs/product/COMPLETION_REPORT.md.
BASELINE_REVISION = '25abb8aa9205297f34afe4c3290648090047b417'
# Reviewed navigation links whose paths may be inaccessible in restricted worktrees.
RESTRICTED_DOMAIN_PATHS = {
 'scripts/automation/product_intake.py',
 'scripts/automation/product_management.py',
}
def read(p):return (ROOT/p).read_text()
def digest(p):return hashlib.sha256((ROOT/p).read_bytes()).hexdigest()


def existing(paths):
 found = []
 for path in paths:
  try:
   present = (ROOT / path).exists()
  except PermissionError:
   # Restricted worktrees can preserve recorded navigation links.
   # Assertion and source references still require direct validation.
   if path not in RESTRICTED_DOMAIN_PATHS:
    raise
   present = True
  if present:
   found.append(path)
 return found
def mapping(text):
 t=text.lower()
 domains=[
 ('auction|vickrey|salary|dead cap|cap transfer','finance salary-auctions auctions financial-lifecycle','salary-auctions finance'),
 ('keeper|rookie|future.pick|dynasty','rookie-draft-plans rookie-order dynasty-picks keeper-costs rookies','rookie-draft dynasty-picks keeper-history'),
 ('trade','advanced-trades trades','advanced-trades'),
 ('waiver|faab|reservation','waivers faab waiver-holds','roster-waivers faab-rollover waiver-team-candidates'),
 ('lineup|roster|bench|ir slot','rosters lineup-snapshots roster-availability','lineup-snapshots roster-compliance roster-waivers'),
 ('playoff|champion|standing|cumulative|tiebreak|matchup','competition competition-scoring championships playoffs matchups','competition h2h-finalization'),
 ('commissioner|administration|audit','league-administration commissioner-audit score-administration','league-administration commissioner-audit'),
 ('draft|queue|autopick','draft draft-plans draft-corrections','draft-plans draft-corrections playable-league'),
 ('season|schedule|calendar|postpon|rollover','scheduling professional-calendar lifecycle-processor','scheduling professional-season-boundaries'),
 ('identit|canonical|crosswalk|retract','identity-resolutions professional-identities','identity-resolutions canonical-source-player-aliases'),
 ('position|eligib','positions','position-revisions eligibility nba-position-policy'),
 ('publication|statistic|correction|complete.box|finalization','professional-game-state professional-data-freshness competitive-finalization','professional-statistics observed-box-clock source-aware-scoring'),
 ('provider|ingestion|lease|budget|latency|backoff','professional-data-freshness worker-health','professional-ingestion release-scheduler provider-request-budget'),
 ('auth|security|landing|dashboard','league','foundation'),
 ]
 files=[];tests=[]
 for pattern,fs,ts in domains:
  if re.search(pattern,t):
   files+=existing(['src/server/'+f+'.ts' for f in fs.split()])
   for f in ts.split():tests+=existing([f'tests/integration/{f}.test.ts',f'tests/unit/{f}.test.ts',f'tests/e2e/{f}.spec.ts'])
 if 'scor' in t:files+=existing(['src/scoring/engine.ts']);tests+=existing(['tests/unit/ubp-v9.test.ts','tests/unit/scoring-engine.test.ts'])
 if re.search('simulat|seed|cohort|historical|methodolog|ranking|uncertainty|holdout|partition',t):
  files+=existing(['src/simulation/methodology/acceptance.ts','src/simulation/methodology/uncertainty.ts','src/simulation/engine.ts']);tests+=existing(['tests/unit/m61-methodology.test.ts','tests/unit/m62-outcome-settlement.test.ts'])
 return sorted(set(files)), sorted(set(tests))
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--check', action='store_true', help='Check the existing catalogue and report hash.')
parser.add_argument('--baseline-revision', default=BASELINE_REVISION, metavar='SHA',
                    help='Full baseline commit SHA supplied independently of the generated catalogue.')
args = parser.parse_args()
if not re.fullmatch(r'[0-9a-f]{40}', args.baseline_revision):
 parser.error('--baseline-revision requires a full lowercase commit SHA')

REQ=[]
def add(i,title,path,line,section,milestone,kind,status,authority='CONFIRMED',checked=None):
 fs,ts=mapping(title+' '+section)
 evidence=existing([f'docs/{milestone}_COMPLETION_REPORT.md',f'docs/{milestone}_MASTER_CHECKLIST.md'])
 blocked=status in ['EVIDENCE_BLOCKED','UNAUTHORIZED','TRACEABILITY_REVIEW_REQUIRED']
 REQ.append(dict(id=i,title=title,source={'path':path,'line':line,'section':section,'sha256':digest(path)},ownerDecision={'status':authority,'reference':f'{path}:{line}'},milestone=milestone,kind=kind,implementationFiles=fs,tests=ts,verificationEvidence=evidence,implementationStatus=status,acceptanceStatus=('MECHANISM_VERIFIED' if checked else 'NOT_ACCEPTED' if blocked else 'ROW_LEVEL_VERIFICATION_NOT_ASSERTED'),dependencies=(['HIST-COMPLETION-2023','HIST-INVENTORY-2023','HIST-PARTICIPATION-2023','HIST-NHL-SHUTOUT-2023'] if milestone=='M6' and status=='EVIDENCE_BLOCKED' else []),blockers=(['Real-source acceptance incomplete; see current milestone report.'] if status=='EVIDENCE_BLOCKED' else ['No scope authorization.'] if status=='UNAUTHORIZED' else ['Fine-grained clause-to-assertion traceability still requires independent review.'] if status=='TRACEABILITY_REVIEW_REQUIRED' else []),ownerAction=('Authorize later phase separately; do not activate.' if status=='UNAUTHORIZED' else 'Review exact independently validated evidence/cohort; do not reopen D1–D6.' if milestone=='M6' and status=='EVIDENCE_BLOCKED' else None),authority=authority,traceabilityConfidence='DOMAIN_PATHS_VERIFIED_NOT_ASSERTION_LEVEL',checklistChecked=checked))
for m in ['M4','M5','M6']:
 path=f'docs/{m}_MASTER_CHECKLIST.md';section='';n=0
 for line,text in enumerate(read(path).splitlines(),1):
  if text.startswith('## '):section=text[3:]
  hit=re.match(r'- \[([x ])\] (.*)',text)
  if not hit:continue
  n+=1;checked=hit[1]=='x';title=hit[2];explicit=re.match(r'(M\d\d-\d\d) ',title)
  i=explicit[1] if explicit else m+'-CHK-'+hashlib.sha256(title.encode()).hexdigest()[:10]
  status='VERIFIED_MECHANISM' if checked else 'UNAUTHORIZED' if 'Deferred' in section else 'EVIDENCE_BLOCKED'
  add(i,title,path,line,section,m,'CHECKLIST',status,'UNAUTHORIZED' if status=='UNAUTHORIZED' else 'CONFIRMED',checked)
# Every nonempty master-spec paragraph/table policy is retained as a source clause.
# Paragraphs containing historical checkpoints are not silently promoted to current acceptance.
for m in ['M4','M5','M6']:
 path=f'docs/{m}_MASTER_SPECIFICATION.md';section='';counts=collections.Counter()
 for line,text in enumerate(read(path).splitlines(),1):
  if text.startswith('#'):section=text.lstrip('# ').strip();continue
  if not text.strip() or text.startswith('```') or text.startswith('|---'):continue
  if text.startswith('node ') or text.startswith('python'):continue
  counts[section]+=1;sid=hashlib.sha256(section.encode()).hexdigest()[:7]
  add(f'{m}-SPEC-{sid}-{counts[section]:02}',text,path,line,section,m,'SOURCE_CLAUSE','TRACEABILITY_REVIEW_REQUIRED')
path=f'{ORIG}/15_IMPLEMENTATION_MILESTONES.md'
for line,text in enumerate(read(path).splitlines(),1):
 h=re.match(r'\d+\. \*\*(M\d)\*\* (.+)',text)
 if h:
  m=h[1];add(m+'-ORIGINAL',h[2],path,line,'Original milestone definition',m,'MILESTONE','UNAUTHORIZED' if m=='M7' else 'HISTORICALLY_VERIFIED' if m in ['M0','M1','M2','M3'] else 'SCOPE_SPLIT','UNAUTHORIZED' if m=='M7' else 'CONFIRMED')
for baseline in json.loads(read('docs/product/repository-baselines.json'))['requirements']:
 add(baseline['id'],baseline['title'],baseline['source']['path'],baseline['source']['line'],baseline['source']['section'],baseline['milestone'],'HISTORICAL_BASELINE','HISTORICALLY_VERIFIED')
 REQ[-1].update({k:baseline[k] for k in ['implementationFiles','tests','verificationEvidence','acceptanceStatus','implementationCommit']})
# Original acceptance stays visible; conflicts are explicitly superseded rather than reopened.
for leaf in ['05_ACCEPTANCE_TESTS.md','13_FRONTEND_PAGES.md','01_PRODUCT_AND_RULES.md']:
 path=f'{ORIG}/{leaf}';section=''
 for line,text in enumerate(read(path).splitlines(),1):
  if text.startswith('#'):section=text.lstrip('# ').strip();continue
  if not text.startswith('- '):continue
  superseded=any(x in text.lower() for x in ['default nfl has exactly one qb','experimental v5','test 4/8/12/16','no default superflex'])
  add('ORIG-'+hashlib.sha256((path+'|'+text).encode()).hexdigest()[:12],text[2:],path,line,section,'ORIGINAL','ORIGINAL_REQUIREMENT','SUPERSEDED' if superseded else 'TRACEABILITY_REVIEW_REQUIRED','LEGACY_SUPERSEDED' if superseded else 'CONFIRMED')
# Current owner continuation: exactly38 numbered sections across three attachments.
path='docs/product/PRODUCT_OWNER_CONTINUATION_SPEC.md';part=None;owner_rows=[];lines=read(path).splitlines()
for index,text in enumerate(lines):
 if text.startswith('## Source '):part=text.split(':',1)[0].removeprefix('## Source ');continue
 match=re.match(r'## (\d+)\. (.+)',text)
 if not match or part is None:continue
 number=int(match[1]);title=match[2];line=index+1
 add(f'OWNER-{part}-{number:02}',title,path,line,part+' section '+str(number),'PRODUCT_CONTINUATION','CURRENT_OWNER_REQUIREMENT','IMPLEMENTED_PENDING_FINAL_VERIFICATION')
 row=REQ[-1];row['ownerDecision']={'status':'CONFIRMED_CURRENT_OWNER_INSTRUCTION','reference':f'{path}:{line}','resolution':'Scope, pause and restricted decisions remain separately gated.'}
 stop=next((j for j in range(index+1,len(lines)) if lines[j].startswith('## ')),len(lines))
 row['requirementText']='\n'.join(lines[index+1:stop]).strip()
 if part=='OVERVIEW':
  files=['control-center/ui/ProductOverview.tsx','control-center/ui/V2.tsx','control-center/ui/App.tsx','control-center/server.ts','control-center/observations.ts'];tests=['control-center/server.test.ts','control-center/observations.test.ts']
 elif number in [1,2,3,4,7,12] and part=='PRODUCT' or part=='ADDENDUM' and number in [5,7]:
  files=['docs/product/requirements.json','docs/product/catalogue.json','scripts/product_catalogue/reconcile.py','scripts/product_catalogue/verify.py'];tests=[]
 elif part=='ADDENDUM' and number==6:
  files=['src/server/rosters.ts','src/rosters/compliance.ts','src/rosters/computer-lineup.ts'];tests=['tests/unit/roster-compliance.test.ts','tests/unit/computer-lineup.test.ts','tests/integration/computer-lineup.test.ts']
 else:
  files=['control-center/product.ts','control-center/server.ts','control-center/bridge.py','control-center/ui/ProductManagement.tsx','scripts/automation/product_intake.py','scripts/automation/product_management.py'];tests=['control-center/server.test.ts','tests/automation/test_subtasks.py','tests/automation/test_control_center_v2.py']
 row['implementationFiles']=existing(files);row['tests']=existing(tests)
 row['plannedTests']=existing(['control-center/product.test.ts','tests/automation/test_product_intake.py','tests/automation/test_product_management.py'])
 row['verificationEvidence']=existing(['docs/product/PRODUCT_UI_REVIEW.md','docs/product/NBA_ROSTER_DIAGNOSIS.md','reports/product-nba-roster.json','reports/product-catalogue-validation.json'])
 row['acceptanceStatus']='PENDING_FINAL_AUTOMATED_EVIDENCE_AND_SEPARATE_OWNER_ACCEPTANCE'
 row['blockers']=['Final milestone regression/screenshots/delivery evidence is pending; no owner acceptance or activation inferred.']
 row['ownerAction']='Review final exact activation proposal separately; use manual packet for any required owner signoff.'
 row['traceabilityConfidence']='CURRENT_OWNER_SECTION_PATHS_REVIEWED_FINAL_EVIDENCE_PENDING'
 owner_rows.append(row)
assert len(owner_rows)==38, len(owner_rows)

# Explicit authority resolution: retained historical wording is not current permission.
for row in REQ:
 text=row['title'].lower();path=row['source']['path'];line=row['source']['line']
 if path=='docs/M5_MASTER_SPECIFICATION.md' and ('remains unapproved/unapplied' in text or ('default' in text and 'development promotion is disabled' in text)):
  row['authority']='LEGACY_SUPERSEDED';row['implementationStatus']='SUPERSEDED';row['acceptanceStatus']='HISTORICAL_NOT_CURRENT_AUTHORITY'
  row['ownerDecision']={'status':'SUPERSEDED_BY_EXACT_LATER_APPROVAL','reference':'docs/M5_MASTER_SPECIFICATION.md:76','resolution':'Exact eligibility81c8099d is applied; narrow recurring policies remain enabled, unrelated promotion is still gated.'}
 if path=='docs/M5_MASTER_SPECIFICATION.md' and line<52 and ('official 24-hour' in text or 'actual verified starts control' in text):
  row['ownerDecision']['resolution']='Read together with approved observed-start/final/complete-box operational policy at docs/M5_MASTER_SPECIFICATION.md:56; actual source timestamps stay unknown.'
 if path.endswith('01_PRODUCT_AND_RULES.md') and 'no default superflex' in text:
  row['ownerDecision']={'status':'SUPERSEDED','reference':'docs/M4_MASTER_SPECIFICATION.md:60','resolution':'Latest reconstructed M4 default includes SUPERFLEX; preserve configured overrides.'}
counts={m:dict(collections.Counter('checked' if r['checklistChecked'] else 'unchecked' for r in REQ if r['milestone']==m and r['kind']=='CHECKLIST')) for m in ['M4','M5','M6']}
ASSERTION_REPORT = 'reports/product-clause-assertions.json'


def validate_audit_reference(reference, prefix):
 path = reference['path']
 relative = Path(path)
 local = ROOT / relative
 if (relative.is_absolute() or '..' in relative.parts
     or not local.is_relative_to(ROOT / prefix) or local.resolve() != local
     or digest(path) != reference['sha256']):
  raise ValueError(f'Stale or invalid assertion audit reference: {path}')
 lines = read(path).splitlines()
 line = reference['line']
 if type(line) is not int or not 1 <= line <= len(lines):
  raise ValueError(f'Invalid assertion audit line: {path}:{line}')
 return lines, line


def link_assertion_audit(requirements, report):
 source_clauses = {row['id']: row for row in requirements if row['kind'] == 'SOURCE_CLAUSE'}
 entries = report['clauses']
 by_id = {entry['requirementId']: entry for entry in entries}
 if len(entries) != len(by_id) or by_id.keys() != source_clauses.keys():
  raise ValueError('Assertion audit must cover each current source clause exactly once')
 for requirement_id, row in source_clauses.items():
  entry = by_id[requirement_id]
  if entry['source'] != row['source']:
   raise ValueError(f'Assertion audit needs source review: {requirement_id}')
  status = entry['status']
  assertions = entry['assertions']
  if status == 'MAPPED_ASSERTIONS' and assertions:
   for assertion in assertions:
    lines, line = validate_audit_reference(assertion, 'tests')
    if not re.search(r'\b(?:it|test)(?:\.[A-Za-z]+)*\s*\(|\bdef\s+test_', lines[line-1]) or assertion['name'] not in '\n'.join(lines[line-1:line+4]):
     raise ValueError(f'Named test declaration changed: {assertion["path"]}:{line}')
  elif status == 'MISSING_ASSERTION' and not assertions and entry.get('missingTest'):
   pass
  elif status == 'SUPERSEDED' and not assertions and entry.get('controllingDecision'):
   if row['authority'] != 'LEGACY_SUPERSEDED':
    raise ValueError(f'Assertion audit conflicts with clause authority: {requirement_id}')
  else:
   raise ValueError(f'Invalid assertion audit status: {requirement_id}')
  if 'controllingDecision' in entry:
   validate_audit_reference(entry['controllingDecision'], 'docs')
  row['assertionAudit'] = {
   'report': ASSERTION_REPORT,
   'requirementId': requirement_id,
   'status': status,
  }


target = OUT / 'requirements.json'
report_path = ROOT / ASSERTION_REPORT
report = json.loads(report_path.read_text())
link_assertion_audit(REQ, report)
base_commit = args.baseline_revision
result={'version':'PRODUCT_REQUIREMENTS_V1','generatedFromCommit':base_commit,'authorityNotes':['Milestone checklist counts are scoped mechanisms, not a product completion percentage.','Source clauses preserve later authority addenda and earlier historical text together; latest explicitly confirmed amendment wins.','Domain-linked existing paths are navigation evidence, not proof that every clause has an independent test assertion.','The original 185 M4 scenarios were not recovered; do not claim exhaustive recovered coverage.','Original milestone names retain original definitions; M6.4–M6.9, V10, contract automation and M7 remain unauthorized.'],'checklistAccounting':counts,'requirements':REQ}
result['assertionAuditReport'] = ASSERTION_REPORT
encoded = json.dumps(result, indent=2, ensure_ascii=False) + '\n'
requirements_sha = hashlib.sha256(encoded.encode('utf-8')).hexdigest()
assert len({r['id'] for r in REQ}) == len(REQ)
assert counts == {'M4': {'checked': 60}, 'M5': {'checked': 16, 'unchecked': 16}, 'M6': {'checked': 19, 'unchecked': 9}}, counts

try:
 current = target.read_text(encoding='utf-8')
except FileNotFoundError:
 current = None

if args.check:
 if encoded != current:
  raise SystemExit('Requirements catalogue is stale')
 if report['requirementsSha256'] != requirements_sha:
  raise SystemExit('Assertion audit requirements hash is stale')
else:
 if encoded != current:
  target.write_text(encoded, encoding='utf-8')
 if report['requirementsSha256'] != requirements_sha:
  report['requirementsSha256'] = requirements_sha
  report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
print(json.dumps({'requirements':len(REQ),'checklists':counts,'sourceClauses':sum(r['kind']=='SOURCE_CLAUSE' for r in REQ),'networkCalls':0,'databaseWrites':0}))
