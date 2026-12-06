"""Read-only validation of the same-graph diagnostic, not benchmark analysis."""
import argparse
from hashlib import sha256
import json
from pathlib import Path


def strict_projection(rows):
    """Model pgvector's strict emitter; traversal and scoring are unchanged."""
    previous=float('-inf')
    emitted=[]
    for row in rows:
        if row[1] < previous:
            continue
        previous=row[1]
        emitted.append(row)
    return emitted


def digest(path):
    h=sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''): h.update(block)
    return h.hexdigest()


def analyze(root):
    root=root.resolve()
    files={}
    for line in (root/'SHA256SUMS').read_text().splitlines():
        expected,name=line.split(maxsplit=1)
        path=(root/name).resolve()
        if not path.is_relative_to(root) or name in files or digest(path)!=expected:
            raise ValueError('unsafe or inconsistent diagnostic archive')
        files[name]=expected
    def load(name):
        if './'+name not in files: raise ValueError('unsealed evidence')
        return json.loads((root/name).read_text())
    result=load('run/diagnostic.json')
    strict=load('run/strict_order-candidates.json')
    relaxed=load('run/relaxed_order-candidates.json')
    if not result['same_graph'] or result['policy_changed'] or not result['diagnostic_only']:
        raise ValueError('diagnostic provenance mismatch')
    modes={r['mode']:r for r in result['results']}
    if set(modes)!={'strict_order','relaxed_order'}: raise ValueError('missing mode')
    for mode,rows in [('strict_order',strict),('relaxed_order',relaxed)]:
        r=modes[mode]
        if r['raw_count']!=len(rows) or len({x[0] for x in rows})!=len(rows):
            raise ValueError('raw count/identity mismatch')
        if r['total_scored']!=r['index_scored']+r['rerank_scored']:
            raise ValueError('work reconciliation failed')
    sids={r[0] for r in strict};rids={r[0] for r in relaxed}
    missing=modes['strict_order']['missing_gold_ids']
    if 'database system is shut down' not in (root/'server.log').read_text():
        raise ValueError('shutdown not recorded')
    return {'checksums_pass':True,'files_checked':len(files),
            'archive_manifest_sha256':digest(root/'SHA256SUMS'),
            'diagnostic':result,'strict_equals_projected_relaxed_stream':strict==strict_projection(relaxed),
            'strict_only_count':len(sids-rids),'relaxed_only_count':len(rids-sids),
            'strict_missing_gold_recovered_by_relaxed':sorted(set(missing)&rids),
            'equal_index_work':modes['strict_order']['index_scored']==modes['relaxed_order']['index_scored'],
            'policy_amendment_authorized_by_this_analysis':False}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();a.output.write_text(json.dumps(analyze(a.archive),indent=2,sort_keys=True)+'\n')
