"""Workspace lifecycle fixtures: never start/stop/restart actual containers/services."""
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts/automation'))
from engine import SafetyError, atomic_json, stamp, now
from workspace import Workspace, PROJECT, VOLUME, Host


class FakeHost:
    def __init__(self, repo):
        self.repo = repo.resolve(); self.available = True; self.docker_available = True
        self.rows = {}; self.identities = {}; self.calls = []; self.clients = set(); self.port_values = {}
        self.container_rows = [self.container('postgres'), self.container('mailpit')]
        self.ready = True; self.health_value = {'status': 'ok', 'httpStatus': 200, 'database': 'connected',
                                              'workers': {key: 'HEALTHY' for key in ('draft-timer', 'gameplay', 'professional-data')}}

    def container(self, service, **changes):
        return {'id': ('a' if service == 'postgres' else 'b') * 64,
                'name': '/' + PROJECT + '-' + service + '-1', 'project': PROJECT, 'service': service,
                'volumes': [VOLUME] if service == 'postgres' else [], 'running': True,
                'health': 'healthy' if service == 'postgres' else None, **changes}

    def process(self, pid, args, parent=1):
        self.rows[pid] = {'pid': pid, 'ppid': parent, 'uid': os.getuid(), 'args': args,
                          'cpuPercent': 1.0, 'memoryBytes': 2048, 'uptimeSeconds': 42}
        identity = {'pid': pid, 'uid': os.getuid(), 'started': 'fixture-start-' + str(pid), 'pgid': pid, 'sid': pid}
        self.identities[pid] = identity
        return identity

    def authentication(self): return {'status': 'authenticated', 'method': 'chatgpt'}
    def internet(self): return {'status': 'reachable', 'scope': 'TCP_ONLY'}
    def git_summary(self): return {'status': 'observed', 'branch': 'main', 'ahead': 0, 'behind': 0, 'dirty': False, 'fetched': False}
    def processes(self): return self.available, dict(self.rows)
    def identity(self, pid): return self.identities.get(pid)
    def cwd(self, pid): return self.repo
    def listeners(self): return {}
    def database_clients(self): return self.clients
    def port(self, port): return self.port_values.get(port, False)
    def health(self): return self.health_value
    def containers(self): return self.docker_available, self.container_rows
    def database_ready(self, container): return self.ready
    def scheduler(self): return 'not_observed'
    def container_action(self, operation, container):
        self.calls.append(('container', operation, container))
        for value in self.container_rows:
            if value['id'] == container:
                value['running'] = operation != 'stop'
    def signal(self, identity):
        if self.identities.get(identity['pid']) != identity:
            raise SafetyError('Stale process identity')
        self.calls.append(('signal', identity['pid']))
        descendants = {identity['pid']}
        for _ in range(len(self.rows)):
            descendants.update(pid for pid, row in self.rows.items() if row['ppid'] in descendants)
        for pid in descendants:
            self.rows.pop(pid, None); self.identities.pop(pid, None)
        lock = self.repo / '.dev-stack-lock/owner'
        lock.unlink(missing_ok=True)
        if lock.parent.exists(): lock.parent.rmdir()
    def cancel(self, identity): self.calls.append(('cancel', identity['pid'])); self.signal(identity)
    def launch(self, script):
        self.calls.append(('launch', script)); self.process(9001, 'node scripts/dev-all.mjs')
        (self.repo / '.dev-stack-lock').mkdir(exist_ok=True)
        (self.repo / '.dev-stack-lock/owner').write_text('9001')
        return 9001


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='workspace-fixture-')
        self.repo = Path(self.temp.name) / 'repo'; self.repo.mkdir()
        subprocess.run(['/usr/bin/git', 'init', '--quiet'], cwd=self.repo, check=True)
        (self.repo / 'docs/automation').mkdir(parents=True)
        atomic_json(self.repo / 'docs/automation/TASK_QUEUE.json', {'version': 1, 'mode': 'assisted', 'max_specialists': 3, 'tasks': []})
        atomic_json(self.repo / 'docs/automation/APPROVAL_QUEUE.json', {'version': 1, 'approvals': []})
        self.host = FakeHost(self.repo); self.time = now()
        self.workspace = Workspace(self.repo, host=self.host, clock=lambda: self.time)
        self.environment = mock.patch.dict(os.environ, {'AUTOMATION_AGENT_CONTEXT': '0'}); self.environment.start()

    def tearDown(self): self.environment.stop(); self.temp.cleanup()

    def stack(self):
        identity = self.host.process(100, 'node scripts/dev-all.mjs')
        (self.repo / '.dev-stack-lock').mkdir(exist_ok=True)
        (self.repo / '.dev-stack-lock/owner').write_text('100')
        return identity

    def test_status_is_sanitized_and_does_not_create_lifecycle_or_call_a_model(self):
        self.stack(); self.host.process(101, 'node secret=DO_NOT_EXPOSE src/workers/draft-timer.ts', 100)
        result = self.workspace.status(); encoded = json.dumps(result)
        self.assertNotIn('DO_NOT_EXPOSE', encoded); self.assertNotIn('_ownership', result)
        self.assertFalse(self.workspace.lifecycle_path.exists()); self.assertEqual(self.host.calls, [])
        self.assertEqual(next(row for row in result['services'] if row['id'] == 'draft-timer')['status'], 'healthy')

    def test_refresh_action_is_public_read_only_and_preserves_pause(self):
        self.workspace.action('pause')
        before = self.workspace.lifecycle_path.read_bytes()
        result = self.workspace.action('refresh')
        self.assertNotIn('_ownership', result)
        self.assertTrue(result['lifecycle']['ownerPause'])
        self.assertEqual(before, self.workspace.lifecycle_path.read_bytes())
        self.assertEqual(self.host.calls, [])

    def test_restart_checks_reuse_budget_and_worktrees_without_recovery_or_model_launch(self):
        state = self.workspace.engine.state(); state['executions'] = [stamp(self.time)]
        self.workspace.engine.save(state)
        result = self.workspace.status()['restartChecks']
        self.assertEqual(result['authentication']['method'], 'chatgpt')
        self.assertFalse(result['git']['fetched'])
        self.assertEqual(result['localBudget']['used'], 1)
        self.assertFalse(result['localBudget']['historyReset'])
        self.assertTrue(result['worktrees']['items'][0]['primary'])
        self.assertFalse(result['runtime']['recoveryPerformed'])
        self.assertFalse(result['modelsStarted']); self.assertEqual(self.host.calls, [])

    def test_authentication_sanitizes_both_streams_and_never_returns_key(self):
        host = Host(self.repo)
        with mock.patch('workspace.subprocess.run', return_value=mock.Mock(returncode=0, stdout='', stderr='Logged in using ChatGPT\nPRIVATE_SENTINEL')):
            value = host.authentication()
        self.assertEqual(value, {'status': 'authenticated', 'method': 'chatgpt'})
        self.assertNotIn('PRIVATE_SENTINEL', json.dumps(value))
        with mock.patch('workspace.subprocess.run', side_effect=subprocess.TimeoutExpired('codex', 3)):
            self.assertEqual(host.authentication()['status'], 'unknown')

    def test_fixed_git_status_parses_counts_without_exposing_changed_paths(self):
        host = Host(self.repo)
        with mock.patch.object(host, 'run', return_value=(0, '# branch.head main\n# branch.ab +2 -3\n? PRIVATE_FILENAME\n')) as call:
            value = host.git_summary()
        self.assertEqual((value['ahead'], value['behind'], value['dirty']), (2, 3, True))
        self.assertNotIn('PRIVATE_FILENAME', json.dumps(value))
        self.assertNotIn('fetch', call.call_args.args[0])

    def test_database_layers_are_distinct_and_never_query_application_tables(self):
        result = self.workspace.status(); row = next(item for item in result['services'] if item['id'] == 'postgres')
        self.assertEqual(row['status'], 'ready'); self.assertTrue(row['health']['databaseReady'])
        self.assertTrue(row['health']['containerRunning']); self.assertIsNone(row['health']['databaseApplicationConnectivity'])
        self.assertEqual(self.host.calls, [])

    def test_owner_pause_and_travel_survive_new_workspace_without_auto_resume(self):
        self.workspace.action('travel', {'timeoutSeconds': 60})
        restarted = Workspace(self.repo, host=self.host, clock=lambda: self.time)
        self.assertTrue(restarted.lifecycle()['ownerPause']); self.assertEqual(restarted.engine.control()['mode'], 'paused')
        self.assertEqual(self.host.calls, []); self.assertTrue(list(self.workspace.directory.glob('checkpoint-*.json')))

    def test_drain_is_bounded_and_repeated_request_does_not_extend_deadline(self):
        self.workspace.action('drain', {'timeoutSeconds': 30}); first = self.workspace.lifecycle()
        self.time += dt.timedelta(seconds=20)
        self.workspace.action('drain', {'timeoutSeconds': 900}); second = self.workspace.lifecycle()
        self.assertEqual(first['deadline'], second['deadline']); self.assertTrue(second['drain'])
        self.assertTrue(second['ownerPause']); self.assertEqual(second['previousMode'], 'assisted')

    def test_pause_now_and_resume_require_explicit_owner_intent_and_no_ai_start(self):
        self.workspace.action('pause')
        with self.assertRaises(SafetyError): self.workspace.action('resume')
        result = self.workspace.action('resume', {'confirmed': True})
        self.assertFalse(result['aiStarted']); self.assertFalse(self.workspace.lifecycle()['ownerPause'])
        self.assertEqual(self.host.calls, [])

    def test_start_services_never_clears_owner_pause_or_launches_inference(self):
        self.workspace.action('pause')
        result = self.workspace.action('start', {'confirmed': True})
        self.assertFalse(result['aiStarted']); self.assertTrue(self.workspace.lifecycle()['ownerPause'])
        self.assertEqual(self.host.calls, [('launch', 'scripts/dev-all.mjs')])

    def test_unknown_listener_stale_pid_or_cwd_cannot_be_stopped_or_overwritten(self):
        self.stack(); self.host.identities.pop(100)
        with self.assertRaises(SafetyError): self.workspace.action('service', {'serviceId': 'fantasy-stack', 'operation': 'stop', 'confirmed': True})
        with self.assertRaises(SafetyError): self.workspace.action('start', {'confirmed': True})
        self.assertEqual(self.host.calls, [])

    def test_independent_tools_are_observation_only_and_block_shutdown_without_being_killed(self):
        self.host.process(200, '/Applications/Code.app/codex app-server --token=PRIVATE')
        self.host.process(201, '/usr/bin/caffeinate -is')
        result = self.workspace.action('shutdown')
        self.assertFalse(result['shutdown']['ready']); self.assertTrue(any('Independent Codex' in message for message in result['shutdown']['blockers']))
        self.assertNotIn('PRIVATE', json.dumps(result)); self.assertEqual(self.host.calls, [])
        for service in ['independent-codex', 'caffeinate', 'dashboard', 'prisma-studio']:
            with self.assertRaises(SafetyError): self.workspace.action('service', {'serviceId': service, 'operation': 'stop', 'confirmed': True})

    def test_unknown_process_observation_or_corrupt_lifecycle_fails_closed(self):
        self.host.available = False
        self.assertFalse(self.workspace.action('shutdown')['shutdown']['ready'])
        self.workspace.lifecycle_path.write_text('truncated{')
        self.assertTrue(self.workspace.lifecycle()['ownerPause']); self.assertEqual(self.workspace.lifecycle()['purpose'], 'invalid_state')

    def test_deployment_lock_and_backup_or_migration_processes_prevent_service_stop(self):
        self.stack(); lock = self.repo / '.reviewed-data-application-lock'; lock.write_text('owner active')
        with self.assertRaises(SafetyError): self.workspace.action('service', {'serviceId': 'fantasy-stack', 'operation': 'stop', 'confirmed': True})
        self.assertEqual(lock.read_text(), 'owner active'); lock.unlink()
        self.host.process(300, 'pg_dump --dbname=PRIVATE_VALUE')
        with self.assertRaises(SafetyError): self.workspace.action('service', {'serviceId': 'fantasy-stack', 'operation': 'stop', 'confirmed': True})
        self.assertEqual(self.host.calls, [])

    def test_foreign_project_or_wrong_volume_cannot_receive_container_control(self):
        for changes in [{'project': 'another_project'}, {'volumes': ['unrelated_volume']}, {'name': '/other-postgres-1'}]:
            self.host.container_rows[0] = self.host.container('postgres', **changes)
            with self.assertRaises(SafetyError): self.workspace.action('service', {'serviceId': 'postgres', 'operation': 'stop', 'confirmed': True})
        self.assertEqual(self.host.calls, [])

    def test_database_stop_requires_quiesced_dependents_and_observed_clients(self):
        self.stack()
        with self.assertRaises(SafetyError): self.workspace.action('service', {'serviceId': 'postgres', 'operation': 'stop', 'confirmed': True})
        self.host.signal(self.host.identities[100]); self.host.calls.clear()
        self.host.clients = {999}
        with self.assertRaises(SafetyError): self.workspace.action('service', {'serviceId': 'postgres', 'operation': 'stop', 'confirmed': True})
        self.host.clients = None
        with self.assertRaises(SafetyError): self.workspace.action('service', {'serviceId': 'postgres', 'operation': 'stop', 'confirmed': True})
        self.assertEqual(self.host.calls, [])

    def test_verified_container_control_is_fixed_non_destructive_and_fixture_only(self):
        result = self.workspace.action('service', {'serviceId': 'postgres', 'operation': 'stop', 'confirmed': True})
        self.assertEqual(result['status'], 'control_completed')
        self.assertEqual(self.host.calls, [('container', 'stop', 'a' * 64)])
        self.assertFalse((self.repo / '.reviewed-data-application-lock').exists())
        self.assertFalse(any('rm' in call for call in self.host.calls))

    def test_shutdown_defaults_preserve_running_services_and_dashboard(self):
        self.stack(); result = self.workspace.action('shutdown')
        self.assertFalse(result['shutdown']['ready']); self.assertEqual(self.host.calls, [])
        self.assertTrue(self.workspace.lifecycle()['ownerPause'])

    def test_explicit_shutdown_stops_only_verified_fixture_services_and_keeps_dashboard(self):
        self.stack(); result = self.workspace.action('shutdown', {'confirmed': True, 'stopServices': True, 'stopDocker': True})
        self.assertTrue(result['shutdown']['ready']); self.assertEqual(self.host.calls[0], ('signal', 100))
        self.assertEqual(len(self.host.calls), 3); self.assertTrue(result['shutdown']['finalInstruction'].startswith('Use Apple menu'))
        self.assertFalse(any('shutdown' in call for call in self.host.calls))

    def test_pending_verified_push_prevents_ready_and_preserves_checkpoint(self):
        state = self.workspace.engine.state(); state['tasks']['TASK'] = {'push_pending': True, 'worktree_path': '/fixture/preserved', 'attempt_count': 2}
        self.workspace.engine.save(state); result = self.workspace.action('shutdown')
        self.assertFalse(result['shutdown']['ready']); self.assertEqual(self.workspace.engine.state()['tasks']['TASK']['attempt_count'], 2)

    def test_emergency_targets_only_owned_execution_and_requires_acknowledged_resume(self):
        identity = self.host.process(500, 'codex exec harmless-fixture')
        atomic_json(self.workspace.engine.run_path, {'run_id': 'fixture', 'child': identity})
        self.workspace.action('emergency'); self.assertIn(('cancel', 500), self.host.calls)
        with self.assertRaises(SafetyError): self.workspace.action('resume', {'confirmed': True})
        self.workspace.action('resume', {'confirmed': True, 'acknowledgeStop': True})

    def test_agent_control_shell_and_unknown_service_requests_are_refused(self):
        with mock.patch.dict(os.environ, {'AUTOMATION_AGENT_CONTEXT': '1'}):
            with self.assertRaises(SafetyError): self.workspace.action('pause')
        for payload in [{'serviceId': 'shell', 'operation': 'stop'}, {'serviceId': 'postgres', 'operation': 'rm'}]:
            with self.assertRaises(SafetyError): self.workspace.action('service', payload)

    def test_health_collection_filters_private_payload_and_retains_degraded_semantics(self):
        import io
        body = {'status': 'degraded', 'application': 'available', 'database': 'connected',
                'privateRows': 'DO_NOT_RETURN', 'workers': {'draftState': 'HEALTHY', 'gameplayState': 'HEALTHY', 'data': 'HEALTHY', 'raw': 'PRIVATE'}}
        response = io.BytesIO(json.dumps(body).encode()); response.status = 503
        with mock.patch('workspace.urllib.request.urlopen', return_value=response):
            value = Host(self.repo).health()
        self.assertEqual(value['status'], 'degraded'); self.assertEqual(value['database'], 'connected')
        self.assertNotIn('PRIVATE', json.dumps(value)); self.assertNotIn('DO_NOT_RETURN', json.dumps(value))


if __name__ == '__main__': unittest.main()
