import unittest
from native.dli.experiments.task43_g1 import require_eligible, verified_filtered_recall

class EligibilityTests(unittest.TestCase):
    def test_one_based_payload_and_live_set(self):
        require_eligible([1,3], {1,2,3}, [0,500,29], 30)
        require_eligible([], set(), [], 0)

    def test_rejects_dead_filtered_out_of_range_and_duplicate_ids(self):
        for ids,live,payload,threshold in [([1],{2},[0,0],1), ([2],{2},[0,30],30),
                                           ([3],{3},[0,0],1), ([1,1],{1},[0],1),
                                           ([0],{0},[0],1)]:
            with self.assertRaises(ValueError):
                require_eligible(ids,live,payload,threshold)

    def test_rejects_malformed_threshold_and_payload(self):
        for payload,threshold in [([True],1), ([10000],1), ([-1],1), ([0],True), ([0],10001)]:
            with self.assertRaises(ValueError):
                require_eligible([1],{1},payload,threshold)

    def test_scoring_fails_before_counting_ineligible_hits(self):
        self.assertEqual(verified_filtered_recall([1], [1,2], 2, {1,2}, [0,0], 1)['hits'], 1)
        with self.assertRaises(ValueError):
            verified_filtered_recall([1], [1,2], 2, {2}, [0,0], 1)

if __name__ == '__main__': unittest.main()
