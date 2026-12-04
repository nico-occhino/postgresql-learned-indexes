import unittest
from boundary_summary import summarize

class SummaryTests(unittest.TestCase):
    def test_incomplete_and_duplicate_cells_remain_visible(self):
        tie={'selection_flips':True,'budget':30}
        x={'runs':[{'identity':{'study':'A12'},'groups':1,'exact_boundary_cells':[tie]},
                   {'identity':{'study':'A8'},'groups':0,'exact_boundary_cells':[]}],
           'errors':[{'identity':{'study':'A9'},'error':'missing'}]}
        r=summarize(x)
        self.assertEqual(r['status'],'incomplete')
        self.assertEqual(r['errors_or_empty_entries'],2)
        self.assertEqual(r['exact_boundary_counts_by_study'],{'A12':1})
        self.assertEqual(r['selection_flip_counts_by_study'],{'A12':1})

if __name__ == '__main__':unittest.main()
