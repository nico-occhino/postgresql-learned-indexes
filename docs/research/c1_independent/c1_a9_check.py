"""Recompute the C1-affected A9 imagenet cells from frozen admitted rows."""
import argparse
import json
from pathlib import Path

from analyze import analyze, FAMILY_SIZES
from normalize_agreement import independent, peer
from compare import compare

DATASET = 'imagenet-align-640-normalized'


def main():
    p = argparse.ArgumentParser()
    p.add_argument('execution_manifest', type=Path)
    p.add_argument('reference', type=Path)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    execution = json.loads(a.execution_manifest.read_text())
    chosen = [c for c in execution['comparisons'] if c['dataset'] == DATASET]
    if not chosen or execution['family_sizes'] != FAMILY_SIZES:
        raise ValueError('missing imagenet schedule or changed family sizes')
    raw = analyze({'family_sizes': FAMILY_SIZES, 'comparisons': chosen}, Path('.'))
    reference = json.loads(a.reference.read_text())
    reference['comparisons'] = [c for c in reference['comparisons'] if c['dataset'] == DATASET]
    left, right = independent(raw), peer(reference)
    verdict = compare(left, right)
    values = []
    for cell in left['comparisons']:
        metric = cell['comparison'][2]
        v = cell['metrics'][metric]
        values.append({'workload': cell['workload'], 'family': cell['family'],
                       'X': cell['comparison'][0], 'Y': cell['comparison'][1],
                       'metric': metric, 'R': v['R'], 'ci95': v['ci95'],
                       'ci_bonferroni': v['ci_bonferroni'],
                       'resamples_not_reached': v['resamples_not_reached'],
                       'decision': v['decision'], 'labels': cell['label']})
    result = {'status': 'AGREE' if verdict['pass'] else 'DISAGREE',
              'scheduled_comparisons': len(chosen), 'metric_rows': len(values),
              'mismatches': verdict['mismatches'], 'values': values}
    with a.output.open('x') as out:
        json.dump(result, out, indent=2, allow_nan=False)
    print(result['status'], result['metric_rows'], len(result['mismatches']), flush=True)
    if result['mismatches']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
