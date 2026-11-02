"""Reproducible pgvector benchmark. Run from the project root; see Baseline_02.

All database objects belong to a fresh, retained schema. Never drops an existing
object. The connection relies on libpq's normal credential handling, not a DSN
stored in source or output. This is deliberately a serial, single-client study.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import platform
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def make_data(cfg):
    """Generate distinct, nonzero float32 corpus and independently drawn queries."""
    rng = np.random.default_rng(cfg['seed'])
    data = rng.standard_normal((cfg['rows'], cfg['dimensions'])).astype(np.float32)
    queries = rng.standard_normal((cfg['queries'], cfg['dimensions'])).astype(np.float32)
    if not np.isfinite(data).all() or not np.isfinite(queries).all():
        raise ValueError('Non-finite vector')
    if np.any(np.linalg.norm(data, axis=1) == 0) or np.any(np.linalg.norm(queries, axis=1) == 0):
        raise ValueError('Cosine distance requires nonzero vectors')
    return data, queries


def digest(array):
    """Hash canonical little-endian float32 row-major bytes, not an .npy header."""
    return hashlib.sha256(np.asarray(array, dtype='<f4', order='C').tobytes()).hexdigest()


def recall(truth, found, k):
    # Use sets to avoid crediting an ID more than once; missing results count as misses.
    return len(set(truth[:k]) & set(found[:k])) / k


def validate_config(c):
    required = ['seed','rows','dimensions','queries','k','warmup_queries','ivfflat_lists',
                'ivfflat_probes','hnsw_m','hnsw_ef_construction','hnsw_ef_search']
    if any(key not in c for key in required):
        raise ValueError('Missing configuration field')
    scalars = required[:6] + ['ivfflat_lists','hnsw_m','hnsw_ef_construction']
    if any(type(c[x]) is not int for x in scalars):
        raise ValueError('Configuration values must be integers')
    if not (0 <= c['seed'] and 1 <= c['k'] <= c['rows'] and 1 <= c['dimensions'] <= 2000
            and c['queries'] > 0 and 0 <= c['warmup_queries'] <= c['queries']
            and 1 <= c['ivfflat_lists'] <= c['rows'] and 2 <= c['hnsw_m'] <= 100
            and 2 * c['hnsw_m'] <= c['hnsw_ef_construction'] <= 1000):
        raise ValueError('Invalid configuration bounds')
    for name, maximum in [('ivfflat_probes', c['ivfflat_lists']), ('hnsw_ef_search', 1000)]:
        vals = c[name]
        if not isinstance(vals, list) or not vals or any(type(x) is not int or x < 1 or x > maximum for x in vals):
            raise ValueError(f'Invalid {name}')


def walk_plan(node):
    yield node
    for child in node.get('Plans', []):
        yield from walk_plan(child)


def check_plan(plan, method, expected_index):
    nodes = list(walk_plan(plan['Plan']))
    names = [n.get('Index Name') for n in nodes if n.get('Index Name')]
    if method == 'exact':
        if not any(n.get('Node Type') == 'Seq Scan' and n.get('Relation Name') == 'exact_vectors' for n in nodes):
            raise RuntimeError('Exact plan did not show the required sequential scan')
        if names:
            raise RuntimeError('Exact plan unexpectedly contains an index scan')
    elif expected_index not in names:
        raise RuntimeError(f'Expected {expected_index} in {method} plan, observed indexes {names}')


def percentile(values, p):
    return float(np.percentile(values, p))


def run(config_path):
    # Imports here permit isolated unit tests of dataset generation and plan checks.
    import psycopg
    import pgvector
    from psycopg import sql
    from pgvector.psycopg import register_vector
    import importlib.metadata

    cfg = json.loads(config_path.read_text(encoding='utf-8-sig'))
    validate_config(cfg)
    data, queries = make_data(cfg)
    schema = 'b02_' + datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S_') + uuid.uuid4().hex[:8]
    result_dir = ROOT / 'results'
    result_dir.mkdir(exist_ok=True)
    destination = result_dir / (schema + '.json')
    record = {'status': 'started', 'schema': schema, 'config': cfg,
              'created_utc': datetime.now(timezone.utc).isoformat(),
              'dataset_sha256_float32_le': digest(data), 'queries_sha256_float32_le': digest(queries),
              'versions': {'python': platform.python_version(), 'numpy': np.__version__,
                           'psycopg': psycopg.__version__, 'pgvector_python': importlib.metadata.version('pgvector')},
              'platform': platform.platform(), 'runs': [], 'builds': {}}

    def save():
        # Atomic replacement retains the latest completed measurements if interrupted.
        temp = destination.with_suffix('.tmp')
        temp.write_text(json.dumps(record, indent=2, allow_nan=False), encoding='utf-8')
        os.replace(temp, destination)

    save()
    try:
        # Psycopg does not prompt interactively; avoid exposing credentials in
        # output. libpq reads a user's password file/service settings when available.
        with psycopg.connect(host='127.0.0.1', port=5432, dbname='learned_indexes_lab',
                             user=os.environ.get('PGUSER', 'postgres'), connect_timeout=5) as conn:
            conn.prepare_threshold = None  # EXPLAIN and measured executions use custom plans.
            with conn.cursor() as cur:
                cur.execute("SELECT current_database(), current_user, version(), current_setting('block_size'), current_setting('shared_buffers'), current_setting('work_mem')")
                db, user, server, block, buffers, work_mem = cur.fetchone()
                if db != 'learned_indexes_lab':
                    raise RuntimeError('Refusing to use a different database')
                cur.execute("SELECT extversion, n.nspname FROM pg_extension e JOIN pg_namespace n ON n.oid=e.extnamespace WHERE e.extname='vector'")
                ext = cur.fetchone()
                if not ext:
                    raise RuntimeError('pgvector extension is not installed in this database')
                record['database'] = {'name': db, 'role': user, 'server_version': server, 'pgvector': ext[0],
                                      'extension_schema': ext[1], 'block_size': block,
                                      'shared_buffers': buffers, 'work_mem': work_mem}
                # Limit search_path to the database's extension schema and pg_catalog;
                # qualify experiment relations explicitly so other schemas cannot shadow them.
                cur.execute(sql.SQL('SET search_path TO pg_catalog, {}').format(sql.Identifier(ext[1])))
                conn.commit()
                register_vector(conn)
                # Existing cursors retain their original adapters; open a fresh
                # cursor after registration so COPY and queries use pgvector codecs.
                cur = conn.cursor()
                cur.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
                for name in ['exact_vectors', 'ivf_vectors', 'hnsw_vectors']:
                    table = sql.Identifier(schema, name)
                    cur.execute(sql.SQL('CREATE TABLE {} (id integer PRIMARY KEY, embedding vector({}) NOT NULL)').format(table, sql.Literal(cfg['dimensions'])))
                    # The same float32 bytes and IDs are inserted into all three tables.
                    # COPY avoids Python's per-row round trips and indexes are built only
                    # after the data is loaded, as required for IVFFlat training.
                    with cur.copy(sql.SQL('COPY {} (id, embedding) FROM STDIN').format(table)) as copy:
                        for i, vector in enumerate(data, start=1):
                            copy.write_row((i, pgvector.Vector(vector)))
                    cur.execute(sql.SQL('ANALYZE {}').format(table))
                conn.commit()

                def query_sql(table):
                    return sql.SQL('SELECT id, embedding <=> %s AS distance FROM {} ORDER BY embedding <=> %s LIMIT %s').format(sql.Identifier(schema, table))

                def experiment(method, table, parameter=None, value=None, index=None):
                    run_record = {'method': method, 'parameter': parameter, 'value': value,
                                  'warmup_count': cfg['warmup_queries'], 'queries': []}
                    # SET LOCAL is transaction-scoped, preventing settings from leaking
                    # into another configuration even when an exception occurs.
                    with conn.transaction():
                        if method != 'exact':
                            cur.execute("SELECT set_config('enable_seqscan', 'off', true)")
                            cur.execute('SELECT set_config(%s, %s, true)', (parameter, str(value)))
                            cur.execute('SELECT set_config(%s, %s, true)', (method + '.iterative_scan', 'off'))
                        query = query_sql(table)
                        for q in queries[:cfg['warmup_queries']]:
                            cur.execute(query, (q, q, cfg['k']))
                            cur.fetchall()
                        for qid, q in enumerate(queries):
                            start = time.perf_counter_ns()
                            cur.execute(query, (q, q, cfg['k']))
                            rows = cur.fetchall()
                            elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000
                            cur.execute(sql.SQL('EXPLAIN (ANALYZE, BUFFERS, SETTINGS, FORMAT JSON) ') + query, (q, q, cfg['k']))
                            plan = cur.fetchone()[0][0]
                            check_plan(plan, method, index)
                            run_record['queries'].append({'query_id': qid, 'latency_ms': elapsed_ms,
                                'ids': [r[0] for r in rows], 'distances': [float(r[1]) for r in rows],
                                'planning_ms': plan.get('Planning Time'), 'execution_ms': plan.get('Execution Time'),
                                'explain': plan})
                    latencies = [item['latency_ms'] for item in run_record['queries']]
                    run_record['latency_ms'] = {'p50': percentile(latencies, 50), 'p95': percentile(latencies, 95)}
                    return run_record

                exact = experiment('exact', 'exact_vectors')
                record['runs'].append(exact)
                save()
                for method, table, index, definition, parameters in [
                    ('ivfflat', 'ivf_vectors', 'ivf_cosine',
                     sql.SQL('USING ivfflat (embedding vector_cosine_ops) WITH (lists = {})').format(sql.Literal(cfg['ivfflat_lists'])), cfg['ivfflat_probes']),
                    ('hnsw', 'hnsw_vectors', 'hnsw_cosine',
                     sql.SQL('USING hnsw (embedding vector_cosine_ops) WITH (m = {}, ef_construction = {})').format(sql.Literal(cfg['hnsw_m']), sql.Literal(cfg['hnsw_ef_construction'])), cfg['hnsw_ef_search'])]:
                    start = time.perf_counter_ns()
                    cur.execute(sql.SQL('CREATE INDEX {} ON {} ').format(sql.Identifier(index), sql.Identifier(schema, table)) + definition)
                    conn.commit()
                    build_ms = (time.perf_counter_ns() - start) / 1_000_000
                    cur.execute('SELECT pg_relation_size(%s::regclass)', (f'{schema}.{index}',))
                    size = cur.fetchone()[0]
                    conn.commit()
                    record['builds'][method] = {'client_elapsed_ms_including_commit': build_ms, 'index_bytes': size}
                    save()
                    for value in parameters:
                        run_record = experiment(method, table, method + ('.probes' if method == 'ivfflat' else '.ef_search'), value, index)
                        scores = []
                        for result, ground in zip(run_record['queries'], exact['queries']):
                            result['recall_at_k'] = recall(ground['ids'], result['ids'], cfg['k'])
                            scores.append(result['recall_at_k'])
                        run_record['mean_recall_at_k'] = float(np.mean(scores))
                        record['runs'].append(run_record)
                        save()
            record['status'] = 'completed'
            save()
            print('Completed:', destination)
            print('Retained isolated database schema:', schema)
            for item in record['runs']:
                print(item['method'], item['value'], 'p50/p95 ms:', item['latency_ms'], 'mean recall:', item.get('mean_recall_at_k', 'ground truth'))
    except Exception as exc:
        # Do not serialize exception strings: connection errors can contain sensitive
        # connection details. Error type and completed data remain available.
        record['status'] = 'failed'
        record['error_type'] = type(exc).__name__
        save()
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', type=Path, default=ROOT / 'experiments' / 'synthetic_10k.json')
    args = parser.parse_args()
    try:
        run(args.config)
    except Exception as error:
        print('Benchmark failed:', type(error).__name__, '(details omitted to protect connection information).', file=sys.stderr)
        sys.exit(1)
