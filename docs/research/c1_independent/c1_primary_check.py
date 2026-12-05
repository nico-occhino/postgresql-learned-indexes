"""Independent C1 check of the affected primary W1 DLI-best/HNSW latency cell."""
import argparse
import json
import math
from pathlib import Path

from a12_independent import POLICY, checked_jsonl, read_manifest
from analyze import read_arm, estimate


def near(a, b):
    return math.isfinite(a) and math.isfinite(b) and abs(a-b) <= 1e-9 * max(abs(a), abs(b), 1e-300)


def arm_spec(run, root):
    directory = Path(run['dir'].replace('$ROOT', str(root)))
    archive = directory.parent
    hashes = read_manifest(archive / 'SHA256SUMS')
    files = []
    for batch in range(1, 21):
        for kind, filename in (('work', 'rows.jsonl'), ('timed', 'timed_rows.jsonl')):
            path = directory / f'batch_{batch:02d}' / filename
            name = str(path.relative_to(archive))
            if name not in hashes:
                raise ValueError(f'not checksummed: {name}')
            files.append({'path': str(path), 'sha256': hashes[name],
                          'kind': kind, 'batch': batch})
    first = directory / 'batch_01' / 'rows.jsonl'
    budgets = sorted({int(row['budget']) for row in checked_jsonl(archive, first, hashes)
                      if row['set'] == 'test' and row['policy'] == POLICY[run['arm']]
                      and int(row['budget']) > 0})
    if not budgets:
        raise ValueError('empty search grid')
    return {'name': run['arm'], 'gate': 'pass', 'plan_sha256': 'shared-W1-plan',
            'batches': list(range(1, 21)), 'grid': budgets,
            'query_ids': list(range(1000)), 'files': files, 'panel': 'test',
            'policy': POLICY[run['arm']]}


def run(inputs, root, reference):
    selected = {(r['workload'], r['seed'], r['arm']): r for r in inputs['runs']}
    x = read_arm(arm_spec(selected['W1', 20261201, 'DLI-best'], root), Path('.'))
    y = read_arm(arm_spec(selected['W1', 20261201, 'HNSW'], root), Path('.'))
    estimated = estimate(x, y, list(range(1, 21)), 'A9-B', 30)
    ours = estimated['metrics']['latency']
    peer = reference['family_B']['W1/20261201/test/HNSW']['latency']
    problems = []
    maximum = 0.0
    for field in ('R',):
        a, b = ours[field], peer[field]
        maximum = max(maximum, abs(a-b)/max(abs(a), abs(b), 1e-300))
        if not near(a, b): problems.append({'field': field, 'ours': a, 'peer': b})
    for field in ('ci95', 'ci_bonferroni'):
        for index, (a, b) in enumerate(zip(ours[field], peer[field])):
            maximum = max(maximum, abs(a-b)/max(abs(a), abs(b), 1e-300))
            if not near(a, b): problems.append({'field': f'{field}[{index}]', 'ours': a, 'peer': b})
    for field, a, b in (
        ('attained_share', estimated['attained_share'], peer['attained_share']),
        ('attained_batches', estimated['joint_batches'], peer['batches']),
        ('resamples_not_reached', ours['resamples_not_reached'], peer['resamples_not_reached']),
        ('decision', ours['decision'], peer['decision']),
    ):
        if a != b: problems.append({'field': field, 'ours': a, 'peer': b})
    for batch in range(1, 21):
        for side, index in (('A', 0), ('B', 1)):
            ours_ns = estimated['batches'][batch][index]['p50_ms'] * 1e6
            peer_ns = peer['per_batch'][str(batch)][side]
            if not near(ours_ns, peer_ns):
                problems.append({'field': f'batch_{batch}.{side}', 'ours': ours_ns, 'peer': peer_ns})
    return {'status': 'AGREE' if not problems else 'DISAGREE', 'maximum_relative': maximum,
            'R': ours['R'], 'ci95': ours['ci95'], 'ci_bonferroni': ours['ci_bonferroni'],
            'attained_batches': estimated['joint_batches'], 'problems': problems}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('inputs', type=Path)
    p.add_argument('root', type=Path)
    p.add_argument('reference', type=Path)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    result = run(json.loads(a.inputs.read_text()), a.root,
                 json.loads(a.reference.read_text()))
    with a.output.open('x') as out:
        json.dump(result, out, indent=2)
    print(result['status'], result['maximum_relative'], flush=True)
    if result['problems']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
