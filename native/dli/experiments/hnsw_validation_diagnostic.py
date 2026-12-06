"""All-snapshot validation coverage diagnostic; never reads test cohorts.

Every registered validation query is evaluated in both orders on the same
graph at that snapshot. Stop counters are diagnostic-only; the production
runtime and F-PG settings are not amended by this program.
"""
import argparse
import json
from pathlib import Path
import re

import numpy as np
import psycopg

from native.dli.experiments.analyze_hnsw_order_diagnostic import strict_projection
from native.dli.experiments.hnsw_order_diagnostic import compare_candidates
from native.dli.experiments.task43_batch_apply import BatchApply
from native.dli.experiments.task43_filter_cohort import load_cohort, verify_exact
from native.dli.experiments.task43_filter_policy import apply_fpg_scan_settings
from native.dli.experiments.task43_filtered_request import prepare_cap
from native.dli.experiments.task43_plan_gate import require_plan
from native.dli.experiments.task43_plan_io import CheckedPlan
from native.dli.experiments.task43_plan_replay import PlanReplay
from native.dli.experiments.task43_shard_query import _settings, INDEX_TRACE
from native.dli.experiments.temporal_quality import literal, sha256

STOP_TRACE=re.compile(r'^HNSW diagnostic returned=(\d+) skipped=(\d+) tuple_limit=(\d+) memory_limit=(\d+) exhausted=(\d+)$')


def validation_sets(workload):
    independent=['val_ind_'+s for s in ('1','0.3','0.1','0.03','0.01')]
    if workload=='W1': return independent+['val_ind_0.003','val_cor_0.1','val_cor_0.01']
    if workload=='W2': return independent
    raise ValueError('unknown workload')


def plan_vectors(corpus, plan_rows):
    # The payload is defined only for the plan prefix, whereas the frozen
    # shared corpus contains 10.12M rows. Passing the full matrix caused the
    # first diagnostic to fail before graph construction (26336710).
    if not 0 < plan_rows <= len(corpus): raise ValueError('invalid plan prefix')
    return corpus[:plan_rows]


def stop_reason(raw_count, cap, trace):
    returned,skipped,tuple_limit,memory_limit,exhausted=trace
    if raw_count>cap or returned<raw_count: raise ValueError('invalid scan counts')
    if raw_count==cap: return 'cap'
    if tuple_limit or memory_limit: return 'limit'
    if exhausted: return 'exhaustion'
    raise ValueError('unexplained caller stop below cap')


def emit(stream,value):
    stream.write(json.dumps(value)+'\n');stream.flush()


def observe(db, mode, q, field, threshold, cap, gold, plan_path):
    traces=[];stops=[]
    def capture(diag):
        value=diag.message_primary or ''
        m=INDEX_TRACE['hnsw'].search(value)
        if m: traces.append(int(m.group(1)))
        m=STOP_TRACE.search(value)
        if m: stops.append(tuple(map(int,m.groups())))
    column={'r':'payload_r','rc':'payload_rc'}[field]
    with db.transaction():
        _settings(db,'hnsw',1000);apply_fpg_scan_settings(db,'hnsw')
        db.execute("SELECT set_config('hnsw.iterative_scan',%s,true)",(mode,))
        sql='SELECT id,embedding <=> %s::halfvec AS distance FROM live ORDER BY embedding <=> %s::halfvec LIMIT %s'
        if plan_path is not None:
            plan=db.execute('EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON) '+sql,(q,q,cap)).fetchone()[0]
            require_plan(plan,index_name='control_idx')
            plan_path.write_text(json.dumps(plan)+'\n')
        db.execute('SET LOCAL hnsw.trace_scored=on')
        db.add_notice_handler(capture)
        try:
            raw=db.execute(sql,(q,q,cap)).fetchall()
            # Inside a transaction block the unnamed portal stays open after the fetch; hnswendscan (and its
            # NOTICEs) runs only when the next statement closes it. Keep the handler for that statement.
            db.execute('SET LOCAL hnsw.trace_scored=off')
        finally: db.remove_notice_handler(capture)
        if len(traces)!=1 or len(stops)!=1: raise ValueError('missing scan-local observability')
        ids=[r[0] for r in raw]
        db.execute('SELECT pg_temp.task43_reset()')
        stmt='''WITH eligible AS MATERIALIZED (
            SELECT id,embedding FROM live WHERE id=ANY(%s) AND '''+column+''' < %s
        ), ranked AS MATERIALIZED (
            SELECT id,pg_temp.task43_distance(embedding,%s::halfvec,
            'cosine_distance(halfvec,halfvec)'::regprocedure) AS distance FROM eligible)
            SELECT id,distance FROM ranked ORDER BY distance,id LIMIT 30'''
        reranked=db.execute(stmt,(ids,threshold,q)).fetchall()
        rerank_work=db.execute('SELECT pg_temp.task43_read()').fetchone()[0]
        eligible=db.execute('SELECT count(*) FROM live WHERE id=ANY(%s) AND '+column+'<%s',(ids,threshold)).fetchone()[0]
        if rerank_work!=eligible: raise ValueError('rerank count mismatch')
    record={**compare_candidates(raw,gold,reranked,cap=cap),'mode':mode,
            'stop_reason':stop_reason(len(raw),cap,stops[0]),'native_returned':stops[0][0],
            'strict_skipped':stops[0][1],'tuple_limit':bool(stops[0][2]),
            'memory_limit':bool(stops[0][3]),'exhausted':bool(stops[0][4]),
            'index_scored':traces[0],'rerank_scored':rerank_work,'total_scored':traces[0]+rerank_work}
    return raw,record


def run(config,output):
    if sha256(Path(config['corpus']))!=config['corpus_sha256']: raise ValueError('corpus hash mismatch')
    corpus=np.memmap(config['corpus'],dtype='<f2',mode='r').reshape(-1,768)
    expected=0;observed=0
    with (output/'rows.jsonl').open('x') as rows,(output/'ledgers.jsonl').open('x') as ledgers:
        for workload in ('W1','W2'):
            checked=CheckedPlan(config['plans'][workload]['path'],config['plans'][workload]['sha256'])
            if checked.plan['rows']!=100000 or len(checked.plan['batches'])!=21: raise ValueError('requires complete 100K plans')
            replay=PlanReplay(checked,1)
            vectors=plan_vectors(corpus,checked.plan['rows'])
            with psycopg.connect(autocommit=True,prepare_threshold=None) as db:
                db.execute('CREATE SCHEMA hnsw_diag_'+workload.lower())
                db.execute('SET search_path=hnsw_diag_'+workload.lower()+',public')
                db.execute('SET max_parallel_maintenance_workers=0')
                db.execute('SET max_parallel_workers_per_gather=0')
                db.execute('CREATE TABLE live(id int PRIMARY KEY,embedding halfvec(768) NOT NULL,payload_r int NOT NULL,payload_rc int NOT NULL)')
                controller=BatchApply(replay,[db],vectors,checked.payload('r'),checked.payload('rc'),'hnsw')
                prepare_cap(db)
                for batch in range(21):
                    ledger=controller.advance();emit(ledgers,{'workload':workload,**ledger})
                    if batch==0: db.execute('CREATE INDEX control_idx ON live USING hnsw(embedding halfvec_cosine_ops)')
                    db.execute('ANALYZE live')
                    # Preserve the rehearsal HNSW lifecycle: inserts/deletes,
                    # no implicit graph rebuild, no extra VACUUM treatment.
                    for panel in validation_sets(workload):
                        cohort=load_cohort(checked,batch,panel,replay.live)
                        expected+=len(cohort['queries'])*2
                        for qi,vector in enumerate(cohort['queries']):
                            q=literal(vector);column={'r':'payload_r','rc':'payload_rc'}[cohort['field']]
                            prefix=f'{workload}-{batch:02d}-{panel}'
                            with db.transaction():
                                db.execute('SET LOCAL enable_indexscan=off');db.execute('SET LOCAL enable_bitmapscan=off')
                                stmt='SELECT id,embedding <=> %s::halfvec AS distance FROM live WHERE '+column+'<%s ORDER BY distance,id LIMIT 30'
                                if qi==0:
                                    plan=db.execute('EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON) '+stmt,(q,cohort['threshold'])).fetchone()[0]
                                    require_plan(plan,relation='live')
                                    (output/(prefix+'-oracle-plan.json')).write_text(json.dumps(plan)+'\n')
                                gold=db.execute(stmt,(q,cohort['threshold'])).fetchall()
                            # PostgreSQL stores the raw halfvec; the shared plan's G1 is defined on Qdrant's stored
                            # representation (normalised, then float16). Near rank 30 the two can order points
                            # differently, so this diagnostic records agreement instead of stopping (a local rehearsal
                            # found 47 of 2,496 queries in snapshots 0-2 disagreeing). Coverage is measured against
                            # PostgreSQL's own exact result (`gold`), as before.
                            try:
                                verify_exact([r[0] for r in gold],cohort,qi);shared_g1_agrees=True
                            except ValueError:
                                shared_g1_agrees=False
                            modes={}
                            for mode in ('strict_order','relaxed_order'):
                                plan_path=output/(prefix+'-'+mode+'-plan.json') if qi==0 else None
                                raw,record=observe(db,mode,q,cohort['field'],cohort['threshold'],cohort['cap'],gold,plan_path)
                                modes[mode]=(raw,record)
                            projection=modes['strict_order'][0]==strict_projection(modes['relaxed_order'][0])
                            for mode,(raw,record) in modes.items():
                                emit(rows,{'workload':workload,'batch':batch,'panel':panel,'query':qi,
                                           'cap':cohort['cap'],'k_eff':cohort['gold']['k_eff'],
                                           'exact_agrees_shared_g1':shared_g1_agrees,
                                           'strict_equals_projected_relaxed':projection,**record})
                                observed+=1
    if expected!=observed: raise ValueError('coverage ledger incomplete')
    return {'diagnostic_only':True,'all_validation_queries':True,'batches_per_workload':21,
            'expected_rows':expected,'observed_rows':observed,'policy_changed':False,
            'runtime_kind':'diagnostic_stop_counters_not_measurement_release','ef_search':1000,
            'max_scan_tuples':100000,'work_mem':'4MB','scan_mem_multiplier':64}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--config',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();a.output.mkdir()
    try: result=run(json.loads(a.config.read_text()),a.output)
    except Exception as exc:
        (a.output/'FAILED.json').write_text(json.dumps({'error':str(exc)})+'\n');raise
    (a.output/'diagnostic_complete.json').write_text(json.dumps(result,indent=2)+'\n')
