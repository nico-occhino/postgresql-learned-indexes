"""Independent completeness/count audit of the small native F-PG fixture."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]

def audit(root):
    result = {'pass': True, 'workloads': {}, 'files': {}}
    for workload in ('W1','W2'):
        directory=root/workload
        data={name:rows(directory/(name+'.jsonl')) for name in ('batches','rows','coverage','oracle','plans','runtime')}
        expected={(arm,batch,panel,query,budget) for arm in ('e1','dli_best','hnsw','ivfflat') for batch in range(3)
                  for panel in ('val_ind_0.3','val_ind_0.01') for query in (0,)
                  for budget in {'e1':(1000,10000),'dli_best':(1000,10000),'hnsw':(80,1000),'ivfflat':(1,16)}[arm]}
        keys=[(r['arm'],r['batch'],r['set'],r['query'],r['budget']) for r in data['rows']]
        assert len(keys)==len(expected) and set(keys)==expected
        assert len(data['coverage'])==24 and all(r['pass'] and not r['missing_gold_ids'] for r in data['coverage'])
        assert len(data['oracle'])==24 and len(data['plans'])==48 and len(data['batches'])==12
        for r in data['rows']:
            assert r['scored_total']==r['index_scored']+r['rerank_scored'] and r['index_scored']>0
            assert 0<=r['recall30_g1']<=r['k_eff']<=30 and r['elapsed_ns']>0
            assert len(r['ids'])==len(set(r['ids']))<=r['k_eff']
        for r in data['plans']:
            assert r['plan']['mode']=='ann' and r['plan']['node_type']=='Index Scan'
        result['workloads'][workload]={'rows':len(keys),'coverage_checks':24,'runtime':data['runtime'],
             'trained_publications':{arm:max(r.get('trained_publications_total',0) for r in data['batches'] if r['arm']==arm) for arm in ('e1','dli_best')},
             'min_hits':min(r['recall30_g1'] for r in data['rows'])}
        for file in directory.glob('*.jsonl'):
            result['files'][str(file.relative_to(root))]=sha256(file.read_bytes()).hexdigest()
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path); p.add_argument('output',type=Path)
    a=p.parse_args()
    a.output.write_text(json.dumps(audit(a.input),indent=2,sort_keys=True)+'\n')
