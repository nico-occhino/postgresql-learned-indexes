import unittest

from a11_acceptance import compare


class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        rows = {t: {'latency': float(t)} for t in range(1, 21)}
        self.data = {('W1', 'CLI'): rows, ('W1', 'HNSW'): rows}
        self.ref = {
            'arms': {
                'W1/CLI': {'attained': 20, 'batches': 20},
                'W1/HNSW': {'attained': 20, 'batches': 20},
            },
            'comparisons': [{
                'workload': 'W1', 'X': 'CLI', 'Y': 'HNSW',
                'batches': list(range(1, 21)), 'attained_both': 20,
                'attained_share': 1.0, 'resamples_not_reached': 0,
                'per_batch': {str(t): {'X': float(t), 'Y': float(t)}
                              for t in range(1, 21)},
            }],
        }
        self.numerical = {'status': 'AGREE', 'checks': 66}

    def test_complete_match(self):
        result = compare(self.data, self.ref, self.numerical)
        self.assertEqual(result['status'], 'AGREE')
        self.assertEqual(result['per_batch_medians_checked'], 40)

    def test_per_batch_mismatch_is_rejected(self):
        self.ref['comparisons'][0]['per_batch']['3']['X'] = 999.0
        result = compare(self.data, self.ref, self.numerical)
        self.assertEqual(result['status'], 'DISAGREE')
        self.assertIn('batch 3 X', result['issues'][0])

    def test_missing_batch_is_rejected(self):
        self.data[('W1', 'CLI')].pop(20)
        result = compare(self.data, self.ref, self.numerical)
        self.assertEqual(result['status'], 'DISAGREE')


if __name__ == '__main__':
    unittest.main()
