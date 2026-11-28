"""Read-only M6 diagnosis; writes only new separate proposals/sanitized reports."""
import collections,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def digest(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(name):return json.loads((ROOT/name).read_text())
def write(path,value):
 path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value,sort_keys=True,indent=2)+'\n')
def stable(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def main():
 report=read('reports/m62-game-reconciliation.json');detail=ROOT/report['detailPath']
 if digest(detail)!=report['detailSha256']:raise RuntimeError('Canonical game reconciliation artifact drift')
 games=[json.loads(line) for line in detail.open()];keys=[(g['sport'],g['gameId']) for g in games]
 if len(keys)!=len(set(keys)):raise RuntimeError('Duplicate canonical games')
 clocks=[g for g in games if g['completion']];missing=[{'sport':g['sport'],'season':2023,'gameId':g['gameId'],'fields':['completionUtcDay']} for g in games if not g['completion']]
 corrected=read('reports/m62-corrected-seed31.json');denominator=read('reports/m62-denominator-bridge.json');artifact=read('data/simulation/evidence_closure_v1/corrected/seed-31.json')
 unresolved=sum(s['corrected']['unscoredStarts'] for s in corrected['sports']);actual_unresolved=sum(s['unscoredStartingAppearances'] for s in artifact['diagnostics'])
 if unresolved!=denominator['totals']['correctedUnresolved'] or unresolved!=actual_unresolved:raise RuntimeError('Corrected unresolved accounting drift')
 nhl=next(s for s in corrected['sports'] if s['sport']=='NHL');shutouts=nhl['corrected']['missingStats'].get('shutout',0)
 actual_nhl=next(s for s in artifact['diagnostics'] if s['sport']=='NHL')
 # Derive canonical player/game/role targets from actual corrected trace,
 # rather than presenting a report count as a target inventory.
 trace=next(r['trace'] for r in artifact['result']['runs'] if r['sport']=='NHL')
 nhl_inputs=read('data/simulation/evidence_closure_v1/inputs/NHL.json')
 outcomes={(r['gameId'],r['playerId'],r['role']):r for r in nhl_inputs['outcomes']}
 shutout_targets=[]
 for row in trace['scores']:
  outcome=outcomes.get((row['gameId'],row['playerId'],row['role']))
  if row['pointsTenths'] is None and row['role']=='GOALIE' and outcome and outcome['participation']=='PLAYED' and outcome['stats'].get('shutout') is None and all(outcome['stats'].get(k) is not None for k in ['saves','goalsAgainst','goalie_win']):
   shutout_targets.append({'sport':'NHL','season':2023,'gameId':row['gameId'],'playerId':row['playerId'],'role':row['role'],'franchise':row['team'],'fields':['shutoutCredit']})
 if len(shutout_targets)!=shutouts:raise RuntimeError('Corrected goalie shutout target inventory drift')
 shutout_keys={(r['sport'],r['gameId'],r['playerId'],r['role'],r['franchise']) for r in shutout_targets}
 participation=[]
 for run in artifact['result']['runs']:
  participation.extend({'sport':run['sport'],'season':2023,'gameId':r['gameId'],'playerId':r['playerId'],'role':r['role'],'franchise':r['team'],'fields':['shutoutCredit'] if (run['sport'],r['gameId'],r['playerId'],r['role'],r['team']) in shutout_keys else ['rosterMembership','participation']} for r in run['trace']['scores'] if r['pointsTenths'] is None)
 if len(participation)!=unresolved:raise RuntimeError('Canonical unknown assignment target accounting drift')
 targets={'shutout':shutout_targets,'unresolvedAssignments':participation,'participation':[r for r in participation if r['fields']!=['shutoutCredit']],'completion':missing,'inventory':[{'sport':g['sport'],'season':2023,'gameId':g['gameId'],'fields':['regularMembership']} for g in games if g['sport'] in ['MLB','NHL']]}
 for name,rows in targets.items():write(ROOT/f'data/historical_evidence/proposals/{name}-targets.json',rows)
 summary={'version':'HISTORICAL_LOCAL_DIAGNOSIS_V1','canonicalGames':len(games),'verifiedCompletionDays':len(clocks),'missingCompletionDays':len(missing),'missingCompletionBySport':dict(sorted(collections.Counter(r['sport'] for r in missing).items())),'correctedUnresolved':unresolved,'nhlIncompleteShutout':shutouts,'acceptedFourSportCycles':len(read('reports/m61-accepted-cohorts.json')['acceptedFourSportCycles']),'methodologyFingerprint':corrected['methodologyFingerprint'],'sources':[{'path':p,'sha256':digest(ROOT/p)} for p in ['reports/m62-game-reconciliation.json','reports/m62-corrected-seed31.json','reports/m62-denominator-bridge.json','data/simulation/evidence_closure_v1/game_reconciliation.jsonl','data/simulation/evidence_closure_v1/corrected/seed-31.json']], 'targetInventories':{name:{'count':len(rows),'fingerprint':stable(rows),'path':f'data/historical_evidence/proposals/{name}-targets.json'} for name,rows in targets.items()},'actualNhlMissingInputs':actual_nhl['missingInputs'],'networkCalls':0,'operationalWrites':0,'scientificAcceptanceChanged':False}
 write(ROOT/'reports/historical-acquisition-diagnosis.json',summary)
 print(json.dumps({k:v for k,v in summary.items() if k not in ['sources','targetInventories']}))
if __name__=='__main__':main()
