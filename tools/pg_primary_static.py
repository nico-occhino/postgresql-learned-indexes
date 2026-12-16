"""One-node static runtime. All delta scoring and top-30 merge inside server timing."""
from contextlib import ExitStack
from time import perf_counter
import re
from native.dli.experiments.task43_dpg import (NumpyOracle, PlanReplay, copy_to_live, literal,
    corpus_max_norm, oracles_agree, prepare, recall_g1, require_plan, tie_bound, tie_width, write)
from native.dli.experiments.task43_shard_query import metric_sql
from native.dli.experiments.task43_copy import copy_chunks
from native.dli.train_router import train

QUERY = """WITH candidates AS MATERIALIZED
 ((SELECT id, pg_temp.task43_distance(embedding,q,'cosine_distance(halfvec,halfvec)'::regprocedure) d
   FROM live ORDER BY embedding <=> q LIMIT 30)
 UNION ALL
 SELECT id, pg_temp.task43_distance(embedding,q,'cosine_distance(halfvec,halfvec)'::regprocedure)
 FROM delta)
 SELECT id,d FROM candidates ORDER BY d,id LIMIT 30"""
FUNCTION = """CREATE FUNCTION pg_temp.search_static(q halfvec)
 RETURNS TABLE(ids int[], ns bigint) LANGUAGE plpgsql VOLATILE AS $$
 DECLARE started timestamptz;
 BEGIN
 started := clock_timestamp();
 SELECT array_agg(id ORDER BY d,id) INTO ids FROM (""" + QUERY + """) t;
 ns := (extract(epoch FROM clock_timestamp()-started)*1000000000)::bigint;
 RETURN NEXT;
 END $$"""


def check(value, label):
    if not value:
        raise ValueError(label)


def run(db,cfg,checked,vectors,zero,out):
    arm=cfg['arm']
    periodic=arm=='slmi4'
    dim=vectors.shape[1]
    buckets=cfg['grid'][-1]
    db.execute('SET jit=off')
    db.execute('SET max_parallel_workers_per_gather=0')
    db.execute('CREATE EXTENSION vector')
    metric=cfg.get('metric','cosine')
    cfg=dict(cfg,max_norm=None if metric=='cosine' else corpus_max_norm(vectors))
    db.execute("CREATE EXTENSION lmi VERSION '%s'" % ('0.4' if metric=='cosine' else '0.5'))
    db.execute(f'CREATE TABLE live(id int PRIMARY KEY,embedding halfvec({dim}),payload_r int,payload_rc int)')
    db.execute('CREATE TABLE delta (LIKE live INCLUDING ALL)')
    prepare(db,metric)
    db.execute(metric_sql(FUNCTION,metric))
    traces=[]
    def capture(diag):
        m=re.search(r'LMI route: probes=(\d+) scored=(\d+) fallbacks=(\d+)',diag.message_primary)
        if m: traces.append(tuple(map(int,m.groups())))
    db.add_notice_handler(capture)
    replay=PlanReplay(checked,1)
    gates=dict(membership=0,accounting=0,named_plans=0,global_oracle_independent=0,
               exhaustive_global=0,exhaustive_shard=0)
    with ExitStack() as stack:
        logs={k:stack.enter_context((out/(k+'.jsonl')).open('x'))
              for k in ('rows','runtime','batches','oracle','plans')}
        for b in range(cfg['last_batch']+1):
            start=perf_counter()
            batch=replay.advance()
            shard=dict(shard=0,rebuild=b==0 or (periodic and b%4==0))
            ids=batch['insert_ids']
            if periodic and b:
                with db.cursor().copy('COPY delta FROM STDIN (FORMAT binary)') as stream:
                    for part in copy_chunks(ids,vectors,zero,zero): stream.write(part)
            else:
                copy_to_live(db,ids,vectors,zero,zero)
            if batch['delete_ids']:
                removed=[]
                for table in ('live','delta'):
                    removed.extend(r[0] for r in db.execute(f'DELETE FROM {table} WHERE id=ANY(%s) RETURNING id',
                                                          (batch['delete_ids'],)))
                check(sorted(removed)==sorted(batch['delete_ids']),'deletion')
                t=perf_counter()
                for table in ('live','delta'): db.execute(f'VACUUM (INDEX_CLEANUP ON) {table}')
                shard['control_vacuum_s']=perf_counter()-t
            if shard['rebuild']:
                ordered=sorted(replay.live)
                if b:
                    db.execute('DROP INDEX static_idx')
                    db.execute('TRUNCATE live,delta')
                    copy_to_live(db,ordered,vectors,zero,zero)
                model,meta=train(vectors[[i-1 for i in ordered]],buckets,42+b,1,metric=metric)
                shard['model_sha256']=meta['model_sha256']
                db.execute('INSERT INTO lmi_research.models VALUES(%s,%s)',(f'm{b}',model))
                db.execute(f"""CREATE INDEX static_idx ON live USING lmi
                    (embedding lmi_research.lmi_halfvec_{dict(cosine='cosine',euclid='l2',dot='ip')[metric]}_ops) WITH (lists={buckets},model_name='m{b}')""")
            db.execute('ANALYZE live')
            db.execute('ANALYZE delta')
            members=[r[0] for r in db.execute('SELECT id FROM live UNION ALL SELECT id FROM delta')]
            check(len(members)==len(replay.live) and set(members)==replay.live,'membership')
            nd=db.execute('SELECT count(*) FROM delta').fetchone()[0]
            gates['membership']+=1
            write(logs['batches'],dict(arm=arm,S=1,batch=b,shards=[shard],maintenance_seconds=perf_counter()-start,
                                       live_sha256_u32le=batch['live_sha256_u32le']))
            if b in cfg['eval_batches']:
                evaluate(db,cfg,checked,vectors,replay.live,b,nd,logs,gates,traces)
            write(logs['runtime'],dict(arm=arm,batch=b,wall_seconds=perf_counter()-start))
    return gates


def evaluate(db,cfg,checked,vectors,live,b,nd,logs,gates,traces):
    import numpy as np
    metric=cfg.get('metric','cosine')
    oracle=NumpyOracle(vectors,live,metric,cfg['max_norm'])
    dim=vectors.shape[1]
    meta=checked.plan['batches'][b]['sets'][cfg['set']]
    queries=np.frombuffer(checked.read(meta['queries']),'<f4').reshape(meta['n'],dim)
    for qi in range(cfg['query_start'],cfg['query_end']):
        q=literal(queries[qi])
        base=dict(arm=cfg['arm'],S=1,batch=b,query=qi,set=cfg['set'])
        sql='SELECT id,embedding <=> %s::halfvec d FROM (SELECT * FROM live UNION ALL SELECT * FROM delta) u'
        sql=metric_sql(sql,metric)
        with db.transaction():
            db.execute('SET LOCAL enable_indexscan=off')
            db.execute('SET LOCAL enable_bitmapscan=off')
            exact=db.execute(sql+' ORDER BY d,id LIMIT 30',(q,)).fetchall()
            bound=tie_bound(exact[-1][1],tie_width(queries[qi],cfg['max_norm'],dim,metric),metric)
            ties=sorted(r[0] for r in db.execute('SELECT id FROM ('+sql+') t WHERE d<=%s',(q,bound)))
        gold=dict(gold=[r[0] for r in exact],ties=ties)
        check(oracles_agree(gold,oracle(queries[qi])),'oracle')
        write(logs['oracle'],dict(**base,**gold,independent_agrees=True))
        gates['global_oracle_independent']+=1
        for knob in cfg['grid']:
            with db.transaction():
                db.execute('SET LOCAL enable_seqscan=off')
                db.execute('SET LOCAL lmi.trace=on')
                db.execute(f'SET LOCAL lmi.probes={knob}')
                if qi==cfg['query_start']:
                    statement=re.sub(r'\bq\b','%s::halfvec',metric_sql(QUERY,metric))
                    plan=db.execute('EXPLAIN (ANALYZE,FORMAT JSON) '+statement,(q,)*3).fetchone()[0]
                    proof=require_plan(plan,index_name='static_idx')
                    write(logs['plans'],dict(**base,plan=proof,budget=knob,shard=0))
                    gates['named_plans']+=1
                for _ in range(2):
                    traces.clear()
                    db.execute('SELECT pg_temp.task43_reset()')
                    ids,ns=db.execute('SELECT * FROM pg_temp.search_static(%s::halfvec)',(q,)).fetchone()
                    ids=ids or []
                    count=db.execute('SELECT pg_temp.task43_read()').fetchone()[0]
                    check(len(traces)==1 and traces[0][0]==knob and traces[0][2]==0,'trace')
                    index=traces[0][1]
                    check(nd<=count<=nd+30 and set(ids)<=live and ns>0,'accounting')
            hits=recall_g1(ids,ties,30)['hits']
            if knob==cfg['grid'][-1]:
                check(hits==30 and index+nd==len(live),'exhaustive static')
                gates['exhaustive_global']+=1
                gates['exhaustive_shard']+=1
            gates['accounting']+=1
            write(logs['rows'],dict(**base,budget=knob,ids=ids,k_eff=30,recall30_g1=hits,
                 scored_total=index+count,index_scored=[index],executor_scored=[count],
                 delta_scored=nd,shard_server_ns=[ns]))
