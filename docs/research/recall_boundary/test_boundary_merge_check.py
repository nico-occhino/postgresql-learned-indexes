import unittest
from boundary_merge_check import identity, verify

class MergeTests(unittest.TestCase):
    def test_only_resolves_documented_failed_entry(self):
        run={'dir':'$ROOT/x/run','workload':'W1','arm':'E1','seed':1}
        ident=identity('A8',run)
        original={'runs':[],'errors':[{'identity':ident,'error':'no rows'}]}
        supplement={'runs':[{'identity':ident,'groups':20,'exact_boundary_cells':[]}],'errors':[]}
        result=verify({'A8':[run]},original,supplement)
        self.assertEqual(result['status'],'manifest group coverage passed')
        self.assertEqual(len(result['resolved_original_errors']),1)
        with self.assertRaises(ValueError):
            verify({'A8':[run]},{'runs':supplement['runs'],'errors':[]},supplement)

    def test_partial_run_is_not_accepted_as_complete(self):
        run={'dir':'$ROOT/x/run','workload':'W1','arm':'E1','seed':1}
        ident=identity('A8',run)
        original={'runs':[{'identity':ident,'groups':19,'exact_boundary_cells':[]}],'errors':[]}
        result=verify({'A8':[run]},original,{'runs':[],'errors':[]})
        self.assertEqual(result['status'],'incomplete')
        self.assertEqual(result['incomplete'][0]['observed'],19)

if __name__ == '__main__':unittest.main()
