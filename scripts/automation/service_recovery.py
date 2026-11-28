"""Narrow deterministic service recovery; expanded exact approval is mandatory."""
from __future__ import annotations
import datetime as dt
import hashlib
import json
import os
import re
from pathlib import Path
import time
import uuid
from engine import SafetyError, BusyError, now, stamp, parse_time
from workspace import Workspace, record

POLICY = {'version': 1, 'targets': ['fantasy-stack', 'draft-timer', 'gameplay', 'professional-data'],
          'mechanism': 'EXACT_OWNED_SUPERVISOR_RESTART_ONLY', 'attemptsPer24Hours': 2,
          'cooldownSeconds': 1800, 'postHealthChecks': 2, 'postHealthIntervalSeconds': 1,
          'automaticDatabaseRecovery': False, 'additionalSpending': 0}
POLICY_FP = hashlib.sha256(json.dumps(POLICY, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def _authority(engine):
    try:
        from standing_activation import verify_service_recovery
        value = verify_service_recovery(engine, policy_fingerprint=POLICY_FP)
        if value is False:
            raise SafetyError('Expanded recovery authorization is inactive.')
        return True
    except (ImportError, AttributeError):
        raise SafetyError('Expanded recovery authorization is inactive.') from None


def _directory(engine):
    value = engine.runtime / 'service-recovery'
    if value.is_symlink():
        raise SafetyError('Unsafe recovery receipt directory.')
    return value


def _attempts(engine):
    directory = _directory(engine)
    if not directory.exists():
        return []
    result = []
    for path in sorted(directory.glob('*.attempt.json')):
        value = record(path)
        if not isinstance(value, dict) or not isinstance(value.get('id'), str) or not re.fullmatch(r'[a-f0-9]{32}', value.get('id', '')) or value.get('policyFingerprint') != POLICY_FP:
            raise SafetyError('Recovery receipt history requires owner review.')
        try:
            parse_time(value['at'])
        except (KeyError, TypeError, ValueError):
            raise SafetyError('Recovery receipt chronology requires owner review.') from None
        result.append(value)
    return result


def _database_activity(workspace, snapshot):
    container = snapshot['_ownership'].get('containers', {}).get('postgres')
    if not container or not workspace._owned_container(container, 'postgres'):
        return None
    # Only one fixed metadata query, no operational rows/query texts/credentials.
    probe = getattr(workspace.host, 'database_activity', None)
    if probe:
        value = probe(container['id'])
    elif getattr(workspace.host, 'docker', None) and hasattr(workspace.host, 'run'):
        code, output = workspace.host.run([workspace.host.docker, 'exec', container['id'],
            'psql', '-X', '-qAt', '-w', '-v', 'ON_ERROR_STOP=1', '-U', 'fantasy', '-d', 'fantasy_evolution',
            '-c', "BEGIN READ ONLY; SET LOCAL statement_timeout='1000ms'; SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND pid<>pg_backend_pid() AND state IS DISTINCT FROM 'idle'; COMMIT;"], timeout=3)
        value = int(output.strip()) if code == 0 and re.fullmatch(r'\d{1,7}', output.strip()) else None
    else:
        value = None
    return value if type(value) is int and value >= 0 else None


def _eligibility(engine, workspace, service, at, attempts, snapshot=None):
    reasons = []; snapshot = workspace._snapshot() if snapshot is None else snapshot; rows = {v['id']: v for v in snapshot['services']}
    lifecycle = workspace.lifecycle(); control = engine.control()
    if lifecycle.get('ownerPause') or lifecycle.get('drain') or lifecycle.get('purpose') in {'travel', 'shutdown', 'emergency', 'invalid_state'}:
        reasons.append('OWNER_LIFECYCLE_PROHIBITS_RECOVERY')
    if control.get('mode') not in {'assisted', 'development_autonomous'}:
        reasons.append('CONTROL_MODE_PROHIBITS_RECOVERY')
    if service not in POLICY['targets']:
        reasons.append('TARGET_NOT_ALLOWED')
    supervisor = rows['fantasy-stack']
    if supervisor.get('ownership') != 'verified_repository_supervisor' or not snapshot['_ownership'].get('stack'):
        reasons.append('SUPERVISOR_OWNERSHIP_UNKNOWN')
    # A dead lock is not a trustworthy permission to adopt a process or clear a lock.
    target = rows.get(service, {})
    if service == 'fantasy-stack':
        reasons.append('NO_SUPPORTED_SUPERVISOR_CRASH_RESTART_WITH_CURRENT_IDENTITY')
    elif target.get('health', {}).get('workerState') not in {'STOPPED', 'MISSING'}:
        reasons.append('NO_SUPPORTED_CRASH_FAILURE')
    elif target.get('health', {}).get('processExists') is not False:
        reasons.append('FAILURE_NOT_CORROBORATED_BY_ABSENT_CHILD')
    database = rows['postgres']
    if database.get('ownership') != 'verified_project_container' or database.get('health', {}).get('databaseReady') is not True:
        reasons.append('DATABASE_DEPENDENCY_UNKNOWN')
    if '_recoveryDatabaseActivity' not in snapshot:
        snapshot['_recoveryDatabaseActivity'] = _database_activity(workspace, snapshot)
    if snapshot['_recoveryDatabaseActivity'] != 0:
        reasons.append('ACTIVE_OR_UNKNOWN_DATABASE_TRANSACTION')
    facts = snapshot['observations']
    if not facts.get('processesAvailable') or not facts.get('databaseClientsAvailable') or facts.get('unknownDatabaseClientCount') or facts.get('databaseMaintenanceCount'):
        reasons.append('DATABASE_OR_PROCESS_ACTIVITY_UNSAFE')
    if facts.get('independentCodexCount'):
        reasons.append('INDEPENDENT_EXECUTION_CONFLICT_UNKNOWN')
    if (workspace.repo / '.reviewed-data-application-lock').exists() or (workspace.repo / '.reviewed-data-application-lock').is_symlink():
        reasons.append('DEPLOYMENT_LOCK_PRESENT')
    if snapshot['_ownership'].get('active') or any('lease is busy' in v for v in snapshot['shutdown']['blockers']):
        reasons.append('EXECUTION_OR_INTEGRATION_ACTIVE')
    recent = [v for v in attempts if parse_time(v['at']) > at - dt.timedelta(hours=24)]
    if len(recent) >= POLICY['attemptsPer24Hours']:
        reasons.append('ROLLING_ATTEMPT_LIMIT')
    if attempts and max(parse_time(v['at']) for v in attempts) > at - dt.timedelta(seconds=POLICY['cooldownSeconds']):
        reasons.append('COOLDOWN_ACTIVE')
    return reasons, snapshot


def status(engine):
    workspace = Workspace(engine.owner_root); at = now()
    try:
        _authority(engine); authorized = True
    except (SafetyError, OSError, ValueError, TypeError):
        authorized = False
    try:
        attempts = _attempts(engine); history_unknown = False
    except SafetyError:
        attempts = []; history_unknown = True
    targets = []; snapshot = workspace._snapshot()
    for service in POLICY['targets']:
        reasons, _ = _eligibility(engine, workspace, service, at, attempts, snapshot)
        if not authorized: reasons.insert(0, 'EXPANDED_APPROVAL_INACTIVE')
        if history_unknown: reasons.insert(0, 'HISTORY_UNKNOWN')
        targets.append({'serviceId': service, 'eligible': not reasons, 'reasons': reasons})
    records = []
    for attempt in attempts[-20:]:
        result = record(_directory(engine) / (attempt['id'] + '.result.json'), {}) or {}
        records.append({k: attempt.get(k) for k in ['id', 'at', 'serviceId', 'policyFingerprint']} |
                       {'outcome': result.get('outcome', 'INTERRUPTED_OR_PENDING'), 'verifiedHealthy': result.get('verifiedHealthy', False)})
    recent = [v for v in attempts if parse_time(v['at']) > at - dt.timedelta(hours=24)]
    next_at = max([at] + [parse_time(v['at']) + dt.timedelta(seconds=POLICY['cooldownSeconds']) for v in attempts])
    if len(recent) >= POLICY['attemptsPer24Hours']:
        next_at = max(next_at, sorted(parse_time(v['at']) for v in recent)[len(recent)-POLICY['attemptsPer24Hours']] + dt.timedelta(hours=24))
    return {'databaseActivity': {'observed': snapshot.get('_recoveryDatabaseActivity') is not None, 'nonIdleConnections': snapshot.get('_recoveryDatabaseActivity'), 'pointInTimeOnly': True},
            'budget': {'limit': 2, 'used': len(recent) if not history_unknown else None, 'remaining': max(0, 2-len(recent)) if not history_unknown else None,
                       'cooldownSeconds': 1800, 'nextEligibleAt': stamp(next_at) if not history_unknown else None, 'historyReset': False},
            'policy': POLICY, 'policyFingerprint': POLICY_FP, 'authorizationActive': authorized,
            'eligibleTargets': targets, 'records': records, 'historyUnknown': history_unknown,
            'recoveryPerformed': False, 'interventionRequired': history_unknown or any(v['outcome'] in {'FAILED', 'INTERRUPTED_OR_PENDING'} for v in records)}


def _write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), 'w') as handle:
        json.dump(value, handle, sort_keys=True); handle.flush(); os.fsync(handle.fileno())


def _pre_dispatch(engine, workspace, original_identity, original_snapshot, operation, identity):
    # Workspace invokes this inside the owner-control lock immediately before
    # the signal/launch; legacy pause/emergency cannot interleave the decision.
    _authority(engine)
    life = workspace.lifecycle()
    if life.get('ownerPause') or life.get('drain') or engine.control().get('mode') not in {'assisted', 'development_autonomous'}:
        raise SafetyError('Owner admission changed before recovery dispatch.')
    if operation == 'stop' and (identity != original_identity or workspace.host.identity(identity['pid']) != identity):
        raise SafetyError('Recovery supervisor identity changed before dispatch.')
    deployment = workspace.repo / '.reviewed-data-application-lock'
    # Stop runs under our own Workspace deployment fence; startup must have no fence.
    if operation == 'start' and (deployment.exists() or deployment.is_symlink()):
        raise SafetyError('Deployment appeared before recovery startup.')
    if _database_activity(workspace, original_snapshot) != 0:
        raise SafetyError('Database transaction activity is active or unknown before recovery dispatch.')
    available, rows = workspace.host.processes()
    clients = workspace.host.database_clients()
    if not available or clients is None:
        raise SafetyError('Activity observation changed before recovery dispatch.')
    for pid in clients:
        if 'com.docker.backend' not in rows.get(pid, {}).get('args', '') and not workspace._descendant(pid, original_identity['pid'], rows):
            raise SafetyError('Independent database activity appeared before recovery dispatch.')
    if any(re.search(r'pg_dump|pg_restore|prisma[^\n]*migrat|apply-reviewed-|verify-pending-migrations|run-in-test-environment', row.get('args', ''), re.I) for row in rows.values()):
        raise SafetyError('Database maintenance appeared before recovery dispatch.')


def run(engine, service, *, workspace=None, clock=None):
    if os.environ.get('AUTOMATION_AGENT_CONTEXT') == '1':
        raise SafetyError('Specialists cannot invoke recovery.')
    if service not in POLICY['targets']:
        raise SafetyError('Recovery target is prohibited.')
    workspace = workspace or Workspace(engine.owner_root); clock = clock or now
    # One shared recovery writer and workspace-control fence; Workspace retains its
    # own exact PID/container checks and deployment/integration fences.
    with engine.lock('service-recovery'), engine.lock('workspace-control'):
        _authority(engine)
        at = clock(); attempts = _attempts(engine)
        reasons, snapshot = _eligibility(engine, workspace, service, at, attempts)
        if reasons:
            raise SafetyError('Recovery blocked: ' + ','.join(reasons))
        identity = snapshot['_ownership']['stack']; identity_before = identity
        if workspace.host.identity(identity['pid']) != identity:
            raise SafetyError('Supervisor identity changed.')
        identifier = uuid.uuid4().hex; directory = _directory(engine)
        receipt = {'id': identifier, 'at': stamp(at), 'serviceId': service, 'policyFingerprint': POLICY_FP,
                   'mechanism': POLICY['mechanism'], 'supervisor': {k: identity.get(k) for k in ['pid', 'uid', 'started']}}
        _write(directory / (identifier + '.attempt.json'), receipt)
        healthy = False; outcome = 'FAILED'
        try:
            _authority(engine)  # Do not use a stale grant after reserving an attempt.
            reasons, current = _eligibility(engine, workspace, service, clock(), attempts)
            if reasons or current['_ownership'].get('stack') != identity:
                raise SafetyError('Recovery eligibility changed before dispatch.')
            # No public shell/URL/container target can reach this path.
            workspace._service('fantasy-stack', 'restart', True, pre_dispatch=lambda operation, identity: _pre_dispatch(engine, workspace, identity_before, snapshot, operation, identity))
            for index in range(POLICY['postHealthChecks']):
                health = workspace.host.health()
                available, processes = workspace.host.processes()
                stack = workspace._stack(processes) if available else None
                match = {'draft-timer': 'draft-timer', 'gameplay': 'fantasy:process', 'professional-data': 'professional-data-worker'}[service]
                child_present = bool(stack and any(match in row.get('args', '') and workspace._descendant(pid, stack['pid'], processes) for pid, row in processes.items()))
                healthy = child_present and health.get('workers', {}).get(service) == 'HEALTHY' and health.get('database') == 'connected'
                if healthy: break
                if index + 1 < POLICY['postHealthChecks']: time.sleep(POLICY['postHealthIntervalSeconds'])
            outcome = 'RECOVERED' if healthy else 'FAILED'
        except (SafetyError, BusyError, OSError, ValueError, TypeError):
            outcome = 'FAILED'
        finally:
            result = {'id': identifier, 'finishedAt': stamp(clock()), 'outcome': outcome,
                      'verifiedHealthy': healthy, 'interventionRequired': not healthy,
                      'databaseRestarted': False, 'modelsStarted': False}
            _write(directory / (identifier + '.result.json'), result)
        return result
