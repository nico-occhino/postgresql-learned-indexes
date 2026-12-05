"""Independent A11 collection-path versus A8 Stage B row-equality recount.

Only test-panel (batch, query, budget) keys enter the comparison.  The A8
``scored`` field and A11 ``scored_total`` field are both scored-vector work;
``recall30_g1`` is the integer stored-representation G1 hit count.  Every
consumed row file is checked against its own immutable archive manifest.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

A8_JOBS = {
    ('W1', 'CLI'): 'cli-primary-W1-20261201-CLI-26159196.pbs-m1.metacentrum.cz',
    ('W1', 'C-CLI'): 'cli-primary-W1-20261201-C-CLI-26159222.pbs-m1.metacentrum.cz',
    ('W2', 'CLI'): 'cli-primary-W2-20261201-CLI-26159198.pbs-m1.metacentrum.cz',
    ('W2', 'C-CLI'): 'cli-primary-W2-20261201-C-CLI-26159224.pbs-m1.metacentrum.cz',
}


def manifest(path):
    result = {}
    for line in path.read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        name = name.removeprefix('./')
        if name in result:
            raise ValueError(f'duplicate checksum entry: {name}')
        result[name] = digest
    return result


def checked_rows(path, expected):
    if expected is None:
        raise ValueError(f'file omitted from SHA256SUMS: {path}')
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for line in source:
            digest.update(line)
            yield json.loads(line)
    if digest.hexdigest() != expected:
        raise ValueError(f'row checksum mismatch: {path}')


def range_from_part(part):
    value = part.get('queries', 'all')
    if value == 'all':
        return 0, 1000
    low, high = map(int, value.split(':'))
    if not 0 <= low < high <= 1000:
        raise ValueError(f'invalid query range: {value}')
    return low, high


def recount_group(parts, a8_path, root):
    a8_hashes = manifest(a8_path / 'SHA256SUMS')
    a8 = {}
    for row in checked_rows(a8_path / 'rows.jsonl', a8_hashes.get('rows.jsonl')):
        if row['set'] != 'test':
            continue
        key = (int(row['batch']), int(row['query']), int(row['budget']))
        if key in a8:
            raise ValueError(f'duplicate A8 key: {key}')
        a8[key] = (int(row['scored']), int(row['recall30_g1']))
    if not a8:
        raise ValueError('empty A8 test panel')

    coverage = set()
    seen = set()
    part_results = []
    totals = defaultdict(int)
    for part in parts:
        low, high = range_from_part(part)
        overlap = coverage.intersection(range(low, high))
        if overlap:
            raise ValueError(f'overlapping part ranges: {part["job"]}')
        coverage.update(range(low, high))
        run = Path(part['path'].replace('$ROOT', str(root)))
        archive = run.parent
        hashes = manifest(archive / 'SHA256SUMS')
        counts = defaultdict(int)
        for batch in range(21):
            file = run / f'batch_{batch:02d}' / 'rows.jsonl'
            relative = str(file.relative_to(archive))
            for row in checked_rows(file, hashes.get(relative)):
                if row['set'] != 'test':
                    continue
                query = int(row['query'])
                if not low <= query < high:
                    raise ValueError(f'query outside part range: {part["job"]}, {query}')
                key = (batch, query, int(row['budget']))
                if key in seen:
                    raise ValueError(f'duplicate A11 key: {key}')
                seen.add(key)
                if key not in a8:
                    raise ValueError(f'A11 key absent from A8: {key}')
                old_work, old_recall = a8[key]
                work = int(row['scored_total']) == old_work
                recall = int(row['recall30_g1']) == old_recall
                counts['shared_rows'] += 1
                counts['equal_work'] += work
                counts['equal_recall'] += recall
                counts['equal_rows'] += work and recall
        record = {'workload': part['workload'], 'arm': part['arm'],
                  'queries': part.get('queries', 'all'), 'job': part['job'],
                  **counts}
        part_results.append(record)
        for field in ('shared_rows', 'equal_work', 'equal_recall', 'equal_rows'):
            totals[field] += counts[field]
    if coverage != set(range(1000)):
        raise ValueError('A11 parts do not cover the full query panel')
    if seen != set(a8):
        raise ValueError(f'A11/A8 key inventories differ: {len(seen)} versus {len(a8)}')
    return dict(totals), part_results


def recount(inputs, root, reference):
    groups = defaultdict(list)
    for part in inputs['runs']:
        if part['arm'] in ('CLI', 'C-CLI'):
            groups[part['workload'], part['arm']].append(part)
    if set(groups) != set(A8_JOBS) or sum(map(len, groups.values())) != 16:
        raise ValueError('A11 inventory is not the frozen sixteen parts')
    summaries, parts, mismatches = [], [], []
    reference_summary = {(r['workload'], r['arm']): r for r in reference['summary']}
    reference_parts = {(r['workload'], r['arm'], r['job']): r for r in reference['parts']}
    for key in sorted(groups):
        counts, records = recount_group(groups[key], root / 'cli-20261128/results' / A8_JOBS[key], root)
        summary = {'workload': key[0], 'arm': key[1], **counts}
        summaries.append(summary)
        parts.extend(records)
        expected = reference_summary[key]
        for field in ('shared_rows', 'equal_work', 'equal_recall', 'equal_rows'):
            if summary[field] != expected[field]:
                mismatches.append({'key': key, 'field': field,
                                   'independent': summary[field], 'reference': expected[field]})
        for record in records:
            expected_part = reference_parts[record['workload'], record['arm'], record['job']]
            for field in ('shared_rows', 'equal_work', 'equal_recall', 'equal_rows'):
                if record[field] != expected_part[field]:
                    mismatches.append({'key': record['job'], 'field': field,
                                       'independent': record[field], 'reference': expected_part[field]})
    return {'status': 'AGREE' if not mismatches else 'DISAGREE',
            'parts': parts, 'summary': summaries, 'mismatches': mismatches}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('inputs', type=Path)
    p.add_argument('root', type=Path)
    p.add_argument('reference', type=Path)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    result = recount(json.loads(a.inputs.read_text()), a.root,
                     json.loads(a.reference.read_text()))
    with a.output.open('x') as out:
        json.dump(result, out, indent=2)
    print(result['status'], len(result['parts']), len(result['mismatches']))
    if result['mismatches']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
