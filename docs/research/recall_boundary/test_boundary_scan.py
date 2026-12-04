import json, os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('A12_ROOT', tempfile.gettempdir())
import boundary_scan

class BoundaryTests(unittest.TestCase):
    def test_w3_named_panels_are_included(self):
        with tempfile.TemporaryDirectory() as tmp:
            old=boundary_scan.ROOT; boundary_scan.ROOT=Path(tmp)
            try:
                d=Path(tmp)/'run'/'batch_00'; d.mkdir(parents=True)
                rows=[{'query':q,'set':panel,'budget':10,'policy':'hnsw_ef','recall30_g1':27}
                      for panel in ('mq','ids','ood') for q in range(10)]
                (d/'rows.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
                hits,groups=boundary_scan.scan('A12',{'dir':str(d.parent),'arm':'HNSW','workload':'W3'})
                self.assertEqual(groups,3)
                self.assertEqual({x['panel'] for x in hits},{'mq','ids','ood'})
            finally: boundary_scan.ROOT=old

    def test_float_rounding_can_flip_exact_boundary_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            old=boundary_scan.ROOT; boundary_scan.ROOT=Path(tmp)
            try:
                d=Path(tmp)/'run'/'batch_01'; d.mkdir(parents=True)
                rows=[{'query':q,'set':'test','budget':budget,'policy':'hnsw_ef','recall30_g1':hits}
                      for budget,hits in ((10,27),(20,30)) for q in range(1000)]
                (d/'rows.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
                hits,_=boundary_scan.scan('A12',{'dir':str(d.parent),'arm':'HNSW','workload':'W1'})
                self.assertEqual(hits[0]['hits'],27000)
                self.assertEqual(hits[0]['first_exact'],10)
                self.assertEqual(hits[0]['first_float'],20)
                self.assertTrue(hits[0]['selection_flips'])
                json.dumps(hits, allow_nan=False)
            finally: boundary_scan.ROOT=old

    def test_a8_manifest_can_point_directly_at_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            old=boundary_scan.ROOT; boundary_scan.ROOT=Path(tmp)
            try:
                d=Path(tmp)/'archive'/'run'/'batch_01'; d.mkdir(parents=True)
                (d/'rows.jsonl').write_text('')
                found=boundary_scan.candidates('A8',{'dir':str(d.parent)})
                self.assertEqual(found, [(d/'rows.jsonl',1)])
            finally: boundary_scan.ROOT=old

    def test_exact_tie_and_first_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            old=boundary_scan.ROOT; boundary_scan.ROOT=Path(tmp)
            try:
                d=Path(tmp)/'run'/'batch_01'; d.mkdir(parents=True)
                rows=[]
                for budget,hits in [(10,[27]*10),(20,[30]*10)]:
                    for q,h in enumerate(hits):
                        rows.append({'query':q,'set':'test','budget':budget,'policy':'hnsw_ef','recall30_g1':h})
                (d/'rows.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
                found,groups=boundary_scan.scan('A12',{'dir':str(d.parent),'arm':'HNSW','workload':'W1'})
                self.assertEqual(groups,1); self.assertEqual(len(found),1)
                self.assertEqual(found[0]['hits'],270); self.assertEqual(found[0]['first_exact'],10)
            finally: boundary_scan.ROOT=old

if __name__=='__main__':unittest.main()
