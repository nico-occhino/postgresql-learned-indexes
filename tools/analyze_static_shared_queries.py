#!/usr/bin/env python3
"""Offline paired comparison of archived PostgreSQL and Qdrant SISAP23 runs.

This tool intentionally reads existing immutable run artifacts.  It does not
connect to either database, execute queries, or make a new benchmark claim.
"""
import argparse
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path


def ids(value):
    value = value.strip().strip('{}')
    return [int(part) for part in value.split(',') if part]


def percentile(values, p):
    # Match NumPy's linear quantile convention without adding NumPy as a tool dependency.
    values = sorted(values)
    if not values:
        return None
    rank = (len(values) - 1) * p
    lo = int(rank)
    hi = min(lo + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (rank - lo)


def recall(found, truth, k):
    truth_k = set(truth[:k])
    return len(set(found[:k]) & truth_k) / k


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--postgres-csv', type=Path, required=True)
    parser.add_argument('--qdrant-jsonl', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()

    # The PostgreSQL runner assigns qids 1..20 to warm-up source rows 20..39,
    # qids 21..60 to source rows 1000..1039, and qids 61..140 to 2000..2079.
    def source_row(qid):
        if 21 <= qid <= 60:
            return qid + 979
        if 61 <= qid <= 140:
            return qid + 1939
        raise ValueError(f'Unexpected PostgreSQL evaluation qid {qid}')

    pg = defaultdict(dict)
    with args.postgres_csv.open(newline='', encoding='utf-8') as stream:
        for row in csv.DictReader(stream):
            qid = int(row['qid'])
            if not 21 <= qid <= 140:
                continue
            key = (row['method'], int(row['effort']), source_row(qid))
            if key in pg:
                raise ValueError(f'Duplicate PostgreSQL observation {key}')
            pg[key] = {'ids': ids(row['ids']), 'ms': float(row['ms'])}

    qdrant = {}
    with args.qdrant_jsonl.open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            source = int(row['query_row'])
            if 1000 <= source <= 1039 or 2000 <= source <= 2079:
                if source in qdrant:
                    raise ValueError(f'Duplicate Qdrant source row {source}')
                qdrant[source] = {
                    'ids': [int(i) for i in row['result_ids_1_based']],
                    'gold': [int(i) for i in row['gold_ids_1_based']],
                    'latency_ms': int(row['latency_http_ns']) / 1e6,
                }

    exact = {source: pg[('exact', 0, source)]['ids'] for source in qdrant if ('exact', 0, source) in pg}
    shared = sorted(set(qdrant) & set(exact))
    if len(shared) != 120:
        raise ValueError(f'Expected 120 shared query rows with exact truth, found {len(shared)}')

    exact_overlap = [recall(exact[q], qdrant[q]['gold'], 10) for q in shared]
    cohorts = {
        'all_shared': shared,
        'validation': [q for q in shared if 1000 <= q <= 1039],
        'test': [q for q in shared if 2000 <= q <= 2079],
    }
    reports = []
    configs = sorted({(method, effort) for method, effort, _ in pg if method != 'exact'})
    for method, effort in configs:
        for cohort, rows in cohorts.items():
            observations = [pg[(method, effort, q)] for q in rows]
            if len(observations) != len(rows):
                raise ValueError(f'Incomplete PostgreSQL observations: {method}/{effort}/{cohort}')
            r_pg10 = [recall(o['ids'], exact[q], 10) for q, o in zip(rows, observations)]
            r_pg30 = [recall(o['ids'], exact[q], 30) for q, o in zip(rows, observations)]
            r_gold10 = [recall(o['ids'], qdrant[q]['gold'], 10) for q, o in zip(rows, observations)]
            latencies = [o['ms'] for o in observations]
            reports.append({
                'engine': 'PostgreSQL', 'method': method, 'parameter': effort, 'cohort': cohort,
                'n': len(rows),
                'recall_at_10_vs_pg_exact_mean': statistics.mean(r_pg10),
                'recall_at_30_vs_pg_exact_mean': statistics.mean(r_pg30),
                'recall_at_10_vs_qdrant_official_gold_mean': statistics.mean(r_gold10),
                'server_latency_ms': {'p50': percentile(latencies,.50), 'p95': percentile(latencies,.95), 'p99': percentile(latencies,.99)},
            })

    for cohort, rows in cohorts.items():
        qlat = [qdrant[q]['latency_ms'] for q in rows]
        qrec = [recall(qdrant[q]['ids'], exact[q], 10) for q in rows]
        qgold = [recall(qdrant[q]['ids'], qdrant[q]['gold'], 10) for q in rows]
        reports.append({
            'engine': 'Qdrant', 'method': 'accepted frozen LMI route', 'parameter': 'accepted campaign; query settings not inferred here',
            'cohort': cohort, 'n': len(rows),
            'recall_at_10_vs_pg_exact_mean': statistics.mean(qrec),
            'recall_at_10_vs_qdrant_official_gold_mean': statistics.mean(qgold),
            'http_latency_ms': {'p50': percentile(qlat,.50), 'p95': percentile(qlat,.95), 'p99': percentile(qlat,.99)},
        })
    report = {
        'purpose': 'Offline paired reanalysis; no database queries or benchmark rerun.',
        'postgres_run': '25751324.pbs-m1.metacentrum.cz',
        'qdrant_campaign': 'Qdrant work/phase_s3/sisap2023/10m-f16',
        'shared_source_query_rows': shared,
        'shared_query_count': len(shared),
        'exact_pg_top10_overlap_with_qdrant_official_gold': {
            cohort: {
                'n': len(rows),
                'mean': statistics.mean(recall(exact[q], qdrant[q]['gold'], 10) for q in rows),
                'all_10_ids_equal_queries': sum(recall(exact[q], qdrant[q]['gold'], 10) == 1 for q in rows),
                'minimum_query_recall': min(recall(exact[q], qdrant[q]['gold'], 10) for q in rows),
            } for cohort, rows in cohorts.items()
        },
        'configurations': reports,
        'interpretation': 'Cross-reference recall and paired query rows are directly analyzable; latency is a separate server-vs-HTTP timing boundary and must not be interpreted as an engine speed ratio.',
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'queries': len(shared), 'output': str(args.output), 'exact_gold_mean_overlap': statistics.mean(exact_overlap), 'configurations': len(reports)}, indent=2))


if __name__ == '__main__':
    main()
