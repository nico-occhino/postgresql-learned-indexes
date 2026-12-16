"""Bounded committed-wakeup and concurrent read/write smoke for a disposable database."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
from threading import Barrier
import time

import numpy as np
import psycopg

ROOT = Path(sys.argv[1])
if not Path(os.environ.get("PGHOST", "")).is_absolute():
    raise SystemExit("the smoke requires a private PostgreSQL Unix socket")
DATA="""INSERT INTO live SELECT i,(ARRAY[1.0,i/100000.0,mod(i,31)/100.0]::float8[]
    || array_fill(0.0::float8,ARRAY[125]))::halfvec
    FROM generate_series(%s::int,%s::int) i ORDER BY i"""
QUERY="""SELECT id FROM live ORDER BY v <=>
    (ARRAY[1.0,0.04,0.13]::float8[] || array_fill(0.0::float8,ARRAY[125]))::halfvec LIMIT 30"""

def ready(db, generation, limit, process):
    deadline=time.monotonic()+limit
    while time.monotonic()<deadline:
        if process.poll() is not None:
            raise RuntimeError("maintenance process exited")
        if db.execute("SELECT (dli_research.temporal_status('public.temporal_idx')->>'generation')::int").fetchone()[0] >= generation:
            return
        time.sleep(.05)
    raise TimeoutError(f"generation {generation}")

def read_queries(n, barrier=None):
    rows=[]
    with psycopg.connect(autocommit=True, prepare_threshold=None) as db:
        db.execute("SET jit=off")
        db.execute("SET enable_seqscan=off")
        db.execute("SET dli.temporal_budget=8000")
        db.execute("SET statement_timeout='10s'")
        assert 'temporal_idx' in json.dumps(db.execute("EXPLAIN (FORMAT JSON) "+QUERY).fetchone()[0])
        if barrier:
            barrier.wait()
        for i in range(n):
            start=time.perf_counter()
            result=db.execute(QUERY).fetchall()
            end=time.perf_counter()
            assert len(set(result))==len(result)==30
            rows.append((start,end))
            if barrier:
                time.sleep(.005)
    return rows

def write_updates(barrier):
    rows=[]
    with psycopg.connect(autocommit=True) as db:
        db.execute("SET statement_timeout='10s'")
        barrier.wait()
        for start_id in range(5001,10001,1000):
            start=time.perf_counter()
            with db.transaction():
                db.execute(DATA,(start_id,start_id+999))
                db.execute("DELETE FROM live WHERE id BETWEEN %s AND %s",(start_id-5000,start_id-4991))
            rows.append((start,time.perf_counter()))
            time.sleep(.02)
    return rows

def quantiles(rows):
    return np.percentile([(end-start)*1000 for start,end in rows],[50,95,99]).tolist()

with psycopg.connect(autocommit=True) as admin, (ROOT/'worker.jsonl').open('x') as events, (ROOT/'worker.err').open('x') as errors:
    for ddl in ("CREATE EXTENSION vector","CREATE EXTENSION lmi","CREATE EXTENSION dli",
                "CREATE TABLE live(id int PRIMARY KEY, v halfvec(128) NOT NULL)",
                "CREATE INDEX temporal_idx ON live USING dli(v dli_research.dli_halfvec_cosine_ops) WITH (temporal=true, recycle_postings=true, recycle_drained_buffer=true, recycle_buffer_anchors=true, recycle_metadata=true)",
                "CREATE TRIGGER temporal_wakeup AFTER INSERT OR UPDATE ON live FOR EACH STATEMENT EXECUTE FUNCTION dli_research.notify_temporal_maintenance()"):
        admin.execute(ddl)
    env=dict(os.environ,PGAPPNAME='dli_listener_fixture')
    worker=subprocess.Popen([sys.executable,'-m','native.dli.experiments.maintain_temporal','public.temporal_idx',
                              '--listen','--interval','45','--threads','2','--training-export','sample'],
                              env=env,stdout=events,stderr=errors)
    try:
        for _ in range(100):
            if admin.execute("SELECT count(*) FROM pg_stat_activity WHERE application_name='dli_listener_fixture' AND query LIKE 'LISTEN %'").fetchone()[0]==1:
                break
            if worker.poll() is not None: raise RuntimeError('worker startup failed')
            time.sleep(.03)
        else:
            raise TimeoutError('worker LISTEN setup')
        with psycopg.connect(autocommit=True) as witness:
            witness.execute("LISTEN dli_temporal_maintenance")
            admin.execute("BEGIN")
            admin.execute(DATA,(1,5000))
            admin.execute("ROLLBACK")
            assert not list(witness.notifies(timeout=.25,stop_after=1))
            admin.execute("BEGIN")
            admin.execute(DATA,(1,5000))
            assert not list(witness.notifies(timeout=.1,stop_after=1))
            start=time.perf_counter()
            admin.execute("COMMIT")
            notices=list(witness.notifies(timeout=2,stop_after=1))
            assert len(notices)==1 and notices[0].payload==str(admin.execute("SELECT 'live'::regclass::oid").fetchone()[0])
        ready(admin,2,30,worker)
        first=time.perf_counter()-start
        baseline=read_queries(80)
        barrier=Barrier(2)
        with ThreadPoolExecutor(2) as executor:
            reads=executor.submit(read_queries,160,barrier)
            writes=executor.submit(write_updates,barrier)
            mixed=reads.result(timeout=30)
            mutations=writes.result(timeout=30)
        ready(admin,3,30,worker)
        assert admin.execute("SELECT count(*) FROM live").fetchone()[0]==9950
        assert mixed[0][0]<mutations[-1][1] and mutations[0][0]<mixed[-1][1]
        plan_check=QUERY.replace(' LIMIT 30', ', id LIMIT 30')
        with admin.transaction():
            admin.execute("SET LOCAL enable_indexscan=off")
            admin.execute("SET LOCAL enable_bitmapscan=off")
            exact=admin.execute(plan_check).fetchall()
        with admin.transaction():
            admin.execute("SET LOCAL enable_seqscan=off")
            admin.execute("SET LOCAL enable_sort=off")
            admin.execute("SET LOCAL dli.temporal_budget=2147483647")
            assert 'temporal_idx' in json.dumps(admin.execute("EXPLAIN (FORMAT JSON) "+plan_check).fetchone()[0])
            assert admin.execute(plan_check).fetchall()==exact
        report=dict(baseline_n=len(baseline),mixed_n=len(mixed),mutation_batches=len(mutations),
                    baseline_p50_p95_p99_ms=quantiles(baseline),mixed_p50_p95_p99_ms=quantiles(mixed),
                    mutation_p50_p95_p99_ms=quantiles(mutations),
                    baseline_queries_per_s=len(baseline)/(baseline[-1][1]-baseline[0][0]),
                    mixed_queries_per_s=len(mixed)/(mixed[-1][1]-mixed[0][0]),
                    commit_to_first_publication_s=first,final_live=9950,query_write_overlap=True,exact_gate=True)
        print(json.dumps(report))
    finally:
        worker.terminate()
        worker.wait(timeout=10)
