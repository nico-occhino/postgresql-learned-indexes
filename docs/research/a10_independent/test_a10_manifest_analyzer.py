import json, tempfile, unittest
from pathlib import Path
from a10_independent_smoke import sha
from a10_manifest_analyzer import load_chunk, run

class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        run=self.root/'run'/'batch_01'; run.mkdir(parents=True)
        self.plan=self.root/'plan.json'; self.plan.write_text(json.dumps({'batches':[{}, {'sets':{'val_ind_1':{'n':2}}}]}))
        rows=[]; timed=[]
        for policy in ('mdn_code','proportional_native','hnsw_ef','static_nprobe'):
            for q in range(2):
                for knob,hit,work in [(1,24,10),(2,30,30)]:
                    rows.append({'set':'val_ind_1','query':q,'policy':policy,'budget':knob,'k_eff':30,'recall30_g1':hit,'scored_total':work})
                    timed.append({'set':'val_ind_1','query':q,'policy':policy,'budget':knob,'elapsed_ns':100})
        for name,records in [('rows.jsonl',rows),('timed_rows.jsonl',timed)]: (run/name).write_text(''.join(json.dumps(r)+'\n' for r in records))
        sums=self.root/'SHA256SUMS'; sums.write_text(''.join(sha(run/name)+'  ./run/batch_01/'+name+'\n' for name in ('rows.jsonl','timed_rows.jsonl')))
        self.item={'archive':str(self.root),'manifest_sha256':sha(sums),'plan':str(self.plan),'plan_sha256':sha(self.plan),'workload':'W1','arm':'E1','batches':[1],'sets':['val_ind_1']}
    def tearDown(self): self.tmp.cleanup()
    def test_load_and_first_crossing(self):
        data,gates=load_chunk(self.item,'val')
        self.assertAlmostEqual(data['val_ind_1',1]['W'],20.)
        self.assertFalse(gates)
    def test_reject_modified_rows(self):
        with (self.root/'run'/'batch_01'/'rows.jsonl').open('a') as f: f.write('\n')
        with self.assertRaises(ValueError): load_chunk(self.item,'val')
    def test_reject_overlapping_chunks(self):
        with self.assertRaisesRegex(ValueError,'overlapping'): run({'chunks':[self.item,self.item],'analysis_batches':[1]},'val')

if __name__=='__main__': unittest.main()
