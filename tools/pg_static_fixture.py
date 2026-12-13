"""Static-LMI/4 correctness rehearsal on synthetic data only. Requires a fresh local database."""
import re
import sys
import numpy as np
import psycopg
from native.dli.train_router import train
from native.dli.experiments.task43_copy import copy_to_live
from native.dli.experiments.task43_dpg import global_oracle, numpy_oracle, oracles_agree
from native.dli.experiments.temporal_quality import literal
from time import perf_counter


def require(ok, label):
    if not ok:
        raise ValueError(label)


def exercise(db, dim, buckets=16):
    rng = np.random.default_rng(20261206)
    size = max(2048, 2*buckets)
    v = rng.normal(size=(size+400,dim)).astype('<f2')
    zero = np.zeros(len(v),np.int32)
    q = rng.normal(size=dim).astype('<f4')
    query = literal(q)
    db.execute('CREATE EXTENSION vector')
    db.execute("CREATE EXTENSION lmi VERSION '0.4'")
    db.execute(f'CREATE TABLE live(id int PRIMARY KEY, embedding halfvec({int(dim)}),payload_r int,payload_rc int)')
    db.execute('CREATE TABLE delta (LIKE live INCLUDING ALL)')
    db.execute('CREATE VIEW union_rows AS SELECT * FROM live UNION ALL SELECT * FROM delta')
    traces = []
    def notice(diag):
        m = re.search(r'LMI route: probes=(\d+) scored=(\d+) fallbacks=(\d+)',diag.message_primary)
        if m:
            traces.append(tuple(map(int,m.groups())))
    db.add_notice_handler(notice)
    active = set()
    for b in range(5):
        start = perf_counter()
        new = list(range(1,size+1)) if not b else list(range(size+100*(b-1)+1,size+100*b+1))
        active.update(new)
        if b:
            remove = [b] + ([new[0]-1] if b > 1 else [])
            active.difference_update(remove)
            for table in ('live','delta'):
                db.execute(f'DELETE FROM {table} WHERE id=ANY(%s)',(remove,))
                db.execute(f'VACUUM (INDEX_CLEANUP ON) {table}')
        if b % 4 == 0:
            if b:
                db.execute('DROP INDEX static_idx')
            db.execute('TRUNCATE live,delta')
            ordered = sorted(active)
            copy_to_live(db, ordered,v,zero,zero)
            model, meta = train(v[np.array(ordered)-1],buckets,42+b,1)
            db.execute('INSERT INTO lmi_research.models VALUES(%s,%s)',(f'm{b}',model))
            db.execute(f"""CREATE INDEX static_idx ON live USING lmi
                (embedding lmi_research.lmi_halfvec_cosine_ops) WITH (lists={buckets},model_name='m{b}')""")
            print('rebuild',b,meta['model_sha256'],flush=True)
        else:
            db.execute('INSERT INTO delta SELECT id,embedding,0,0 FROM unnest(%s::int[],%s::halfvec[]) t(id,embedding)',
                       (new, [literal(x) for x in v[np.array(new)-1]]))
        ids = [r[0] for r in db.execute('SELECT id FROM union_rows')]
        require(len(ids)==len(active) and set(ids)==active,'live coverage')
        base = {r[0] for r in db.execute('SELECT id FROM live')}
        oracle = global_oracle([db],query,dim*2**-24)
        require(oracles_agree(oracle,numpy_oracle(v,base,q)),'base oracle')
        delta = db.execute('SELECT id,embedding <=> %s::halfvec FROM delta',(query,)).fetchall()
        traces.clear()
        with db.transaction():
            db.execute('SET LOCAL enable_seqscan=off')
            db.execute('SET LOCAL lmi.trace=on')
            db.execute(f'SET LOCAL lmi.probes={buckets}')
            stmt='SELECT id,embedding <=> %s::halfvec AS d FROM live ORDER BY d LIMIT 30'
            plan = db.execute('EXPLAIN '+stmt,(query,)).fetchall()
            require('static_idx' in str(plan),'named scan')
            rows=db.execute(stmt,(query,)).fetchall()
        require(traces==[(buckets,len(base),0)],f'wrong index count {traces}, expected {len(base)}')
        merged = sorted(rows+delta,key=lambda r:(r[1],r[0]))[:30]
        _, ties = numpy_oracle(v,active,q)
        require(len(merged)==30 and all(i in ties for i,_ in merged),'delta merge')
        print('pass',dim,b,len(base),len(delta),len(rows),"projected rows",perf_counter()-start,"seconds",flush=True)


if __name__ == '__main__':
    with psycopg.connect(host=sys.argv[1],user='task43',dbname='postgres',autocommit=True) as db:
        exercise(db,int(sys.argv[2]),int(sys.argv[3]) if len(sys.argv)>3 else 16)
