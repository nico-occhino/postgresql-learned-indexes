"""Merge the documented A8 supplement while enforcing manifest coverage."""
import collections, json, sys

FIELDS=('study','dataset','workload','seed','arm','job','panel','plan_variant','path')

def identity(study, run):
    result={k:run[k] for k in FIELDS if k in run and k not in ('study','path')}
    result.update(study=study,path=run.get('dir',run.get('path')))
    return result

def key(d):
    return tuple(d.get(k) for k in FIELDS)

def expected_groups(study, run):
    if study == 'A12': return 60 if run['workload']=='W3' else 20
    if study == 'A8': return 20
    if study == 'A9': return len(run['analysis_batches'])
    if study == 'A10': return 20*len(run['sets'])
    raise ValueError('unknown study')

def verify(manifests, original, supplement, w3_supplement=None):
    expected={}
    for study, entries in manifests.items():
        for r in entries:
            k=key(identity(study,r))
            if k in expected: raise ValueError('duplicate manifest identity')
            expected[k]=(identity(study,r),expected_groups(study,r))
    supplement_map={key(r['identity']):r for r in supplement['runs']}
    if len(supplement_map)!=len(supplement['runs']): raise ValueError('duplicate supplement identity')
    actual={key(r['identity']):r for r in original['runs']}
    if len(actual)!=len(original['runs']): raise ValueError('duplicate original identity')
    original_errors={key(e['identity']):e for e in original['errors']}
    resolved=[]
    for k,r in supplement_map.items():
        if k not in original_errors: raise ValueError('supplement does not replace an original error')
        if k in actual: raise ValueError('supplement would overwrite accepted data')
        actual[k]=r;resolved.append(original_errors[k])
    w3_supplement = w3_supplement or {'runs':[], 'errors':[]}
    replaced_zero_groups=[]
    for r in w3_supplement['runs']:
        k=key(r['identity'])
        if k not in expected or r['identity'].get('workload') != 'W3':
            raise ValueError('unexpected W3 supplement identity')
        if k in actual and actual[k]['groups'] != 0:
            raise ValueError('W3 supplement would overwrite nonempty data')
        if k in actual: replaced_zero_groups.append(actual[k]['identity'])
        actual[k]=r
    incomplete=[]
    for k,(ident,groups) in expected.items():
        if k not in actual:
            incomplete.append({'identity':ident,'reason':'missing or failed scan'})
        elif actual[k]['groups']!=groups:
            incomplete.append({'identity':ident,'reason':'batch/panel group count',
                               'expected':groups,'observed':actual[k]['groups']})
    for k in actual.keys()-expected.keys(): incomplete.append({'identity':actual[k]['identity'],'reason':'unexpected scan'})
    for e in supplement['errors']: incomplete.append({'identity':e['identity'],'reason':e['error']})
    for e in w3_supplement['errors']: incomplete.append({'identity':e['identity'],'reason':e['error']})
    counts=collections.Counter(); flips=collections.Counter(); cells=[]
    for r in actual.values():
        for x in r['exact_boundary_cells']:
            study=r['identity']['study'];counts[study]+=1
            if x['selection_flips']: flips[study]+=1
            cells.append({'identity':r['identity'],**x})
    return {'status':'incomplete' if incomplete else 'manifest group coverage passed',
            'expected_entries':len(expected),'scanned_entries':len(actual),
            'original_errors':original['errors'], 'resolved_original_errors':resolved,
            'replaced_zero_group_entries':replaced_zero_groups,'incomplete':incomplete,
            'exact_boundary_counts_by_study':dict(counts), 'selection_flip_counts_by_study':dict(flips),
            'boundary_cells':cells,'counting':'Manifest-entry counts; overlap across studies is not deduplicated.'}

if __name__ == '__main__':
    with open(sys.argv[1]) as f: manifests=json.load(f)
    with open(sys.argv[2]) as f: original=json.load(f)
    with open(sys.argv[3]) as f: supplement=json.load(f)
    with open(sys.argv[4]) as f: w3_supplement=json.load(f)
    with open(sys.argv[5],'x') as f:json.dump(verify(manifests,original,supplement,w3_supplement),f,indent=2,allow_nan=False);f.write('\n')
