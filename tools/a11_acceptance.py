"""Check A11 attained batches and archived per-batch medians independently."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from a11_independent import load


def compare(data, reference, numerical):
    issues = []
    if numerical['status'] != 'AGREE' or numerical['checks'] != 66:
        issues.append('R/CI/per-arm comparison did not pass all 66 fields')
    expected_batches = set(range(1, 21))
    for (workload, arm), rows in data.items():
        archived = reference['arms'][f'{workload}/{arm}']
        if len(rows) != archived['attained'] or len(rows) != archived['batches']:
            issues.append(f'arm coverage differs: {workload}/{arm}')
        if set(rows) != expected_batches:
            issues.append(f'arm batch set differs: {workload}/{arm}')
    per_batch_checked = 0
    for comp in reference['comparisons']:
        label = f"{comp['workload']}/{comp['X']}/{comp['Y']}"
        x = data[comp['workload'], comp['X']]
        y = data[comp['workload'], comp['Y']]
        shared = sorted(set(x) & set(y))
        if shared != comp['batches']:
            issues.append(f'{label}: attained batches differ')
        if len(shared) != comp['attained_both']:
            issues.append(f'{label}: attained count differs')
        if len(shared) / 20 != comp['attained_share']:
            issues.append(f'{label}: attained share differs')
        if comp['resamples_not_reached'] != 0:
            issues.append(f'{label}: resample attainment differs')
        if expected_batches - set(shared):
            issues.append(f'{label}: unexpected not-attained batches')
        for batch in shared:
            for side, arm in (('X', x), ('Y', y)):
                per_batch_checked += 1
                actual = arm[batch]['latency']
                expected = comp['per_batch'][str(batch)][side]
                if actual != expected:
                    issues.append(f'{label}: batch {batch} {side}: {actual} != {expected}')
    return {'status': 'AGREE' if not issues else 'DISAGREE',
            'comparisons': len(reference['comparisons']),
            'per_batch_medians_checked': per_batch_checked,
            'attained_batches': list(range(1, 21)),
            'not_attained_batches': [],
            'issues': issues}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('manifest')
    parser.add_argument('root')
    parser.add_argument('reference')
    parser.add_argument('numerical')
    parser.add_argument('output')
    args = parser.parse_args()
    data, _ = load(json.load(open(args.manifest)), Path(args.root))
    result = compare(data, json.load(open(args.reference)),
                     json.load(open(args.numerical)))
    with open(args.output, 'x') as out:
        json.dump(result, out, indent=2)
    print(result['status'], result['per_batch_medians_checked'], flush=True)
    if result['issues']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
