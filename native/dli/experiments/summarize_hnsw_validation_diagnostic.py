"""Independent coverage/count admission and compact descriptive summaries.

Consumes only the diagnostic archive, never test-panel benchmark results.
Candidate-coverage failures are retained and cannot be converted into a pass.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path


def digest(path):
    h=sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''):h.update(block)
    return h.hexdigest()


def panels(workload):
    sets=['val_ind_'+s for s in ('1','0.3','0.1','0.03','0.01')]
    return sets+['val_ind_0.003','val_cor_0.1','val_cor_0.01'] if workload=='W1' else sets


def summarize_rows(rows):
    expected={(w,b,p,q,m) for w in ('W1','W2') for b in range(21)
              for p in panels(w) for q in range(64) for m in ('strict_order','relaxed_order')}
    seen=set();groups={}
    for r in rows:
        key=tuple(r[k] for k in ('workload','batch','panel','query','mode'))
        if key not in expected or key in seen:raise ValueError('duplicate or unexpected diagnostic observation')
        seen.add(key)
        if r['raw_count']>r['cap'] or r['total_scored']!=r['index_scored']+r['rerank_scored']:
            raise ValueError('cap or work mismatch')
        if r['pass']!= (not r['missing_gold_ids']):raise ValueError('coverage decision mismatch')
        if r['raw_count']==r['cap']:reason='cap'
        elif r['tuple_limit'] or r['memory_limit']:reason='limit'
        elif r['exhausted']:reason='exhaustion'
        else:raise ValueError('unexplained stop')
        if r['stop_reason']!=reason:raise ValueError('incorrect stop classification')
        group=groups.setdefault((r['workload'],r['panel'],r['mode']),[])
        group.append(r)
    if seen!=expected:raise ValueError(f'incomplete diagnostic: {len(expected-seen)} observations missing')
    result=[]
    for (workload,panel,mode),group in sorted(groups.items()):
        failing=[r for r in group if not r['pass']]
        missing=sorted({i for r in failing for i in r['missing_gold_ids']})
        result.append({'workload':workload,'panel':panel,'mode':mode,'queries':len(group),
                       'L_min':min(r['cap'] for r in group),'L_max':max(r['cap'] for r in group),
                       'raw_min':min(r['raw_count'] for r in group),'raw_max':max(r['raw_count'] for r in group),
                       'raw_over_L_min':min(r['raw_count']/r['cap'] for r in group),
                       'coverage_failed_queries':len(failing),
                       'coverage_failed_batches':sorted({r['batch'] for r in failing}),
                       'missing_exact_ID_occurrences':sum(len(r['missing_gold_ids']) for r in group),
                       'distinct_missing_exact_IDs':len(missing),'missing_exact_ID_examples':missing[:20],
                       'exact_rerank_failed_queries':sum(not r['exact_reranked_top30'] for r in group),
                       'stop_reasons':dict(Counter(r['stop_reason'] for r in group)),
                       'tuple_limit_queries':sum(r['tuple_limit'] for r in group),
                       'memory_limit_queries':sum(r['memory_limit'] for r in group),
                       'strict_projection_matches':sum(r['strict_equals_projected_relaxed'] for r in group)})
    return result


def admit(root):
    root=root.resolve();sealed={}
    for line in (root/'SHA256SUMS').read_text().splitlines():
        value,name=line.split(maxsplit=1);path=(root/name).resolve()
        if name in sealed or not path.is_relative_to(root) or digest(path)!=value:
            raise ValueError('unsafe or inconsistent checksum')
        sealed[name]=value
    for name in ('run/diagnostic_complete.json','run/rows.jsonl','four-arm-native-gate.json','server.log','build/binaries.sha256'):
        if './'+name not in sealed:raise ValueError('unsealed evidence')
    complete=json.loads((root/'run/diagnostic_complete.json').read_text())
    if complete['policy_changed'] or complete['observed_rows']!=34944 or complete['expected_rows']!=34944:
        raise ValueError('scope or policy mismatch')
    native=json.loads((root/'four-arm-native-gate.json').read_text())
    if not native['pass'] or len(native['rows'])!=4:raise ValueError('native smoke failed')
    if 'database system is shut down' not in (root/'server.log').read_text():raise ValueError('shutdown not recorded')
    groups=summarize_rows(json.loads(line) for line in (root/'run/rows.jsonl').read_text().splitlines())
    return {'archive_checksums_pass':True,'files_checked':len(sealed),
            'sha256sums_sha256':digest(root/'SHA256SUMS'),
            'rows_sha256':digest(root/'run/rows.jsonl'),
            'binaries_manifest_sha256':digest(root/'build/binaries.sha256'),
            'native_fixture_pass':True,'scope_complete':True,'observations':34944,
            'groups':groups,'policy_changed':False,'author_amendment_still_required':True}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();a.output.write_text(json.dumps(admit(a.archive),indent=2,sort_keys=True)+'\n')
