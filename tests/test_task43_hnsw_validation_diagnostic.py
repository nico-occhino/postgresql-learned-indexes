import unittest
import numpy as np
from native.dli.experiments.hnsw_validation_diagnostic import plan_vectors, stop_reason, validation_sets
from native.dli.experiments.task43_copy import copy_chunks


class ValidationDiagnosticTests(unittest.TestCase):
    def test_plan_prefix_fixes_real_diagnostic_shape_failure(self):
        corpus=np.ones((10,3),dtype='<f2')
        with self.assertRaisesRegex(ValueError,'payload and corpus sizes differ'):
            list(copy_chunks([1],corpus,[0,1],[0,1]))
        self.assertTrue(list(copy_chunks([1],plan_vectors(corpus,2),[0,1],[0,1])))
        self.assertEqual(len(corpus),10)

    def test_all_registered_sets_without_dropped_w2_cell(self):
        self.assertEqual(len(validation_sets('W1')),8)
        self.assertEqual(len(validation_sets('W2')),5)
        self.assertIn('val_cor_0.01',validation_sets('W1'))
        self.assertNotIn('val_ind_0.003',validation_sets('W2'))
        self.assertTrue(all(x.startswith('val_') for w in ('W1','W2') for x in validation_sets(w)))

    def test_stop_reason_uses_native_branch_evidence(self):
        self.assertEqual(stop_reason(100,100,(100,0,0,0,0)),'cap')
        self.assertEqual(stop_reason(90,100,(90,10,0,0,1)),'exhaustion')
        self.assertEqual(stop_reason(90,100,(90,0,1,0,1)),'limit')
        self.assertEqual(stop_reason(90,100,(90,0,0,1,1)),'limit')
        with self.assertRaisesRegex(ValueError,'unexplained'):
            stop_reason(90,100,(90,0,0,0,0))
