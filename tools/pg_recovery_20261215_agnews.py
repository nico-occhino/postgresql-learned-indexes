"""Author-directed split of confirmed cut 26515966, with identical query ownership."""
from pg_recovery_20261215 import recovery
ORIGINAL='a9-agnews-mxbai-1024-euclidean-W1-20261206-test-hnsw-1-b10-20-q0-1000'

def make():
    jobs=recovery()
    old,=[w for w in jobs if w['id']==ORIGINAL]
    rows=[w for w in jobs if w['id']!=ORIGINAL]
    for lo,hi,hours,request in [(10,15,8.5,13),(15,20,11.3,17)]:
        rows.append(dict(old,id=f"{old['stream']}-b{lo}-{hi}-q0-1000",batches=f'{lo}:{hi}',
                         hours=hours,request_h=request,priority=hours,
                         replay_node_h=1,chain_h=hours))
    return sorted(rows,key=lambda w:(not w['first'],-w['priority'],-w['S'],w['id']))
