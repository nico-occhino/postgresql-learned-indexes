import unittest
from pg_secondary_extract import capped, reduce_cell, released


class Extraction(unittest.TestCase):
    def test_grid(self):
        rows = [dict(batch=1,arm='hnsw',query=0,budget=k,k_eff=30,recall30_g1=27,scored_total=50000,
                     client_elapsed_ns=100) for k in released.SENS_GRIDS['hnsw']]
        cell = reduce_cell(rows,'hnsw','dpg',{1},1)
        self.assertEqual(cell['at_50k']['mean'],.9)
        self.assertEqual(cell['service']['qps'],1e7)
        for bad in [rows[:-1],rows+rows[:1],rows[1:]+[dict(rows[0],arm='cli')]]:
            with self.assertRaises(ValueError):
                reduce_cell(bad,'hnsw','dpg',{1},1)

    def test_caps(self):
        rows = [dict(arm='cli',knob=1000,consistent=True,client_ns=1000,recall30_g1=30,
                     query=0,**{'pass':p}) for p in (1,2,3)]
        self.assertEqual(capped(rows,'cli',1000,1)[1]['recall'],1)
        for bad in [rows[:-1],rows+rows[:1]]:
            with self.assertRaises(ValueError):
                capped(bad,'cli',1000,1)
