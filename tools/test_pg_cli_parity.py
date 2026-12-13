import json
from pathlib import Path
import tempfile
import unittest
from pg_cli_parity import compare


class Gate(unittest.TestCase):
    def test_compare(self):
        with tempfile.TemporaryDirectory() as tmp:
            left, right = Path(tmp)/'left', Path(tmp)/'right'
            batches = [dict(batch=b, live_sha256_u32le='h',
                            shards=[dict(live_sha256_u32le='s', model_sha256='m')]*2) for b in range(21)]
            oracle = [dict(batch=b,query=q,gold=[1],ties=[1]) for b in (0,10,20) for q in range(64)]
            rows = [dict(batch=o['batch'], query=o['query'], budget=k, scored_total=k, recall30_g1=30)
                    for o in oracle for k in range(18)]
            def write(p, name, data):
                (p/(name+'.jsonl')).write_text(''.join(json.dumps(r)+'\n' for r in data))
            for p in (left,right):
                p.mkdir()
                (p/'gates.json').write_text(json.dumps(dict(S=2, **{'pass': True}, counts=dict(
                    membership=42, global_oracle_independent=192, exhaustive_global=192,
                    exhaustive_shard=384, named_plans=108, accounting=3456))))
                for name, data in [('batches',batches),('oracle',oracle),('rows',rows)]:
                    write(p,name,data)
            compare(left,right)
            rows[0]['scored_total'] += 1
            write(right,'rows',rows)
            with self.assertRaisesRegex(ValueError,'matched-model'):
                compare(left,right)
            batches[0]['shards'][0]['model_sha256']='other'
            write(right,'batches',batches)
            with self.assertRaisesRegex(ValueError,'training drift'):
                compare(left,right)
