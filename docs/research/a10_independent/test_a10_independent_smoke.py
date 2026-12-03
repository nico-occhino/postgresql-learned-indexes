import unittest
import numpy as np
from a10_independent_smoke import crossing, transition, compare

class KnownAnswers(unittest.TestCase):
    def test_interpolation(self): self.assertAlmostEqual(crossing([.8,1.],[10,30])[0],20)
    def test_not_attained(self): self.assertIsNone(crossing([.1,.8],[10,20])[0])
    def test_upper_bound(self): self.assertEqual(crossing([.91,1.],[10,20]),(10.,0,True))
    def test_exact_plan_switch(self):
        a={1:{'scored_total':100,'filtered_exact_plans':0,'widened':0}}
        b={1:{'scored_total':80,'filtered_exact_plans':1,'widened':0}}
        self.assertEqual(transition('S-LMI4',a,b,(32,64,100),True),(True,[('plan_switch',1)]))
    def test_widening_restart(self):
        a={1:{'scored_total':100,'filtered_route':{'exact_members':0,'widenings':1}}}
        b={1:{'scored_total':90,'filtered_route':{'exact_members':0,'widenings':0}}}
        self.assertEqual(transition('E1',a,b,(1000,2000,10000),True),(True,[('widening_restart',1)]))
    def test_unexplained_drop(self):
        a={1:{'scored_total':100,'filtered_exact_plans':0,'widened':0}}
        b={1:{'scored_total':80,'filtered_exact_plans':0,'widened':0}}
        self.assertFalse(transition('S-LMI4',a,b,(32,64,100),True)[0])
    def test_hnsw_no_exception(self):
        self.assertFalse(transition('HNSW',{1:{'scored_total':100}},{1:{'scored_total':90}},(30,45,100),True)[0])
    def test_identical_arms(self):
        p={'ids':[0,1], 'k_eff':30, 'recall':np.array([[.8,.8],[1.,1.]]), 'work':np.array([[10.,10.],[30.,30.]]), 'budgets':[1,2], 'W':20.,'idx':1,'upper':False,'latency':np.array([10.,10.]),'bracket_transition':False}
        result=compare({('val_ind_1',1):p},{('val_ind_1',1):p},'F-B')
        self.assertEqual((result['R'],result['ci95'],result['decision']),(1.0,[1.0,1.0],'equivalent'))
    def test_nonattainment(self):
        p={'ids':[0], 'recall':np.array([[.1],[.8]]), 'work':np.array([[10.],[30.]]), 'W':None}
        self.assertEqual(compare({('val_ind_1',1):p},{('val_ind_1',1):p},'F-A')['decision'],'not attained')
    def test_both_first_point_bounds_are_not_decidable(self):
        p={'ids':[0,1], 'k_eff':30, 'recall':np.array([[1.,1.],[1.,1.]]), 'work':np.array([[10.,10.],[20.,20.]]), 'budgets':[1,2], 'W':10.,'idx':0,'upper':True,'latency':np.array([10.,10.]),'bracket_transition':False}
        result=compare({('val_ind_1',1):p},{('val_ind_1',1):p},'F-B')
        self.assertEqual(result['decision'],'not decidable (upper bound)')
    def test_bootstrap_drops_whole_nonattaining_draw(self):
        p={'ids':[0,1], 'k_eff':30, 'recall':np.array([[.5,.5],[.8,1.]]), 'work':np.array([[10.,10.],[20.,20.]]), 'budgets':[1,2], 'W':20.,'idx':1,'upper':False,'latency':np.array([10.,10.]),'bracket_transition':False}
        result=compare({('val_ind_1',1):p},{('val_ind_1',1):p},'F-B')
        draws=np.random.default_rng(20261204).integers(0,2,size=(10000,2))
        self.assertEqual(result['resamples_not_reached'],int(((draws==0).all(axis=1)).sum()))
        self.assertEqual(result['R'],1.0)

if __name__=='__main__': unittest.main()
