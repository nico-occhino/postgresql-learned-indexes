import pathlib, subprocess, tempfile, unittest
from native.dli.experiments.task43_pbs_bootstrap_gate import run_gate

class BootstrapGateTests(unittest.TestCase):
    def test_requires_fresh_logs_and_both_hosts(self):
        calls=[]
        def fake(cmd, **kwargs):
            calls.append(cmd); host=cmd[7]
            (pathlib.Path(cmd[6])/(host+'.log')).write_text(
                'worker host verified: '+host+'\n'+host+'\nworker finished with status=0\n')
            return subprocess.CompletedProcess(cmd, 0)
        with tempfile.TemporaryDirectory() as d:
            logs=str(pathlib.Path(d)/'logs')
            result=run_gate('a\n'*8+'b\n'*8,'/stage/worker.sh',logs,runner=fake)
            self.assertTrue(result['pass']); self.assertEqual(len(calls),2)
            with self.assertRaises(FileExistsError):
                run_gate('a\n'*8+'b\n'*8,'/stage/worker.sh',logs,runner=fake)

    def test_missing_peer_log_fails(self):
        def fake(cmd, **kwargs): return subprocess.CompletedProcess(cmd, 0)
        with tempfile.TemporaryDirectory() as d:
            result=run_gate('a\n'*8+'b\n'*8,'/stage/worker.sh',str(pathlib.Path(d)/'logs'),runner=fake)
            self.assertFalse(result['pass'])
            self.assertTrue(all(not r['log_present'] for r in result['workers']))

if __name__ == '__main__': unittest.main()
