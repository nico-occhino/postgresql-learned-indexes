"""100K CLI local and distributed gate. Never infer equivalence from different models."""
import json
from pathlib import Path
import sys


def require(ok, label):
    if not ok:
        raise ValueError(label)


def rows(path, name):
    return [json.loads(l) for l in (path / (name + '.jsonl')).read_text().splitlines()]


def compare(local, remote):
    for p in (local, remote):
        gate = json.loads((p / 'gates.json').read_text())
        require(gate['pass'] and gate['S'] == 2 and gate['counts'] == dict(
            membership=42, global_oracle_independent=192, exhaustive_global=192,
            exhaustive_shard=384, named_plans=108, accounting=3456), 'incorrect gate totals')
    batches = [rows(p, 'batches') for p in (local, remote)]
    matched = {}
    for b in range(21):
        a, c = [batch[b] for batch in batches]
        require(a['batch'] == c['batch'] == b and a['live_sha256_u32le'] == c['live_sha256_u32le'], 'live')
        require(len(a['shards']) == len(c['shards']) == 2, 'shards')
        for x, y in zip(a['shards'], c['shards']):
            require(x['live_sha256_u32le'] == y['live_sha256_u32le'], 'shard membership')
        matched[b] = all(x['model_sha256'] == y['model_sha256'] for x, y in zip(a['shards'], c['shards']))
    def keyed(p, name, keys):
        data = rows(p, name)
        table = {tuple(r[k] for k in keys): r for r in data}
        require(len(table) == len(data), 'duplicate row')
        return table
    for name, keys, fields, count in [
            ('oracle', ['batch','query'], ['gold','ties'], 192),
            ('rows', ['batch','query','budget'], ['scored_total','recall30_g1'], 3456)]:
        a, c = [keyed(p, name, keys) for p in (local, remote)]
        require(len(a) == count and a.keys() == c.keys(), name)
        differences = [k for k in a if any(a[k][f] != c[k][f] for f in fields)]
        if differences:
            print(json.dumps(dict(table=name, differences=len(differences), first=differences[0],
                                  same_models=sum(matched[k[0]] for k in differences))))
            raise ValueError('oracle or matched-model discrepancy' if name == 'oracle' or any(
                matched[k[0]] for k in differences) else 'independent training drift, author review required')
    print(json.dumps(dict(parity='PASS', differing_models=[b for b in matched if not matched[b]])))


if __name__ == '__main__':
    compare(Path(sys.argv[1]), Path(sys.argv[2]))
