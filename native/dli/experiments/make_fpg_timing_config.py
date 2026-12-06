"""Resolve only pinned timing-stage paths on the execution host."""
import json
from pathlib import Path
import sys

root, output = Path(sys.argv[1]), Path(sys.argv[2])
smoke=root/'a10-20261202/smoke/a10-smoke-4c4db9a5e2b2-26219235.pbs-m1.metacentrum.cz'
config={'projection_only':True,'timing_batches':2,'timing_queries':1,
        'corpus':str(root/'results/sisap23-matched-final-20261028-01/corpus.f16le'),
        'corpus_sha256':'f5868d6e002a6e73aea47491ee040a70a151406fe9e4552292428e2bfe0616e5',
        'ivfflat_lists':16,
        'grids':{'e1':[1000,100000],'dli_best':[1000,100000],'hnsw':[80,1000],'ivfflat':[1,16]},
        'plans':{key:{'path':str(smoke/('plan-'+key)/'plan.json'),'sha256':digest} for key,digest in
            [('W1','99bba940031e67d58d18855c63d80a53dd42b5d9a1620464188b78460631ba8d'),
             ('W2','b8598ed9eeb274fab2a0cdf1f5db3810d619643aa79771b73a33a272f332e94f')]}}
output.write_text(json.dumps(config,indent=2)+'\n')
