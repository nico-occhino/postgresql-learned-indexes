import json, hashlib, pathlib
root=pathlib.Path(__import__('os').environ['ROOT'])  # research storage root
manifest=pathlib.Path('/tmp/a9_review_inputs.json')
assert hashlib.sha256(manifest.read_bytes()).hexdigest()=='78acc0832519d8cc5672d90495d71ae5a8f2dcfdc9c5c9cabbb523b64984ba8c'
inputs=json.loads(manifest.read_text())['inputs']
ref=json.loads(pathlib.Path('/tmp/a9_plain_tail_reference.json').read_text())['runs']
byjob={r['job']:r for r in ref}
out=[]; errors=[]
for entry in inputs:
    if entry['arm'] not in ('HNSW','S-LMI4'): continue
    job=entry['job'].split('.')[0]; folder=root / entry['path'].replace('$ROOT/','') / 'run'
    reference=byjob.get(job)
    if reference is None: errors.append([job,'missing reference']); continue
    if entry['arm']=='S-LMI4':
        records={x['batch']:x for x in map(json.loads,(folder/'batches.jsonl').read_text().splitlines())}
    else: records={}
    rb={x['batch']:x for x in reference['batches']}
    for batch in entry['analysis_batches']:
        if batch==0: continue
        data=records[batch] if entry['arm']=='S-LMI4' else json.loads((folder/f'batch_{batch:02d}'/'topology.json').read_text())
        seg=data['segments']; total=sum(x['live'] for x in seg)
        declared=data.get('live',data.get('total_live'))
        if total!=declared or not total: errors.append([job,batch,'live mismatch']); continue
        plain=sum(x['live'] for x in seg if (x.get('learned_buckets') is None if entry['arm']=='S-LMI4' else x.get('index')=='plain'))
        fraction=plain/total; expected=rb.get(batch)
        if expected is None: errors.append([job,batch,'missing published value']); continue
        if abs(fraction-expected['plain_fraction'])>1e-6 or plain!=expected['plain'] or total!=expected['live']:
            errors.append([job,batch,fraction,expected['plain_fraction'],plain,total])
        out.append({'job':job,'batch':batch,'fraction':fraction,'plain':plain,'live':total})
print(json.dumps({'runs':len({x['job'] for x in out}),'batch_rows':len(out),'errors':errors,'rows':out},indent=2))
