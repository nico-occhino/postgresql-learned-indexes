import os, pathlib, subprocess, tempfile, unittest

SCRIPT = pathlib.Path(__file__).parents[1] / 'native/dli/experiments/task43_pbsdsh_worker.sh'

class WorkerTests(unittest.TestCase):
    def run_worker(self, directory, host, command):
        env = os.environ.copy(); env.pop('LOGNAME', None)
        return subprocess.run(['bash', str(SCRIPT), directory, host, *command], env=env, capture_output=True)

    def test_bare_environment_and_failure_are_recorded(self):
        host = subprocess.check_output(['hostname', '-s'], text=True).strip()
        with tempfile.TemporaryDirectory() as d:
            run = self.run_worker(d, host, ['bash', '-c', 'test -n "$LOGNAME" || exit 8; exit 7'])
            self.assertEqual(run.returncode, 7)
            self.assertIn('status=7', (pathlib.Path(d)/(host+'.log')).read_text())
            self.assertEqual(run.stdout, b'')

    def test_wrong_host_does_not_run_command(self):
        with tempfile.TemporaryDirectory() as d:
            marker = pathlib.Path(d)/'ran'
            run = self.run_worker(d, 'other.invalid', ['touch', str(marker)])
            self.assertEqual(run.returncode, 65)
            self.assertFalse(marker.exists())
            self.assertIn('host mismatch', (pathlib.Path(d)/'other.invalid.log').read_text())

if __name__ == '__main__': unittest.main()
