#!/usr/bin/env python3
"""Fixed local workspace observations and owner lifecycle controls; never OS shutdown."""
from __future__ import annotations
import argparse
import contextlib
import datetime as dt
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import subprocess
import time
import urllib.error
import urllib.request
import uuid

from engine import (Engine, SafetyError, BusyError, atomic_json, child_environment,
                    process_identity, terminate_group, stamp, now, parse_time)

PROJECT = 'fantasysportssite'
VOLUME = 'fantasysportssite_fantasy_postgres'
SERVICE_IDS = ('dashboard', 'fantasy-stack', 'fantasy-web', 'draft-timer', 'gameplay',
               'professional-data', 'postgres', 'mailpit', 'mailpit-smtp', 'mailpit-web',
               'prisma-studio', 'codex-orchestrator', 'managed-codex', 'independent-codex',
               'codex-app-server', 'vscode', 'caffeinate', 'docker', 'scheduler')
OPERATIONS = ('start', 'stop', 'restart', 'refresh', 'logs', 'openLocal')


def record(path, fallback=None):
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 512 * 1024:
            return fallback
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return fallback


def instant(value):
    try:
        return stamp(parse_time(value)) if isinstance(value, str) else None
    except (ValueError, TypeError, SafetyError):
        return None


def elapsed(value):
    try:
        days, clock = value.split('-', 1) if '-' in value else ('0', value)
        fields = [int(item) for item in clock.split(':')]
        return int(days) * 86400 + sum(number * 60 ** index for index, number in enumerate(reversed(fields)))
    except (ValueError, AttributeError):
        return None


class Host:
    """Only fixed commands. Process argv is transient classification input, never returned."""
    def __init__(self, repo):
        self.repo = repo
        self.docker = shutil.which('docker', path='/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin')

    def run(self, arguments, timeout=3):
        try:
            result = subprocess.run(arguments, cwd=self.repo, env=child_environment(),
                                    capture_output=True, text=True, timeout=timeout)
            return result.returncode, result.stdout[:1024 * 1024]
        except (OSError, subprocess.TimeoutExpired):
            return None, ''

    def authentication(self):
        try:
            result = subprocess.run(['/opt/homebrew/bin/codex', 'login', 'status'], cwd=self.repo,
                                    env=child_environment(), capture_output=True, text=True, timeout=3)
            code, output = result.returncode, (result.stdout + result.stderr)[:4096]
        except (OSError, subprocess.TimeoutExpired):
            code, output = None, ''
        # CLI versions emit status to stderr; never return the underlying text.
        if code == 0 and 'Logged in using ChatGPT' in output:
            return {'status': 'authenticated', 'method': 'chatgpt'}
        if code == 0 and ('Logged in using an API key' in output or 'Logged in using API key' in output):
            return {'status': 'authenticated', 'method': 'api_key', 'modelFallbackAuthorized': False}
        return {'status': 'unknown' if code is None or code == 0 else 'not_authenticated', 'method': None}

    def internet(self):
        # The subprocess deadline also bounds DNS resolution, unlike a socket timeout alone.
        code, _ = self.run([__import__('sys').executable, '-I', '-c',
                           "import socket; c=socket.create_connection(('chatgpt.com',443),timeout=2); c.close()"], timeout=3)
        return {'status': 'reachable' if code == 0 else 'unavailable' if code is not None else 'unknown',
                'scope': 'TCP_ONLY_NOT_PROVIDER_QUOTA_OR_MODEL_AVAILABILITY'}

    def git_summary(self):
        code, output = self.run(['/usr/bin/git', 'status', '--porcelain=v2', '--branch', '--untracked-files=normal'])
        if code != 0:
            return {'status': 'unknown', 'branch': None, 'ahead': None, 'behind': None, 'dirty': None, 'fetched': False}
        branch = None; ahead = None; behind = None; dirty = False
        for line in output.splitlines():
            if line.startswith('# branch.head '):
                candidate = line.removeprefix('# branch.head ')
                branch = candidate if re.fullmatch(r'[A-Za-z0-9_.()/+-]{1,180}', candidate) else None
            elif re.fullmatch(r'# branch.ab \+\d+ -\d+', line):
                values = line.split(); ahead = int(values[2]); behind = -int(values[3])
            elif not line.startswith('#'):
                dirty = True
        return {'status': 'observed', 'branch': branch, 'ahead': ahead, 'behind': behind, 'dirty': dirty, 'fetched': False}

    def processes(self):
        code, output = self.run(['/bin/ps', '-axo', 'pid=,ppid=,uid=,lstart=,%cpu=,rss=,etime=,args='])
        rows = {}
        if code != 0:
            return False, rows
        for line in output.splitlines():
            values = line.split(None, 11)
            try:
                if len(values) != 12:
                    continue
                pid, parent, uid = map(int, values[:3])
                rows[pid] = {'pid': pid, 'ppid': parent, 'uid': uid,
                             'cpuPercent': float(values[8]), 'memoryBytes': int(values[9]) * 1024,
                             'uptimeSeconds': elapsed(values[10]), 'args': values[11]}
            except ValueError:
                continue
        return os.getpid() in rows, rows

    def identity(self, pid):
        return process_identity(pid)

    def cwd(self, pid):
        code, text = self.run(['/usr/sbin/lsof', '-a', '-p', str(pid), '-d', 'cwd', '-Fn'])
        paths = [line[1:] for line in text.splitlines() if line.startswith('n')]
        return Path(paths[0]).resolve() if code == 0 and len(paths) == 1 else None

    def listeners(self):
        code, text = self.run(['/usr/sbin/lsof', '-nP', '-iTCP', '-sTCP:LISTEN', '-Fpn'])
        result = {}; pid = None
        if code not in {0, 1}:
            return None
        for line in text.splitlines():
            if line.startswith('p') and line[1:].isdigit():
                pid = int(line[1:])
            elif line.startswith('n') and pid is not None:
                match = re.search(r':([0-9]+)$', line)
                if match:
                    result.setdefault(int(match.group(1)), set()).add(pid)
        return result

    def database_clients(self):
        code, text = self.run(['/usr/sbin/lsof', '-nP', '-iTCP:5432', '-sTCP:ESTABLISHED', '-Fp'])
        return ({int(line[1:]) for line in text.splitlines() if line.startswith('p') and line[1:].isdigit()}
                if code in {0, 1} else None)

    def port(self, port):
        try:
            with socket.create_connection(('127.0.0.1', port), timeout=.3):
                return True
        except OSError:
            return False

    def health(self):
        try:
            with urllib.request.urlopen('http://127.0.0.1:3000/health', timeout=1.5) as response:
                status, data = response.status, response.read(128 * 1024)
        except urllib.error.HTTPError as error:
            status, data = error.code, error.read(128 * 1024)
        except OSError:
            return {}
        try:
            body = json.loads(data); workers = body.get('workers', {})
            states = {name: workers.get(key) if workers.get(key) in {'HEALTHY', 'DEGRADED', 'STALE', 'STOPPED', 'MISSING', 'UNAVAILABLE'} else None
                      for name, key in [('draft-timer', 'draftState'), ('gameplay', 'gameplayState'), ('professional-data', 'data')]}
            return {'httpStatus': status, 'application': body.get('application') == 'available',
                    'database': 'connected' if body.get('database') == 'connected' else 'unavailable',
                    'status': body.get('status') if body.get('status') in {'ok', 'degraded', 'unavailable'} else None,
                    'workers': states}
        except (ValueError, TypeError, AttributeError):
            return {}

    def containers(self):
        if not self.docker:
            return False, []
        code, ids = self.run([self.docker, 'ps', '-aq', '--filter', 'label=com.docker.compose.project=' + PROJECT])
        if code != 0:
            return False, []
        result = []
        template = '\t'.join(['{{json .Id}}', '{{json .Name}}', '{{json .State.Running}}',
            '{{if .State.Health}}{{json .State.Health.Status}}{{else}}null{{end}}',
            '{{json (index .Config.Labels "com.docker.compose.project")}}',
            '{{json (index .Config.Labels "com.docker.compose.service")}}',
            '{{json .State.StartedAt}}',
            '{{range .Mounts}}{{if eq .Type "volume"}}{{.Name}},{{end}}{{end}}'])
        for container in ids.splitlines()[:10]:
            if not re.fullmatch(r'[a-f0-9]{12,64}', container):
                continue
            code, output = self.run([self.docker, 'inspect', '--format', template, container])
            try:
                parts = output.rstrip('\r\n').split('\t'); values = [json.loads(part) for part in parts[:7]]
                if code != 0 or len(parts) != 8:
                    continue
                result.append(dict(zip(('id', 'name', 'running', 'health', 'project', 'service', 'startedAt'), values))
                              | {'volumes': [part for part in parts[7].split(',') if part]})
            except (ValueError, TypeError):
                continue
        return True, result

    def database_ready(self, container):
        code, _ = self.run([self.docker, 'exec', container, 'pg_isready', '-q'])
        return code == 0 if code is not None else None

    def container_action(self, operation, container):
        arguments = [self.docker, operation]
        if operation in {'stop', 'restart'}:
            arguments += ['--time', '30']
        code, _ = self.run([*arguments, container], timeout=35)
        if code != 0:
            raise SafetyError('The fixed project container operation failed; inspect it locally.')

    def signal(self, identity):
        if self.identity(identity['pid']) != identity or identity.get('uid') != os.getuid():
            raise SafetyError('Service process ownership changed; no process was signalled.')
        os.kill(identity['pid'], signal.SIGTERM)

    def cancel(self, identity):
        return terminate_group(identity)

    def launch(self, script):
        node = shutil.which('node', path='/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin')
        if not node:
            raise SafetyError('Existing Node runtime unavailable; nothing was installed.')
        child = subprocess.Popen([node, str(self.repo / script)], cwd=self.repo, env=child_environment(),
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
        return child.pid

    def scheduler(self):
        code, _ = self.run(['/bin/launchctl', 'print', 'gui/' + str(os.getuid()) + '/com.fantasyevolution.development'])
        return 'loaded' if code == 0 else 'not_observed'


class Workspace:
    def __init__(self, repo, host=None, clock=None):
        self.engine = Engine(repo)
        self.repo = self.engine.owner_root
        self.host = host or Host(self.repo)
        self.clock = clock or now
        self.directory = self.engine.runtime / 'workspace'
        self.lifecycle_path = self.directory / 'lifecycle.json'
        if self.directory.is_symlink():
            raise SafetyError('Workspace runtime cannot be a symlink.')

    def lifecycle(self):
        value = record(self.lifecycle_path)
        if value is None:
            if self.lifecycle_path.exists() or self.lifecycle_path.is_symlink():
                return {'version': 1, 'ownerPause': True, 'drain': False, 'deadline': None,
                        'purpose': 'invalid_state', 'previousMode': 'assisted'}
            paused = self.engine.control().get('mode') in {'paused', 'emergency_stop', 'approval_required'}
            return {'version': 1, 'ownerPause': paused, 'drain': False, 'deadline': None,
                    'purpose': 'pause' if paused else 'running', 'previousMode': 'assisted'}
        if not isinstance(value, dict) or type(value.get('ownerPause')) is not bool or type(value.get('drain')) is not bool:
            return {'version': 1, 'ownerPause': True, 'drain': False, 'deadline': None,
                    'purpose': 'invalid_state', 'previousMode': 'assisted'}
        return value

    def _event(self, kind, service=None):
        path = self.directory / 'events.jsonl'; self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        if path.is_symlink():
            raise SafetyError('Workspace event path cannot be a symlink.')
        descriptor = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, 'a') as output:
            output.write(json.dumps({'at': stamp(self.clock()), 'event': kind, 'serviceId': service}) + '\n')

    def _descendant(self, pid, ancestor, rows):
        seen = set()
        while pid in rows and pid not in seen:
            if pid == ancestor:
                return True
            seen.add(pid); pid = rows[pid].get('ppid')
        return False

    def _stack(self, rows):
        owner = self.repo / '.dev-stack-lock/owner'
        try:
            if owner.is_symlink() or owner.stat().st_size > 32:
                return None
            pid = int(owner.read_text().strip()); process = rows.get(pid, {})
            arguments = process.get('args', '')
            executable = Path(arguments.split()[0]).name if arguments.split() else ''
            if executable not in {'node', 'node24', 'node22'} or not re.search(r'(?:^|[ /])scripts/dev-all\.mjs(?:\s|$)', arguments):
                return None
            identity = self.host.identity(pid)
            return identity if identity and identity.get('uid') == os.getuid() and self.host.cwd(pid) == self.repo else None
        except (OSError, ValueError):
            return None

    def _owned_container(self, container, service):
        return (isinstance(container, dict) and container.get('project') == PROJECT
                and container.get('service') == service
                and container.get('name') == '/' + PROJECT + '-' + service + '-1'
                and isinstance(container.get('id'), str) and re.fullmatch(r'[a-f0-9]{12,64}', container['id'])
                and (service != 'postgres' or VOLUME in container.get('volumes', [])))

    def _restart_checks(self):
        result = {'authentication': self.host.authentication(), 'internet': self.host.internet(),
                  'git': self.host.git_summary(),
                  'runtime': {'exists': self.engine.runtime.is_dir(), 'writable': os.access(self.engine.runtime, os.W_OK),
                              'ownerPaused': self.lifecycle()['ownerPause'], 'recoveryPerformed': False},
                  'modelsStarted': False, 'databaseWrites': False}
        from control_center_v2 import local_budget, worktrees, approval_details
        for key, callback in [('localBudget', lambda: local_budget(self.engine)),
                              ('worktrees', lambda: worktrees(self.engine))]:
            try:
                result[key] = callback()
            except (SafetyError, OSError, ValueError, TypeError, KeyError):
                result[key] = {'status': 'unknown'}
        result['approvalValidity'] = []
        for approval in self.engine.approvals().get('approvals', []):
            try:
                details = approval_details(self.engine, approval)
                result['approvalValidity'].append({'id': approval.get('id'), 'status': approval.get('status'),
                    **{key: details.get(key) for key in ['stale', 'expired', 'superseded']}, 'activationPerformed': False})
            except (SafetyError, OSError, ValueError, TypeError, KeyError):
                result['approvalValidity'].append({'id': approval.get('id'), 'status': 'unknown', 'activationPerformed': False})
        return result

    def status(self):
        value = self._public(self._snapshot())
        value['restartChecks'] = self._restart_checks()
        return value

    def _snapshot(self):
        at = stamp(self.clock()); available, rows = self.host.processes(); listeners = self.host.listeners()
        health = self.host.health(); stack = self._stack(rows) if available else None
        active = record(self.engine.run_path, {}) or {}; child = active.get('child')
        active_alive = bool(child and self.host.identity(child.get('pid')) == child)
        registry = record(self.engine.runtime / 'control-center/server.json', {}) or {}
        dashboard = registry.get('identity'); dashboard_alive = bool(dashboard and self.host.identity(dashboard.get('pid')) == dashboard)
        docker_available, containers = self.host.containers(); owned = {}
        for name in ('postgres', 'mailpit'):
            matches = [row for row in containers if self._owned_container(row, name)]
            if len(matches) == 1:
                owned[name] = matches[0]
        services = []
        def add(key, name, status='unavailable', pid=None, ownership='observation_only', ports=(), controls=('refresh',), **extra):
            process = rows.get(pid, {})
            services.append({'id': key, 'name': name, 'status': status, 'ownership': ownership,
                             'pid': pid, 'ports': list(ports), 'observedAt': at,
                             'cpuPercent': process.get('cpuPercent'), 'memoryBytes': process.get('memoryBytes'),
                             'uptimeSeconds': process.get('uptimeSeconds'), 'dependencies': [],
                             'controls': list(controls), 'health': {}, **extra})
        dashboard_port = registry.get('port') if type(registry.get('port')) is int else 3100
        add('dashboard', 'Agent Control Center', 'running' if dashboard_alive else 'unavailable',
            pid=dashboard.get('pid') if dashboard_alive else None, ports=(dashboard_port,),
            ownership='verified_receipt' if dashboard_alive else 'unknown',
            controls=('refresh', 'openLocal') if dashboard_alive else ('refresh',),
            openUrl='http://localhost:' + str(dashboard_port) if dashboard_alive else None)
        add('fantasy-stack', 'Managed application supervisor', 'running' if stack else 'unavailable',
            pid=stack['pid'] if stack else None, ownership='verified_repository_supervisor' if stack else 'unknown',
            controls=('start', 'stop', 'restart', 'refresh', 'logs') if stack else ('start', 'refresh', 'logs'),
            health={'processExists': bool(stack) if available else None})
        web_owned = bool(stack)
        add('fantasy-web', 'Fantasy Evolution', 'degraded' if web_owned and health.get('status') == 'degraded' else 'healthy' if web_owned and health.get('status') == 'ok' else 'unknown',
            ownership='supervisor_dependency' if web_owned else 'unknown', ports=(3000,),
            controls=('refresh', 'openLocal') if web_owned else ('refresh',),
            openUrl='http://localhost:3000' if web_owned else None,
            health={'portReachable': self.host.port(3000), 'httpStatus': health.get('httpStatus'),
                    'applicationHealthy': health.get('status') == 'ok' if health else None,
                    'databaseApplicationConnectivity': health.get('database', 'unavailable') if web_owned else 'unavailable'})
        for key, match in [('draft-timer', 'draft-timer'), ('gameplay', 'fantasy:process'), ('professional-data', 'professional-data-worker')]:
            candidates = [pid for pid, row in rows.items() if match in row.get('args', '') and stack and self._descendant(pid, stack['pid'], rows)]
            state = health.get('workers', {}).get(key) if web_owned else None
            add(key, key.replace('-', ' ').title(), 'healthy' if state == 'HEALTHY' else 'degraded' if state in {'STALE', 'DEGRADED'} else 'unknown',
                pid=candidates[-1] if candidates else None, ownership='supervisor_dependency' if candidates else 'unknown',
                health={'processExists': bool(candidates) if available else None, 'workerState': state},
                dependencies=['fantasy-stack', 'postgres'])
        add('docker', 'Docker engine', 'available' if docker_available else 'unavailable',
            health={'engineResponds': docker_available,
                    'desktopProcessObserved': any('com.docker.backend' in row.get('args', '') for row in rows.values()) if available else None})
        for name, port in [('postgres', 5432), ('mailpit', 8025)]:
            container = owned.get(name); running = container.get('running') if container else None
            ready = self.host.database_ready(container['id']) if container and running and name == 'postgres' else None
            add(name, 'Project PostgreSQL' if name == 'postgres' else 'Project Mailpit',
                'ready' if ready else 'running' if running else 'stopped' if container else 'unavailable',
                ownership='verified_project_container' if container else 'unknown', ports=(port,),
                containerId=container.get('id') if container else None,
                controls=('start', 'stop', 'restart', 'refresh', 'logs') if container else ('refresh',),
                health={'containerRunning': running, 'containerHealth': container.get('health') if container else None,
                        'databaseReady': ready, 'portReachable': self.host.port(port),
                        'databaseApplicationConnectivity': health.get('database', 'unavailable') if name == 'postgres' and web_owned else None})
        for key, port in [('mailpit-smtp', 1025), ('mailpit-web', 8025)]:
            verified = bool(owned.get('mailpit'))
            add(key, key.replace('-', ' ').title(), 'reachable' if verified and self.host.port(port) else 'unknown',
                ownership='verified_project_container' if verified else 'unknown', ports=(port,),
                controls=('refresh', 'openLocal') if key == 'mailpit-web' and verified else ('refresh',),
                openUrl='http://localhost:8025' if key == 'mailpit-web' and verified else None)
        clients = self.host.database_clients()
        unknown_clients = [pid for pid in (clients or [])
                           if not (stack and self._descendant(pid, stack['pid'], rows))
                           and 'com.docker.backend' not in rows.get(pid, {}).get('args', '')]
        independent = []; maintenance = []; categories = {key: [] for key in ('prisma-studio', 'codex-app-server', 'vscode', 'caffeinate')}
        for pid, process in rows.items():
            arguments = process.get('args', ''); lower = arguments.lower()
            if re.search(r'pg_dump|pg_restore|prisma[^\n]*migrat|apply-reviewed-|verify-pending-migrations|run-in-test-environment', lower):
                maintenance.append(pid)
            managed = bool(child and self._descendant(pid, child.get('pid'), rows))
            dashboard_probe = bool(dashboard_alive and re.search(r'codex\s+app-server', lower)
                                   and self._descendant(pid, dashboard.get('pid'), rows))
            if 'codex' in lower and not managed and not dashboard_probe:
                independent.append(pid)
            if 'prisma' in lower and 'studio' in lower:
                categories['prisma-studio'].append(pid)
            if 'codex' in lower and 'app-server' in lower:
                categories['codex-app-server'].append(pid)
            if 'visual studio code' in lower or '/code helper' in lower:
                categories['vscode'].append(pid)
            if re.search(r'(?:^|/)caffeinate(?:\s|$)', lower):
                categories['caffeinate'].append(pid)
        for key, pids in categories.items():
            ports = sorted(port for port, owners in (listeners or {}).items() if any(self._descendant(owner, pid, rows) for owner in owners for pid in pids)) if key == 'prisma-studio' else []
            add(key, key.replace('-', ' ').title(), 'process_observed' if pids else 'not_observed' if available else 'unavailable',
                pid=pids[0] if pids else None, ports=ports, ownership='external_observation_only',
                controls=('refresh', 'openLocal') if ports else ('refresh',),
                openUrl='http://localhost:' + str(ports[0]) if ports else None,
                health={'processExists': bool(pids) if available else None, 'activeAI': None})
        controller = record(self.engine.runtime / 'control-center/controller.json', {}) or {}
        leader = controller.get('identity'); leader_alive = bool(leader and self.host.identity(leader.get('pid')) == leader)
        add('codex-orchestrator', 'Managed orchestrator', 'running' if leader_alive else 'not_observed' if available else 'unavailable',
            pid=leader.get('pid') if leader_alive else None, ownership='verified_receipt' if leader_alive else 'unknown')
        add('managed-codex', 'Managed model execution', 'running' if active_alive else 'not_observed' if available else 'unavailable',
            pid=child.get('pid') if active_alive else None, ownership='verified_receipt' if active_alive else 'unknown')
        add('independent-codex', 'Independent Codex processes', 'process_observed' if independent else 'not_observed' if available else 'unavailable',
            ownership='external_observation_only', observedProcessCount=len(independent), health={'activeAI': None})
        add('scheduler', 'Development launchd scheduler', self.host.scheduler())
        blockers = []
        if not available:
            blockers.append('Process observation unavailable; unknown AI or database activity cannot be excluded.')
        if active_alive or leader_alive:
            blockers.append('An owned controller/model execution is still running.')
        try:
            with self.engine.lock():
                pass
        except BusyError:
            blockers.append('The integration authority lease is busy.')
        if independent:
            blockers.append('Independent Codex-related processes are observed; active work is unknown. Close them manually.')
        if maintenance:
            blockers.append('Database backup/migration/test activity is observed; target may be unknown.')
        if clients is None or unknown_clients:
            blockers.append('Database client observation is unavailable or independent connections remain; transaction activity is unknown.')
        operator = self.repo / '.reviewed-data-application-lock'
        if operator.exists() or operator.is_symlink():
            blockers.append('A reviewed deployment lock exists; never remove it automatically.')
        if stack:
            blockers.append('Owned application workers are still running; explicitly stop owned services after drain.')
        elif (self.repo / '.dev-stack-lock').exists():
            blockers.append('Application supervisor ownership is unknown or stale; inspect its lock manually.')
        if self.host.port(5432) and not owned.get('postgres'):
            blockers.append('Database container ownership/health is unavailable.')
        state = self.engine.state(); pending = [key for key, value in state['tasks'].items() if value.get('push_pending') or value.get('phase') == 'integrating']
        if pending:
            blockers.append('Verified integration/push remains pending; preserve and resolve its receipt.')
        lifecycle = self.lifecycle()
        if not lifecycle.get('ownerPause'):
            blockers.append('Owner pause has not been persisted.')
        if lifecycle.get('purpose') == 'invalid_state':
            blockers.append('Workspace lifecycle state is unreadable; owner inspection is required.')
        return {'collectedAt': at, 'lifecycle': lifecycle, 'services': services,
                'shutdown': {'ready': not blockers, 'blockers': blockers,
                             'escalations': ['Wait for a checkpoint', 'Emergency-stop owned model execution', 'Close independent tools manually'],
                             'finalInstruction': 'Use Apple menu > Shut Down after saving other applications. This tool does not shut down the Mac.' if not blockers else None},
                'observations': {'processesAvailable': available, 'dockerAvailable': docker_available,
                                 'listenersAvailable': listeners is not None, 'independentCodexCount': len(independent),
                                 'databaseMaintenanceCount': len(maintenance), 'databaseClientsAvailable': clients is not None,
                                 'unknownDatabaseClientCount': len(unknown_clients)},
                '_ownership': {'stack': stack, 'containers': owned, 'active': child if active_alive else None}}

    def _public(self, value):
        return {key: item for key, item in value.items() if not key.startswith('_')}

    def _pause(self, purpose, drain=False, timeout=300):
        if type(timeout) is not int or not 5 <= timeout <= 900:
            raise SafetyError('Drain timeout must be between five and 900 seconds.')
        control = self.engine.control(); old = self.lifecycle()
        previous = control.get('mode') if control.get('mode') in {'assisted', 'development_autonomous', 'autonomous'} else old.get('previousMode', 'assisted')
        if control.get('mode') == 'emergency_stop' and drain:
            raise SafetyError('Emergency stop must be explicitly acknowledged before requesting drain.')
        deadline = old.get('deadline') if old.get('drain') and old.get('purpose') == purpose else stamp(self.clock() + dt.timedelta(seconds=timeout)) if drain else None
        value = {'version': 1, 'ownerPause': True, 'drain': drain, 'deadline': deadline,
                 'purpose': purpose, 'previousMode': previous, 'requestedAt': stamp(self.clock())}
        atomic_json(self.lifecycle_path, value)
        with self.engine.lock('control', True):
            atomic_json(self.engine.control_path, {'version': 1, 'mode': 'emergency_stop' if control.get('mode') == 'emergency_stop' else 'paused',
                                                 'reason': 'WORKSPACE_' + purpose.upper(), 'updated_at': stamp(self.clock())})
        self._event('owner_' + purpose)
        return value

    def _checkpoint(self):
        state = self.engine.state()
        tasks = [{key: value.get(key) for key in ('attempt_count', 'phase', 'worktree_path', 'base_commit', 'associated_commit', 'definition_fingerprint', 'push_pending')} | {'taskId': task}
                 for task, value in state['tasks'].items()]
        path = self.directory / ('checkpoint-' + uuid.uuid4().hex + '.json')
        atomic_json(path, {'at': stamp(self.clock()), 'tasks': tasks, 'discarded': False, 'autoCommitted': False})

    @contextlib.contextmanager
    def _deployment_fence(self):
        path = self.repo / '.reviewed-data-application-lock'
        try:
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except OSError as error:
            raise SafetyError('Deployment lock unavailable; no service was changed.') from error
        owned = os.fstat(descriptor)
        try:
            os.write(descriptor, json.dumps({'pid': os.getpid(), 'kind': 'workspace_service_control', 'startedAt': stamp(self.clock())}).encode())
            yield
        finally:
            os.close(descriptor)
            current = path.lstat() if path.exists() else None
            if current and current.st_ino == owned.st_ino and current.st_dev == owned.st_dev:
                path.unlink()

    def _service(self, service, operation, confirmed=False, *, pre_dispatch=None):
        if service not in SERVICE_IDS or operation not in OPERATIONS:
            raise SafetyError('Unsupported fixed service control.')
        state = self._snapshot(); row = next(item for item in state['services'] if item['id'] == service)
        if operation not in row['controls']:
            raise SafetyError('This service is observation-only or ownership is unverified.')
        if operation == 'refresh':
            return self._public(state)
        if operation == 'openLocal':
            return {'url': row.get('openUrl')}
        if operation == 'logs':
            events = []
            path = self.directory / 'events.jsonl'
            if path.is_file() and not path.is_symlink():
                with path.open('rb') as handle:
                    handle.seek(max(0, path.stat().st_size - 65536))
                    for line in handle.read(65536).splitlines():
                        try:
                            event = json.loads(line)
                            if event.get('serviceId') == service and re.fullmatch(r'service_(?:started|stopped|restarted)', event.get('event', '')) and instant(event.get('at')):
                                events.append({'at': instant(event['at']), 'event': event['event'], 'serviceId': service})
                        except (ValueError, TypeError, AttributeError):
                            continue
            return {'events': events[-50:], 'coverage': 'WORKSPACE_ACTION_METADATA_ONLY_NO_RAW_LOGS'}
        if confirmed is not True:
            raise SafetyError('Explicit service lifecycle confirmation is required.')
        if operation == 'start' and service == 'fantasy-stack':
            if state['_ownership']['stack']:
                return {'serviceId': service, 'status': 'already_running'}
            if self.host.port(3000) or (self.repo / '.dev-stack-lock').exists():
                raise SafetyError('An unknown listener or stale supervisor lock prevents startup.')
            if (self.repo / '.reviewed-data-application-lock').exists():
                raise SafetyError('Reviewed deployment is active; no service started.')
            database = state['_ownership']['containers'].get('postgres')
            if not database or not database.get('running') or self.host.database_ready(database['id']) is not True:
                raise SafetyError('A verified existing project database must be ready before starting dependent workers.')
            with self.engine.lock() if pre_dispatch else contextlib.nullcontext():
                with self.engine.lock('control', True) if pre_dispatch else contextlib.nullcontext():
                    if pre_dispatch:
                        pre_dispatch('start', None)
                    pid = self.host.launch('scripts/dev-all.mjs')
            self._event('service_started', service)
            return {'serviceId': service, 'status': 'startup_requested', 'pid': pid, 'aiResumed': False}
        with self.engine.lock(), self._deployment_fence():
            if state['observations']['databaseMaintenanceCount'] or not state['observations']['processesAvailable']:
                raise SafetyError('Unknown or observed database maintenance prevents service changes.')
            if service == 'fantasy-stack':
                identity = state['_ownership']['stack']
                if not identity:
                    raise SafetyError('No exact owned supervisor to stop.')
                with self.engine.lock('control', True) if pre_dispatch else contextlib.nullcontext():
                    if pre_dispatch:
                        pre_dispatch('stop', identity)
                    self.host.signal(identity)
                deadline = time.monotonic() + 12
                while self.host.identity(identity['pid']) == identity and time.monotonic() < deadline:
                    time.sleep(.1)
                if self.host.identity(identity['pid']) == identity:
                    raise SafetyError('Supervisor did not quiesce; no blind force-kill attempted.')
            else:
                container = state['_ownership']['containers'].get(service)
                if not container:
                    raise SafetyError('Project container ownership is unverified.')
                if operation in {'stop', 'restart'} and (state['_ownership']['stack'] or any(item['id'] == 'prisma-studio' and item['pid'] for item in state['services'])):
                    raise SafetyError('Quiesce dependent application/tooling before stopping a project container.')
                if service == 'postgres' and operation in {'stop', 'restart'} and (not state['observations']['databaseClientsAvailable'] or state['observations']['unknownDatabaseClientCount']):
                    raise SafetyError('Unobserved or independent database clients prevent a safe project database stop.')
                self.host.container_action(operation, container['id'])
            self._event('service_' + ('started' if operation == 'start' else 'restarted' if operation == 'restart' else 'stopped'), service)
        if service == 'fantasy-stack' and operation == 'restart':
            return self._service(service, 'start', True, pre_dispatch=pre_dispatch)
        return {'serviceId': service, 'status': 'control_completed', 'aiResumed': False}

    def action(self, name, payload=None):
        if os.environ.get('AUTOMATION_AGENT_CONTEXT') == '1':
            raise SafetyError('Managed specialists cannot operate owner workspace controls.')
        payload = payload or {}
        if not isinstance(payload, dict) or name not in {'start', 'pause', 'drain', 'travel', 'shutdown', 'resume', 'emergency', 'service', 'refresh'}:
            raise SafetyError('Unsupported workspace action.')
        if name == 'refresh':
            return self.status()
        with self.engine.lock('workspace-control'):
            if name == 'service':
                return self._service(payload.get('serviceId'), payload.get('operation'), payload.get('confirmed'))
            if name in {'pause', 'drain', 'travel', 'shutdown', 'emergency'}:
                self._pause(name, name in {'drain', 'travel', 'shutdown'}, payload.get('timeoutSeconds', 300))
                self._checkpoint()
                if name == 'emergency':
                    current = self._snapshot()
                    if current['_ownership']['active']:
                        self.host.cancel(current['_ownership']['active'])
                    with self.engine.lock('control', True):
                        atomic_json(self.engine.control_path, {'version': 1, 'mode': 'emergency_stop', 'reason': 'WORKSPACE_EMERGENCY', 'updated_at': stamp(self.clock())})
                state = self._snapshot()
                if name in {'travel', 'shutdown'} and not state['_ownership']['active'] and not any('lease is busy' in blocker for blocker in state['shutdown']['blockers']):
                    if payload.get('stopServices') is True or payload.get('stopDocker') is True:
                        if payload.get('confirmed') is not True:
                            raise SafetyError('Explicit confirmation is required for stopping workspace services.')
                    if payload.get('stopServices') is True and state['_ownership']['stack']:
                        self._service('fantasy-stack', 'stop', True)
                    if payload.get('stopDocker') is True:
                        for service in ('mailpit', 'postgres'):
                            if state['_ownership']['containers'].get(service, {}).get('running'):
                                self._service(service, 'stop', True)
                    lifecycle = self.lifecycle(); lifecycle['drain'] = False
                    atomic_json(self.lifecycle_path, lifecycle)
                    self._checkpoint(); state = self._snapshot()
                return self._public(state)
            if name == 'resume':
                if payload.get('confirmed') is not True:
                    raise SafetyError('Explicit workspace resume confirmation is required.')
                with self.engine.lock(), self.engine.lock('authorization', True), self.engine.lock('control', True):
                    current = self.engine.control(); lifecycle = self.lifecycle()
                    if current.get('mode') == 'emergency_stop' and payload.get('acknowledgeStop') is not True:
                        raise SafetyError('Emergency stop requires explicit acknowledgment.')
                    previous = lifecycle.get('previousMode', 'assisted')
                    if previous == 'development_autonomous':
                        if (self.engine.runtime/'standing-activation.json').exists():
                            from standing_activation import verify_armed
                        else:
                            from development_activation import verify_armed
                        verify_armed(self.engine)
                    elif previous == 'autonomous':
                        self.engine.verify_activation()
                    elif previous != 'assisted':
                        raise SafetyError('Unknown previous execution mode; owner review required.')
                    atomic_json(self.lifecycle_path, {'version': 1, 'ownerPause': False, 'drain': False, 'deadline': None,
                                                     'purpose': 'running', 'previousMode': previous, 'requestedAt': stamp(self.clock())})
                    atomic_json(self.engine.control_path, {'version': 1, 'mode': previous, 'reason': None, 'updated_at': stamp(self.clock())})
                self._event('owner_resume')
                return {'ownerPause': False, 'aiStarted': False, 'mode': previous}
            if payload.get('confirmed') is not True:
                raise SafetyError('Explicit workspace startup confirmation is required.')
            state = self._snapshot()
            for service in ('postgres', 'mailpit'):
                container = state['_ownership']['containers'].get(service)
                if container and not container.get('running'):
                    self._service(service, 'start', True)
            result = self._service('fantasy-stack', 'start', True)
            return {'services': result, 'lifecycle': self.lifecycle(), 'aiStarted': False, 'dashboardKeptAlive': True, 'restartChecks': self._restart_checks()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[2])
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('status', 'start', 'pause', 'drain', 'travel', 'shutdown', 'resume', 'emergency'):
        command = sub.add_parser(name); command.add_argument('--json', action='store_true')
        if name in {'drain', 'travel', 'shutdown'}:
            command.add_argument('--timeout', type=int, default=300)
        if name in {'travel', 'shutdown'}:
            command.add_argument('--stop-services', action='store_true'); command.add_argument('--stop-docker', action='store_true')
        if name == 'resume':
            command.add_argument('--acknowledge-stop', action='store_true')
    service = sub.add_parser('service'); service.add_argument('serviceId', choices=SERVICE_IDS)
    service.add_argument('operation', choices=OPERATIONS); service.add_argument('--json', action='store_true')
    args = parser.parse_args(); workspace = Workspace(args.repo)
    try:
        if args.command == 'status':
            value = workspace._public(workspace.status())
        else:
            value = workspace.action(args.command, {'confirmed': True, 'timeoutSeconds': getattr(args, 'timeout', 300),
                                      'stopServices': getattr(args, 'stop_services', False), 'stopDocker': getattr(args, 'stop_docker', False),
                                      'acknowledgeStop': getattr(args, 'acknowledge_stop', False),
                                      'serviceId': getattr(args, 'serviceId', None), 'operation': getattr(args, 'operation', None)})
        if args.json:
            print(json.dumps(value, indent=2))
        elif args.command == 'status':
            print('Owner pause: ' + str(value['lifecycle']['ownerPause']) + '; shutdown ready: ' + str(value['shutdown']['ready']))
            for row in value['services']:
                print(row['id'] + ': ' + row['status'] + ' (' + row['ownership'] + ')')
            checks = value['restartChecks']
            print('Restart checks: auth=' + checks['authentication']['status'] + '; internet=' + checks['internet']['status'] + '; Git=' + str(checks['git'].get('branch')) + '; AI started=False')
            budget = checks.get('localBudget', {})
            print('Local model budget: used=' + str(budget.get('used')) + '; available=' + str(budget.get('available')) + '; history reset=False')
            print('Worktrees: ' + str(len(checks.get('worktrees', {}).get('items', []))) + '; approvals checked=' + str(len(checks['approvalValidity'])))
            for blocker in value['shutdown']['blockers']:
                print('Blocker: ' + blocker)
        else:
            print(json.dumps(value, indent=2))
    except (SafetyError, OSError, ValueError, TypeError) as error:
        print(json.dumps({'error': str(error) if isinstance(error, SafetyError) else 'Workspace operation unavailable.'}), file=__import__('sys').stderr)
        raise SystemExit(2)


if __name__ == '__main__':
    main()
