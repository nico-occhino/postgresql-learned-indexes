import unittest

from native.dli.experiments.dli_best_allocation import proportional_control


class ProportionalControlTest(unittest.TestCase):
    def test_live_quota_whole_slots_and_buffer(self):
        records = [3, [[1, 0, 13, 10, 0.], [1, 1, 6, 10, 1.],
                       [2, 0, 7, 20, 0.], [2, 1, 20, 20, 2.]]]
        census = {"buffer_slots": 3, "buffer_live": 2, "levels": [
            {"level": 1, "buckets": [{"bucket": 0, "slots": 13, "live": 8},
                                     {"bucket": 1, "slots": 6, "live": 2}]},
            {"level": 2, "buckets": [{"bucket": 0, "slots": 7, "live": 7},
                                     {"bucket": 1, "slots": 20, "live": 13}]}]}
        self.assertEqual(proportional_control(18, records, census),
                         ([[0, 0, 3], [1, 1, 6], [2, 1, 20]], 17))
        self.assertEqual(proportional_control(21, records, census),
                         ([[0, 0, 3], [1, 1, 6], [1, 0, 13], [2, 1, 20]], 25))
        records[1][0][3] = 9
        with self.assertRaisesRegex(ValueError, "population"):
            proportional_control(18, records, census)
