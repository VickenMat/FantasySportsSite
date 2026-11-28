"""Disruptive recovery is fake-host only; no live service or model execution."""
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
sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import Engine, SafetyError, atomic_json, now, stamp
from workspace import Workspace
from test_workspace import FakeHost
import service_recovery as recovery


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.repo = Path(self.temp.name).resolve()
        subprocess.run(['/usr/bin/git','init','--quiet'],cwd=self.repo,check=True)
        (self.repo/'docs/automation').mkdir(parents=True)
        atomic_json(self.repo/'docs/automation/TASK_QUEUE.json',{'version':1,'mode':'assisted','max_specialists':3,'tasks':[]})
        atomic_json(self.repo/'docs/automation/APPROVAL_QUEUE.json',{'version':1,'approvals':[]})
        self.host=FakeHost(self.repo); self.at=now(); self.workspace=Workspace(self.repo,host=self.host,clock=lambda:self.at)
        self.engine=self.workspace.engine
        self.host.database_activity=mock.Mock(return_value=0)
        self.host.process(100,'node scripts/dev-all.mjs')
        (self.repo/'.dev-stack-lock').mkdir();(self.repo/'.dev-stack-lock/owner').write_text('100')
        self.host.health_value['workers']['draft-timer']='STOPPED'
        self.environment=mock.patch.dict(os.environ,{'AUTOMATION_AGENT_CONTEXT':'0'});self.environment.start()
        self.grant=mock.patch('service_recovery._authority',return_value=True);self.grant.start()

    def tearDown(self):self.grant.stop();self.environment.stop();self.temp.cleanup()
    def run_recovery(self):return recovery.run(self.engine,'draft-timer',workspace=self.workspace,clock=lambda:self.at)
    def fake_service(self,*args,**kwargs):
        self.host.calls.append(('supervisor-control',args));self.host.health_value['workers']['draft-timer']='HEALTHY'
        self.host.process(101,'node src/workers/draft-timer.ts',100)

    def test_no_expanded_authority_means_no_attempt_or_control(self):
        with mock.patch('service_recovery._authority',side_effect=SafetyError('inactive')):
            with self.assertRaises(SafetyError):self.run_recovery()
        self.assertEqual(self.host.calls,[]);self.assertFalse(recovery._directory(self.engine).exists())

    def test_supported_absent_child_only_uses_supervisor_and_records_both_receipts(self):
        with mock.patch.object(self.workspace,'_service',side_effect=self.fake_service) as operator:
            result=self.run_recovery()
        self.assertEqual(operator.call_args.args,('fantasy-stack','restart',True))
        self.assertTrue(callable(operator.call_args.kwargs['pre_dispatch']))
        self.assertEqual(result['outcome'],'RECOVERED');self.assertFalse(result['databaseRestarted']);self.assertFalse(result['modelsStarted'])
        self.assertEqual(len(list(recovery._directory(self.engine).glob('*.attempt.json'))),1)
        self.assertEqual(len(list(recovery._directory(self.engine).glob('*.result.json'))),1)

    def test_degraded_or_stale_is_not_a_crash(self):
        for state in ['DEGRADED','STALE','HEALTHY',None]:
            self.host.health_value['workers']['draft-timer']=state
            with self.assertRaises(SafetyError):self.run_recovery()
        self.assertEqual(self.host.calls,[])

    def test_still_present_worker_cannot_be_classified_crashed(self):
        self.host.process(101,'node src/workers/draft-timer.ts',100)
        with self.assertRaises(SafetyError):self.run_recovery()

    def test_unknown_or_dead_supervisor_cannot_be_adopted(self):
        self.host.identities.pop(100)
        with self.assertRaises(SafetyError):self.run_recovery()
        with self.assertRaises(SafetyError):recovery.run(self.engine,'fantasy-stack',workspace=self.workspace)
        self.assertEqual(self.host.calls,[])

    def test_pause_travel_emergency_block_without_override(self):
        for purpose in ['pause','travel','emergency']:
            self.workspace._pause(purpose)
            with self.assertRaises(SafetyError):self.run_recovery()
        self.assertEqual(self.host.calls,[])

    def test_database_clients_maintenance_deploy_lock_and_unknown_dependency_block(self):
        self.host.clients={123}
        with self.assertRaises(SafetyError):self.run_recovery()
        self.host.clients=set();self.host.process(200,'pg_dump fixture')
        with self.assertRaises(SafetyError):self.run_recovery()
        self.host.rows.pop(200);(self.repo/'.reviewed-data-application-lock').write_text('owned elsewhere')
        with self.assertRaises(SafetyError):self.run_recovery()
        self.assertEqual((self.repo/'.reviewed-data-application-lock').read_text(),'owned elsewhere')
        (self.repo/'.reviewed-data-application-lock').unlink();self.host.ready=False
        with self.assertRaises(SafetyError):self.run_recovery()
        self.assertEqual(self.host.calls,[])

    def test_forbidden_targets_and_specialist_context_never_dispatch(self):
        for target in ['postgres','docker','vscode','prisma-studio','anything; rm']:
            with self.assertRaises(SafetyError):recovery.run(self.engine,target,workspace=self.workspace)
        with mock.patch.dict(os.environ,{'AUTOMATION_AGENT_CONTEXT':'1'}):
            with self.assertRaises(SafetyError):self.run_recovery()

    def test_failed_attempt_counts_and_cooldown_cannot_be_evaded(self):
        with mock.patch.object(self.workspace,'_service',side_effect=SafetyError('private failure')):
            result=self.run_recovery()
        self.assertEqual(result['outcome'],'FAILED')
        with self.assertRaisesRegex(SafetyError,'COOLDOWN'):self.run_recovery()
        self.at+=dt.timedelta(seconds=1801)
        with mock.patch.object(self.workspace,'_service',side_effect=SafetyError('private failure')):self.run_recovery()
        self.at+=dt.timedelta(seconds=1801)
        with self.assertRaisesRegex(SafetyError,'ROLLING_ATTEMPT_LIMIT'):self.run_recovery()
        self.assertEqual(len(recovery._attempts(self.engine)),2)
        self.assertNotIn('private failure', ''.join(p.read_text()for p in recovery._directory(self.engine).iterdir()))

    def test_failed_posthealth_is_not_success(self):
        with mock.patch.object(self.workspace,'_service'),mock.patch('service_recovery.time.sleep'):
            result=self.run_recovery()
        self.assertFalse(result['verifiedHealthy']);self.assertTrue(result['interventionRequired'])

    def test_immutable_receipt_and_corrupt_history_fail_closed(self):
        directory=recovery._directory(self.engine);directory.mkdir(parents=True)
        path=directory/('a'*32+'.attempt.json');path.write_text('{bad')
        with self.assertRaises(SafetyError):self.run_recovery()
        with self.assertRaises(FileExistsError):recovery._write(path,{'replacement':True})
        self.assertEqual(path.read_text(),'{bad')

    def test_pause_after_snapshot_prevents_signal_and_consumes_failed_attempt(self):
        original = self.workspace._snapshot; calls = 0
        def snapshot():
            nonlocal calls
            value = original(); calls += 1
            if calls == 3:
                atomic_json(self.engine.control_path, {'version':1,'mode':'emergency_stop'})
            return value
        with mock.patch.object(self.workspace, '_snapshot', side_effect=snapshot):
            result = self.run_recovery()
        self.assertEqual(result['outcome'], 'FAILED'); self.assertEqual(self.host.calls, [])
        self.assertEqual(len(recovery._attempts(self.engine)), 1)

    def test_pause_between_stop_and_start_prevents_relaunch(self):
        original = self.host.signal
        def signal(identity):
            original(identity)
            atomic_json(self.engine.control_path, {'version':1,'mode':'emergency_stop'})
        with mock.patch.object(self.host,'signal',side_effect=signal):
            result=self.run_recovery()
        self.assertEqual(result['outcome'],'FAILED')
        self.assertEqual(self.host.calls,[('signal',100)])
        self.assertEqual(self.engine.control()['mode'],'emergency_stop')

    def test_active_or_unknown_transaction_metadata_blocks_recovery(self):
        for value in [1, None, -1, True]:
            self.host.database_activity.return_value = value
            with self.assertRaisesRegex(SafetyError, 'ACTIVE_OR_UNKNOWN_DATABASE_TRANSACTION'):
                self.run_recovery()
        self.assertEqual(self.host.calls, [])

    def test_transaction_appearing_after_snapshot_blocks_signal(self):
        self.host.database_activity.side_effect = [0, 0, 1]
        result = self.run_recovery()
        self.assertEqual(result['outcome'], 'FAILED')
        self.assertEqual(self.host.calls, [])
        self.assertEqual(len(recovery._attempts(self.engine)), 1)

    def test_fixed_transaction_probe_has_no_credentials_or_operational_table_queries(self):
        del self.host.database_activity
        self.host.docker = '/fixture/docker'
        self.host.run = mock.Mock(return_value=(0, '0\n'))
        snapshot = self.workspace._snapshot()
        self.assertEqual(recovery._database_activity(self.workspace, snapshot), 0)
        arguments = self.host.run.call_args.args[0]
        self.assertEqual(arguments[:3], ['/fixture/docker','exec','a'*64])
        self.assertIn('BEGIN READ ONLY;', arguments[-1]); self.assertIn('pg_stat_activity',arguments[-1])
        self.assertNotIn('PASSWORD',' '.join(arguments))
        self.host.run.return_value=(0,'unrecognized private output')
        self.assertIsNone(recovery._database_activity(self.workspace,snapshot))

    def test_status_no_write_and_no_recovery(self):
        with mock.patch('service_recovery.Workspace',return_value=self.workspace):result=recovery.status(self.engine)
        self.assertTrue(next(v for v in result['eligibleTargets']if v['serviceId']=='draft-timer')['eligible'])
        self.assertFalse(result['recoveryPerformed']);self.assertFalse(recovery._directory(self.engine).exists());self.assertEqual(self.host.calls,[])

if __name__=='__main__':unittest.main()
