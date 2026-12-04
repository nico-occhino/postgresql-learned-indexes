import unittest
from native.dli.experiments.task43_pbs_nodes import leader_slots

class LeaderTests(unittest.TestCase):
    def test_selects_first_pbs_rank_per_host_in_nodefile_order(self):
        self.assertEqual(leader_slots('node-b\nnode-b\nnode-a\nnode-a\n', 2),
                         [('node-b', 0), ('node-a', 2)])

    def test_rejects_bad_allocation_before_launch(self):
        with self.assertRaises(ValueError):
            leader_slots('node-a\nnode-a\nnode-b\n', 2)

if __name__ == '__main__': unittest.main()
