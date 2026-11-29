"""Validate public catalogue references and retained evidence, without DB/network."""
from pathlib import Path
import collections,csv,gzip,hashlib,json
R=Path(__file__).resolve().parents[2]
def load(p):return json.loads((R/p).read_text())
def sha(p):
 with (R/p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
req=load('docs/product/requirements.json');cat=load('docs/product/catalogue.json');diag=load('reports/historical-acquisition-diagnosis.json')
assert len({r['id'] for r in req['requirements']})==len(req['requirements'])
for r in req['requirements']:
 p=R/r['source']['path'];assert p.is_file(),p
 assert r['source']['line']<=len(p.read_text().splitlines())
 assert r['source']['sha256']==sha(r['source']['path'])
 for path in r['implementationFiles']+r['tests']+r['verificationEvidence']:assert (R/path).is_file(),path
for group in ['features','backlog','investigations','decisions','releases','releaseCriteria','sourceProposals']:
 ids=[x['id'] for x in cat[group]];assert len(ids)==len(set(ids)),group
for row in cat['backlog']:
 g=row['proposedGrant'];assert not g['developmentDatabaseWrites'] and not g['migrations'] and not g['activation'] and g['network']=='DENIED'
 for path in g['writablePaths']:assert not Path(path).is_absolute() and '..' not in Path(path).parts
for item in cat['backlog']:
 if not item['status'].startswith('PROPOSED'):continue
 review=item['executionReview'];assert review['status']=='NOT_ADMITTED_NO_RUNTIME_AUTHORITY' and review['newExactGrantRequired']
 assert {e['path'] for e in review['writableEntries']}==set(item['proposedGrant']['writablePaths'])
 for check in review['checks']:
  assert isinstance(check['argv'],list) and all(isinstance(v,str) for v in check['argv'])
  if check['isolatedTestDatabaseRequired'] or check['browserRequired']:assert not check['currentControllerProfileSupports']
 for data in review['readOnlyDatasetsProposed']:assert sha(data['path'])==data['sha256']
assert not load('docs/product/historical-source-proposals.json')['executableManifests']
# Actual target tuples and hashes; never derive scientific truth from matching row counts.
targets={}
for name,meta in diag['targetInventories'].items():
 rows=load(meta['path']);fp=hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 assert fp==meta['fingerprint'] and len(rows)==meta['count']
 targets[name]={'count':len(rows),'fingerprint':fp,'bySport':dict(sorted(collections.Counter(r['sport'] for r in rows).items()))}
for s in diag['sources']:assert sha(s['path'])==s['sha256'],s['path']
sources=[]
try:import pyarrow.parquet as pq
except ImportError:pq=None
for key,s in load('reports/m62-terminal-evidence.json')['sources'].items():
 assert sha(s['path'])==s['sha256'];p=R/s['path']
 with p.open('rb') as f:magic=f.read(4)
 columns=None;rows=None
 if magic==b'PAR1' and pq:
  pf=pq.ParquetFile(p);columns=pf.schema_arrow.names;rows=pf.metadata.num_rows
 elif magic!=b'PAR1':
  with (gzip.open(p,'rt') if magic[:2]==b'\x1f\x8b' else p.open()) as f:columns=next(csv.reader(f))
 sources.append({'id':key,'sha256':s['sha256'],'bytes':p.stat().st_size,'sourceUrl':s['sourceUrl'],'license':s['license'],'licenseReference':s['licenseReference'],'rowCountFromMetadata':rows,'columns':columns,'verification':'LOCAL_SHA256_AND_SCHEMA_ONLY'})
# Directed dependency graph cannot manufacture task execution; verify acyclic relations.
graph=collections.defaultdict(list)
for e in cat['dependencyEdges']:graph[e['from']].append(e['to'])
def visit(n,stack,done):
 assert n not in stack,('cycle',n)
 if n in done:return
 for x in graph[n]:visit(x,stack|{n},done)
 done.add(n)
done=set()
for n in list(graph):visit(n,set(),done)
report={'version':'PRODUCT_CATALOGUE_VALIDATION_V1','requirements':len(req['requirements']),'checklistAccounting':req['checklistAccounting'],'backlogEntries':len(cat['backlog']),'backlogCandidates':sum(r['status']=='PROPOSED_NOT_EXECUTABLE' for r in cat['backlog']),'authorizedOfflinePhases':sum(r['status']=='AUTHORIZED_OFFLINE_PHASE_QUEUED' for r in cat['backlog']),'authorizedCapabilityHeld':sum(r['status']=='AUTHORIZED_EXECUTION_CAPABILITY_HELD' for r in cat['backlog']),'backlogImplementedTargetedVerified':sum(r['status']=='IMPLEMENTED_TARGETED_VERIFIED' for r in cat['backlog']),'backlogImplementedDocumentationReviewed':sum(r['status']=='IMPLEMENTED_DOC_REVIEWED' for r in cat['backlog']),'targetInventories':targets,'retainedObjects':sources,'newDatasetRequests':0,'operationalDatabaseWrites':0,'independentlyAcceptedNewFacts':0,'dependencyGraphAcyclic':True,'allReferencedImplementationAndEvidencePathsExist':True,'clauseAssertionsIndependentlyVerified':False}
(R/'reports/product-catalogue-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ['targetInventories','retainedObjects']}))
