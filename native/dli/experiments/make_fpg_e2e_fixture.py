"""Deterministic A10-format validation fixture; no test panels or real results."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from native.dli.experiments.r3_validation import id_digest


def build(root):
    root.mkdir()
    rng = np.random.default_rng(20261207)
    vectors = np.zeros((8000, 768), dtype='<f2')
    vectors[:, :32] = rng.normal(size=(8000, 32)).astype('<f2')
    corpus = root / 'corpus.f16'
    vectors.tofile(corpus)
    configs = {'synthetic_fixture': True, 'corpus': str(corpus.resolve()),
               'corpus_sha256': sha256(corpus.read_bytes()).hexdigest(),
               'grids': {'e1': [1000, 10000], 'dli_best': [1000, 10000],
                         'hnsw': [80, 1000], 'ivfflat': [1, 16]},
               'ivfflat_lists': 16, 'plans': {}}
    for workload, scenario in [('W1', 'insert_only'), ('W2', 'constant_r')]:
        directory = root / workload
        directory.mkdir()
        files = {}
        def put(name, data):
            path = directory / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            files[name] = sha256(data).hexdigest()
        r = (np.arange(1, 8001, dtype=np.uint64) * 137 % 10000).astype('<u2')
        rc = (np.arange(8000) % 100).astype('<u2')
        put('payload_r.u16', r.tobytes())
        put('payload_rc.u16', rc.tobytes())
        query = rng.normal(size=(1,768)).astype('<f4')
        put('val.queries.f32', query.tobytes())
        live = set()
        batches = []
        for batch, (lo, hi) in enumerate([(1,5001), (5001,6501), (6501,8001)]):
            inserts = list(range(lo,hi))
            deletes = list(range(1+(batch-1)*1000, 1+batch*1000)) if workload == 'W2' and batch else []
            live.update(inserts)
            live.difference_update(deletes)
            prefix = f'batch_{batch:02d}/'
            put(prefix+'insert.u32', np.array(inserts,dtype='<u4').tobytes())
            put(prefix+'delete.u32', np.array(deletes,dtype='<u4').tobytes())
            sets = {}
            for selectivity, threshold in [('0.3',3000), ('0.01',100)]:
                ids = np.array(sorted(i for i in live if r[i-1]<threshold), dtype='<u8')
                values = vectors[ids.astype(int)-1].astype(np.float64)
                scores = (values @ query[0].astype(np.float64)) / (np.linalg.norm(values,axis=1)*np.linalg.norm(query[0].astype(np.float64)))
                order = np.lexsort((ids,-scores))
                k = min(30,len(ids))
                gold = np.zeros(30,dtype='<u8')
                gold[:k] = ids[order[:k]]
                ties = ids[scores >= scores[order[k-1]]-1e-6] if k else np.array([],dtype='<u8')
                name = 'val_ind_'+selectivity
                for suffix, data in [('sgold.u64',gold.tobytes()),('tie.u64',ties.astype('<u8').tobytes()),('tie_off.u64',np.array([0,len(ties)],dtype='<u8').tobytes())]:
                    put(prefix+name+'.'+suffix,data)
                sets[name] = {'queries':'val.queries.f32', 'n':1, 'k_eff':k, 'live_matches':len(ids),
                              'selectivity':float(selectivity), 'filter':{'key':'r','lt':threshold},
                              'stored_gold':prefix+name+'.sgold.u64', 'tie':prefix+name+'.tie.u64',
                              'tie_offsets':prefix+name+'.tie_off.u64'}
            batches.append({'index':batch,'inserts':len(inserts),'deletes':len(deletes),
                            'live_count':len(live),'live_sha256':id_digest(live),'sets':sets})
        plan = {'synthetic_fixture':True,'scenario':scenario,'rows':8000,'seed':20261207,
                'batches':batches,'files':files,'payload_fields':[{'key':field,'file':f'payload_{field}.u16',
                  'sha256':files[f'payload_{field}.u16']} for field in ('r','rc')]}
        planpath = directory / 'plan.json'
        planpath.write_text(json.dumps(plan,indent=2)+'\n')
        configs['plans'][workload] = {'path':str(planpath.resolve()),'sha256':sha256(planpath.read_bytes()).hexdigest()}
    (root/'config.json').write_text(json.dumps(configs,indent=2)+'\n')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    build(parser.parse_args().output)
