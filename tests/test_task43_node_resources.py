import socket
import tempfile
from pathlib import Path
import unittest

from native.dli.experiments.task43_node_resources import (
    job_ports, local_scratch, numeric_job_id, require_free_ports,
)


class NodeResourcesTests(unittest.TestCase):
    def test_numeric_job_and_unique_ports(self):
        self.assertEqual(numeric_job_id('26296594.pbs-m1.metacentrum.cz'), 26296594)
        self.assertNotEqual(job_ports('26296594.pbs-m1'), job_ports('26296595.pbs-m1'))
        with self.assertRaises(ValueError):
            numeric_job_id('job_26296594')

    def test_each_node_discovers_its_own_scratch_variant(self):
        with tempfile.TemporaryDirectory() as name:
            roots = [Path(name) / 'scratch.ssd', Path(name) / 'scratch' / 'local.ssd']
            target = roots[1] / 'researcher' / 'job_123'
            target.mkdir(parents=True)
            self.assertEqual(local_scratch('123.pbs', user='researcher', roots=roots), target)
            with self.assertRaises(FileNotFoundError):
                local_scratch('124.pbs', user='researcher', roots=roots)

    def test_real_pbs_server_suffix_and_ambiguity(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name) / 'local.ssd'
            target = root / 'researcher' / 'job_123.pbs-m1'
            target.mkdir(parents=True)
            self.assertEqual(local_scratch('123.pbs-m1.metacentrum.cz', user='researcher', roots=[root]), target)
            (root / 'researcher' / 'job_123').mkdir()
            with self.assertRaises(FileNotFoundError):
                local_scratch('123.pbs-m1.metacentrum.cz', user='researcher', roots=[root])

    def test_port_collision_is_a_gate(self):
        with socket.socket() as occupied:
            occupied.bind(('0.0.0.0', 0))
            with self.assertRaises(OSError):
                require_free_ports({'postgres': occupied.getsockname()[1]})


if __name__ == '__main__':
    unittest.main()
