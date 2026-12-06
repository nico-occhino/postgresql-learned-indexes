"""Validation-only strict/relaxed comparison on one shared HNSW graph.

No production policy is modified. Both modes use the approved cap and limits;
relaxed ordering is an explicit diagnostic treatment, never a fallback.
"""
import argparse
from hashlib import sha256 as hash_bytes
import json
from pathlib import Path
import struct

import numpy as np
import psycopg

from native.dli.experiments.task43_batch_apply import BatchApply
from native.dli.experiments.task43_filter_cohort import load_cohort, verify_exact
from native.dli.experiments.task43_filter_policy import apply_fpg_scan_settings, candidate_coverage
from native.dli.experiments.task43_filtered_request import prepare_cap
from native.dli.experiments.task43_plan_gate import require_plan
from native.dli.experiments.task43_plan_io import CheckedPlan
from native.dli.experiments.task43_plan_replay import PlanReplay
from native.dli.experiments.task43_shard_query import _settings, INDEX_TRACE
from native.dli.experiments.temporal_quality import literal, sha256


def compare_candidates(raw, gold, reranked, cap=10000):
    ids = [row[0] for row in raw]
    if len(set(ids)) != len(ids):
        raise ValueError('duplicate raw ID')
    return {**candidate_coverage(ids, [r[0] for r in gold], cap),
            'raw_order_descents': sum(a[1] > b[1] for a,b in zip(raw,raw[1:])),
            'exact_reranked_top30': reranked == gold,
            'raw_id_sha256_u64le': hash_bytes(b''.join(struct.pack('<Q',i) for i in ids)).hexdigest()}


def run(config, output):
    if sha256(Path(config['corpus'])) != config['corpus_sha256']:
        raise ValueError('corpus hash mismatch')
    checked = CheckedPlan(config['plans']['W1']['path'],config['plans']['W1']['sha256'])
    corpus = np.memmap(config['corpus'],dtype='<f2',mode='r').reshape(-1,768)
    with psycopg.connect(autocommit=True,prepare_threshold=None) as db:
        db.execute('CREATE TABLE live(id int PRIMARY KEY,embedding halfvec(768) NOT NULL,payload_r int NOT NULL,payload_rc int NOT NULL)')
        replay = PlanReplay(checked,1)
        ledger = BatchApply(replay,[db],corpus[:checked.plan['rows']],checked.payload('r'),checked.payload('rc'),'hnsw').advance()
        if ledger['live_count'] != 10000:
            raise ValueError('diagnostic must reproduce the failing 10K snapshot')
        db.execute('SET max_parallel_maintenance_workers=0')
        db.execute('SET max_parallel_workers_per_gather=0')
        db.execute('CREATE INDEX control_idx ON live USING hnsw(embedding halfvec_cosine_ops)')
        db.execute('ANALYZE live')
        prepare_cap(db)
        cohort=load_cohort(checked,0,'val_cor_0.01',replay.live)
        q=literal(cohort['queries'][0]); cap=cohort['cap']; threshold=cohort['threshold']
        if cap != 10000 or cohort['field'] != 'rc':
            raise ValueError('diagnostic query/cap identity mismatch')
        with db.transaction():
            db.execute('SET LOCAL enable_indexscan=off')
            db.execute('SET LOCAL enable_bitmapscan=off')
            stmt='SELECT id,embedding <=> %s::halfvec AS distance FROM live WHERE payload_rc < %s ORDER BY distance,id LIMIT 30'
            oracle_plan=db.execute('EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON) '+stmt,(q,threshold)).fetchone()[0]
            require_plan(oracle_plan,relation='live')
            gold=db.execute(stmt,(q,threshold)).fetchall()
        verify_exact([r[0] for r in gold],cohort,0)
        (output/'oracle-plan.json').write_text(json.dumps(oracle_plan,indent=2)+'\n')
        results=[]
        for mode in ('strict_order','relaxed_order'):
            traces=[]
            def capture(diag):
                match=INDEX_TRACE['hnsw'].search(diag.message_primary or '')
                if match: traces.append(int(match.group(1)))
            with db.transaction():
                _settings(db,'hnsw',1000)
                apply_fpg_scan_settings(db,'hnsw')
                db.execute("SELECT set_config('hnsw.iterative_scan',%s,true)",(mode,))
                sql='SELECT id,embedding <=> %s::halfvec AS distance FROM live ORDER BY embedding <=> %s::halfvec LIMIT %s'
                plan=db.execute('EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON) '+sql,(q,q,cap)).fetchone()[0]
                named=require_plan(plan,index_name='control_idx')
                db.execute("SET LOCAL hnsw.trace_scored=on")
                db.add_notice_handler(capture)
                try: raw=db.execute(sql,(q,q,cap)).fetchall()
                finally: db.remove_notice_handler(capture)
                if len(traces)!=1: raise ValueError('expected one raw ANN work trace')
                ids=[r[0] for r in raw]
                # The ANN output is materialised before the predicate. Rerank
                # every qualifying candidate once using PostgreSQL halfvec,
                # with ID as the deterministic tie-break. No missing ID can
                # be supplied by this stage.
                db.execute('SET LOCAL hnsw.trace_scored=off')
                db.execute('SELECT pg_temp.task43_reset()')
                reranked=db.execute('''WITH eligible AS MATERIALIZED (
                    SELECT id,embedding FROM live WHERE id=ANY(%s) AND payload_rc < %s
                ), ranked AS MATERIALIZED (
                    SELECT id,pg_temp.task43_distance(embedding,%s::halfvec,
                    'cosine_distance(halfvec,halfvec)'::regprocedure) AS distance FROM eligible)
                    SELECT id,distance FROM ranked ORDER BY distance,id LIMIT 30''',(ids,threshold,q)).fetchall()
                rerank_work=db.execute('SELECT pg_temp.task43_read()').fetchone()[0]
                eligible=db.execute('SELECT count(*) FROM live WHERE id=ANY(%s) AND payload_rc<%s',(ids,threshold)).fetchone()[0]
                if rerank_work != eligible: raise ValueError('rerank work mismatch')
            summary=compare_candidates(raw,gold,reranked)
            results.append({'mode':mode,**summary,'named_plan':named,'index_scored':traces[0],
                            'rerank_scored':rerank_work,'total_scored':traces[0]+rerank_work})
            (output/(mode+'-plan.json')).write_text(json.dumps(plan,indent=2)+'\n')
            (output/(mode+'-candidates.json')).write_text(json.dumps(raw)+'\n')
        return {'diagnostic_only':True,'same_graph':True,'historical_graph_identity_claimed':False,
                'workload':'W1','batch':0,'panel':'val_cor_0.01','query':0,'cap':cap,
                'live_count':ledger['live_count'],'live_sha256_u32le':ledger['live_sha256_u32le'],
                'ef_search':1000,'max_scan_tuples':100000,'work_mem':'4MB','scan_mem_multiplier':64,
                'results':results,'policy_changed':False}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();a.output.mkdir()
    (a.output/'diagnostic.json').write_text(json.dumps(run(json.loads(a.config.read_text()),a.output),indent=2)+'\n')
