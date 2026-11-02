import importlib.util
import json
from pathlib import Path
import unittest
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('baseline02', ROOT / 'baseline' / 'run_baseline_02.py')
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)

class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.cfg = json.loads((ROOT / 'experiments' / 'synthetic_10k.json').read_text(encoding='utf-8-sig'))

    def test_reproducibility_and_shape(self):
        a, q = b.make_data(self.cfg)
        a2, q2 = b.make_data(self.cfg)
        self.assertEqual(a.shape, (10000, 128))
        self.assertEqual(q.shape, (100, 128))
        self.assertEqual(a.dtype, np.float32)
        self.assertTrue(np.isfinite(a).all())
        self.assertTrue((np.linalg.norm(a, axis=1) > 0).all())
        self.assertTrue((np.linalg.norm(q, axis=1) > 0).all())
        self.assertEqual(b.digest(a), b.digest(a2))
        self.assertEqual(b.digest(q), b.digest(q2))
        self.assertNotEqual(b.digest(a[:100]), b.digest(q))

    def test_recall(self):
        self.assertEqual(b.recall([1,2,3], [3,2,2], 3), 2 / 3)
        self.assertEqual(b.recall([1,2], [], 2), 0)

    def test_config_bounds(self):
        b.validate_config(self.cfg)
        for key, value in [('ivfflat_probes', [101]), ('hnsw_ef_search', [0]), ('dimensions', 2001), ('k', 10001)]:
            c = dict(self.cfg); c[key] = value
            with self.assertRaises(ValueError): b.validate_config(c)

    def test_plan_guard(self):
        exact = {'Plan': {'Node Type': 'Limit', 'Plans': [{'Node Type':'Seq Scan','Relation Name':'exact_vectors'}]}}
        b.check_plan(exact, 'exact', None)
        with self.assertRaises(RuntimeError): b.check_plan(exact, 'hnsw', 'hnsw_cosine')
        index = {'Plan': {'Node Type':'Index Scan','Index Name':'hnsw_cosine'}}
        b.check_plan(index, 'hnsw', 'hnsw_cosine')
        with self.assertRaises(RuntimeError): b.check_plan(index, 'exact', None)

if __name__ == '__main__': unittest.main()
