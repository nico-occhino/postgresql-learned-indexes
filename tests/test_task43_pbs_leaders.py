import unittest
from native.dli.experiments.task43_pbs_nodes import leader_slots, worker_commands

class LeaderTests(unittest.TestCase):
    def test_selects_first_pbs_rank_per_host_in_nodefile_order(self):
        self.assertEqual(leader_slots('node-b\nnode-b\nnode-a\nnode-a\n', 2),
                         [('node-b', 0), ('node-a', 2)])

    def test_rejects_bad_allocation_before_launch(self):
        with self.assertRaises(ValueError):
            leader_slots('node-a\nnode-a\nnode-b\n', 2)

    def test_worker_commands_have_separator_and_one_rank_per_host(self):
        commands = worker_commands('node-b\nnode-b\nnode-a\nnode-a\n', 2,
                                   '/stage/worker.sh', '/stage/logs', ['/stage/server', 'start'])
        self.assertEqual(commands[0], ['pbsdsh', '-n', '0', '--', '/bin/bash',
                                      '/stage/worker.sh', '/stage/logs', 'node-b', '/stage/server', 'start'])
        self.assertEqual(commands[1][2], '2')
        self.assertEqual(commands[1][7], 'node-a')

    def test_rejects_relative_paths_and_empty_command(self):
        for worker, logs, cmd in [('worker.sh', '/logs', ['server']),
                                  ('/worker.sh', 'logs', ['server']), ('/worker.sh', '/logs', [])]:
            with self.assertRaises(ValueError):
                worker_commands('node-a\n', 1, worker, logs, cmd)

if __name__ == '__main__': unittest.main()
