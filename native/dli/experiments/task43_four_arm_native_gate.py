"""Set up only the four disposable 2K databases, then run accepted SQL checks."""
import json
import argparse
import os
from pathlib import Path
import psycopg

from native.dli.experiments.task43_filtered_request import prepare_cap, request_cap, audit_cap_plan
from native.dli.experiments.task43_plan_gate import require_plan

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
args=parser.parse_args()
records=[]
for arm,method,knob in [('hnsw','hnsw',80),('ivfflat','ivfflat',1),('e1','dli',1000),('dli_best','dli',1000)]:
    with psycopg.connect(autocommit=True) as db:
        db.execute('CREATE DATABASE task43_'+arm)
    with psycopg.connect(dbname='task43_'+arm,autocommit=True) as db:
        for ext in ('vector','lmi','dli','cli'): db.execute('CREATE EXTENSION '+ext)
        db.execute('CREATE TABLE live(id int PRIMARY KEY,embedding halfvec(3) NOT NULL,payload_r int NOT NULL,payload_rc int NOT NULL)')
        db.execute('''INSERT INTO live SELECT i, ARRAY[1.0,i::float8/2000.0,(i%37)::float8/37.0]::halfvec,
                   (i*37)%10000,(i*13)%100 FROM generate_series(1,2000) i''')
        ddl={'hnsw':'USING hnsw(embedding halfvec_cosine_ops)',
             'ivfflat':'USING ivfflat(embedding halfvec_cosine_ops) WITH (lists=1)',
             'e1':'USING dli(embedding dli_research.dli_halfvec_cosine_ops) WITH (temporal=true)',
             'dli_best':'USING dli(embedding dli_research.dli_halfvec_cosine_ops) WITH (temporal=true,track_live=true)'}
        db.execute('CREATE INDEX t_idx ON live '+ddl[arm])
        if arm=='dli_best':
            db.execute('SET dli.temporal_consolidate=on')
            db.execute('SET dli.temporal_allocation=proportional')
        db.execute('ANALYZE live')
        prepare_cap(db)
        q='[1,0.2,0.1]'
        with db.transaction():
            db.execute('SET LOCAL enable_indexscan=off')
            db.execute('SET LOCAL enable_bitmapscan=off')
            stmt='SELECT id,embedding <=> %s::halfvec AS distance FROM live WHERE payload_r<3000 ORDER BY distance,id LIMIT 30'
            plan=db.execute('EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) '+stmt,(q,)).fetchone()[0]
            require_plan(plan,relation='live')
            gold=db.execute(stmt,(q,)).fetchall()
        named=audit_cap_plan(db,method,knob,'t_idx',q,'r',3000,1000)
        actual=request_cap(db,0,method,knob,q,'r',3000,1000)
        if actual.reply.rows!=tuple(gold): raise ValueError(arm+' exact top-30 mismatch')
        records.append({'arm':arm,'named_plan':named,'exact_plan':plan,'top30_exact':True,
                        'index_scored':actual.index_scored,'rerank_scored':actual.rerank_scored,
                        'total_scored':actual.reply.scored,'raw_candidates':actual.raw_candidates})
args.output.write_text(json.dumps({'pass':True,'rows':records},indent=2)+'\n')
print('PASS: all four native 2K filtered exact top-30 and reconciled counters')
