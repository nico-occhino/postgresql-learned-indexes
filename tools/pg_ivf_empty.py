"""15 Dec IVFFlat exception. Validate the raw audit against measured rows."""
import json

REPLACES = {
    f'{wl.lower()}-anchor-{wl}-20261201-test-ivfflat-1-b{lo}-{lo+2}-q{q}-1000': str(job)
    for wl,lo,q,job in (
        ('W4',4,0,26516056), ('W4',8,0,26516033), ('W5',0,100,26516309),
        ('W5',2,0,26516071), ('W5',4,0,26516057), ('W5',8,0,26516034),
        ('W5',10,0,26516019), ('W5',12,0,26516011), ('W5',14,0,26516009),
        ('W5',18,0,26511683))
}
GRID = [1,2,4,8,16,32,64,128,256,512,1024,2048,4096,8192,10000]


def check(ok):
    if not ok:
        raise ValueError('invalid IVFFlat empty-reply evidence')


def validate(folder, cfg):
    check(cfg['arm']=='ivfflat' and cfg['grid']==GRID and cfg['empty_ivf_20261215'] is True)
    low, high = cfg['query_start'], cfg['query_end']
    counts = {(b,k):dict(batch=b,budget=k,warmup=0,measured=0)
              for b in cfg['eval_batches'] for k in GRID}
    audited = set()
    with (folder/'empty_replies.jsonl').open() as stream:
        for record in map(json.loads,stream):
            b,k,q,phase = (record[x] for x in ('batch','budget','query','phase'))
            key=(b,k,q,phase)
            check(record['arm']=='ivfflat' and (b,k) in counts and k!=10000
                  and low<=q<high and phase in ('warmup','measured') and key not in audited
                  and (record['raw_ids'],record['raw_distances']) in [(None,None),([],[])]
                  and record['traces']==['IVFFlat candidate distance calls=0']
                  and record['executor_scored']==0 and record['server_ns']>0)
            audited.add(key)
            counts[b,k][phase]+=1
    seen=set()
    with (folder/'rows.jsonl').open() as stream:
        for r in map(json.loads,stream):
            b,k,q=(r[x] for x in ('batch','budget','query'))
            check((b,k) in counts and low<=q<high and (b,k,q) not in seen)
            seen.add((b,k,q))
            if (b,k,q,'measured') in audited:
                check(r['ids']==[] and r['recall30_g1']==0 and r['k_eff']==30 and r['scored_total']==0
                      and r['shard_scored']==r['index_scored']==r['executor_scored']==[0])
            else:
                check(r['ids'] and r['scored_total']>0)
    check(len(seen)==len(counts)*(high-low))
    result=list(counts.values())
    check(json.loads((folder/'empty_counts.json').read_text())==result)
    return result
