import json, tempfile, unittest
from pathlib import Path
from native.dli.experiments.validate_r3_validation import validate_cleanup_audits

class ValidatorTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.dir=Path(self.tmp.name)
        self.plan={'batches':[{'index':0,'deletes':0,'live_count':10}, {'index':1,'deletes':2,'live_count':10}]}
        self.expected={('e1',b['index']):b for b in self.plan['batches']}
        self.good={'arm':'e1','batch':1,'heap_live':10,'postings_after_first_vacuum':12,'postings_after_cleanup':10,'vacuum_retried':True,'retry_seconds':0.1}
    def tearDown(self): self.tmp.cleanup()
    def run_rows(self,rows):
        (self.dir/'cleanup.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
        validate_cleanup_audits(self.dir,self.plan,['e1'],2,self.expected)
    def test_valid(self): self.run_rows([self.good])
    def test_missing(self):
        with self.assertRaises(ValueError): self.run_rows([])
    def test_inconsistent(self):
        with self.assertRaises(ValueError): self.run_rows([{**self.good,'postings_after_cleanup':11}])
    def test_duplicate(self):
        with self.assertRaises(ValueError): self.run_rows([self.good,self.good])
    def test_incorrect_retry(self):
        with self.assertRaises(ValueError): self.run_rows([{**self.good,'vacuum_retried':False}])

if __name__=='__main__': unittest.main()
