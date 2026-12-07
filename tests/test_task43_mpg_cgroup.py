import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from native.dli.experiments.task43_mpg_cgroup import discover,verify_binding
from native.dli.experiments.run_memory_eval import Sampler


def v1(path,limit=100,swap=100):
    path.mkdir(parents=True,exist_ok=True)
    for name,value in {'memory.usage_in_bytes':40,'memory.limit_in_bytes':limit,
                       'memory.memsw.limit_in_bytes':swap,
                       'memory.stat':'total_rss 10\ntotal_cache 30\ntotal_shmem 5\n'}.items():
        (path/name).write_text(str(value))


class JobCgroupBindingTests(unittest.TestCase):
    def test_v1_resolve_job_ancestor_and_verify_same_bind(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);cgroot=root/'cgroup';job=cgroot/'memory/torque/job';leaf=job/'task'
            v1(job);v1(leaf,1000,1000)
            membership=root/'membership';membership.write_text('5:memory:/torque/job/task\n')
            directory,proof=discover(100,membership,cgroot)
            self.assertEqual(directory,job)
            self.assertEqual(verify_binding(job,proof,100)['memory_limit_bytes'],100)
            self.assertTrue(proof['limit_verified'])

    def test_other_directory_with_same_limit_rejected(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);cgroot=root/'cgroup';job=cgroot/'memory/job';other=cgroot/'memory/other'
            v1(job);v1(other)
            membership=root/'membership';membership.write_text('5:memory:/job\n')
            _,proof=discover(100,membership,cgroot)
            with self.assertRaisesRegex(ValueError,'not the verified'):
                verify_binding(other,proof,100)

    def test_changed_limit_or_swap_rejected(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);cgroot=root/'cgroup';job=cgroot/'memory/job';v1(job)
            membership=root/'membership';membership.write_text('5:memory:/job\n')
            _,proof=discover(100,membership,cgroot)
            (job/'memory.memsw.limit_in_bytes').write_text('200')
            with self.assertRaisesRegex(ValueError,'swap cap'):
                verify_binding(job,proof,100)

    def test_v2_bind_and_wrong_request_rejected(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);cgroot=root/'cgroup';job=cgroot/'job';job.mkdir(parents=True)
            for key,value in {'memory.current':40,'memory.max':100,'memory.swap.max':0,
                              'memory.stat':'anon 10\nfile 30\nshmem 5\n'}.items():
                (job/key).write_text(str(value))
            membership=root/'membership';membership.write_text('0::/job\n')
            _,proof=discover(100,membership,cgroot)
            self.assertEqual(verify_binding(job,json.loads(json.dumps(proof)),100)['version'],2)
            with self.assertRaisesRegex(ValueError,'request mismatch'):
                verify_binding(job,proof,101)

    def test_missing_controller_fails_closed(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);membership=root/'membership';membership.write_text('5:memory:/job\n')
            with self.assertRaisesRegex(RuntimeError,'not found'):
                discover(100,membership,root/'unmounted')

    def test_sampler_read_error_cannot_be_accepted_as_zero_peak(self):
        sampler=Sampler(Path('/unused'))
        with patch.object(Sampler,'read',side_effect=OSError('counter unavailable')):
            sampler.run()
        with self.assertRaisesRegex(RuntimeError,'memory sampler failed'):
            sampler.take()
