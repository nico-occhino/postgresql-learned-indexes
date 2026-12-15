"""Coverage report and input lists for pg_primary_analysis.py. Reads ledgers and archives, changes neither.

    python3 -B tools/pg_primary_inputs.py coverage --root ROOT --plan WINDOWS.json
    python3 -B tools/pg_primary_inputs.py STUDY --root ROOT --plan WINDOWS.json --out-root OUT --hosts HOSTS.json
        --output INPUTS.json

A list is written only when every needed window has a verified archive in the dispatch ledger.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
from pg_delete_analysis import GRIDS, job_number
from pg_primary_analysis import LLAMA, SCOPE, needed, series
from pg_primary_dispatch import digest, outpath, require

DOC = Path(__file__).resolve().parents[1]/'docs/research/task43'
DPG_PLAN = 'b152106545873b531529d951847a6a6b85cda5afa8148c2f8e2fdfbe0a5d34a6'


def pins(path):  # as in pg_stream_pilot, which needs psycopg
    return dict(reversed(l.split()) for l in path.read_text().splitlines())


def ledger(state):
    """Latest event and every reservation of each window, plus every job that ended without admission."""
    last, stage, rejected = {}, {}, []
    for path in sorted(state.glob('*.jsonl')):
        for e in map(json.loads, path.read_text().splitlines()):
            last[e['id']] = e
            if e['status'] == 'reserved':
                stage[e['id'],e['attempt']] = e['detail']
            if e['status'] in ('failed','cut'):
                rejected.append(e)
    return last, stage, rejected


def coverage(plan, last):
    """Window counts only. No archive is opened and no result is read."""
    rows = defaultdict(Counter)
    open_windows = []
    for w in plan:
        status = last.get(w['id'],{}).get('status','not submitted')
        rows[series(w)][status] += 1
        if status != 'passed':
            open_windows.append((w['id'], status))
    return rows, open_windows


def stream_plan(root, w):
    """Path and pinned digest of the replayed plan."""
    if w['study'] == 'a9':
        rel = f"plans/{w['dataset']}-{w['workload']}/plan.json"
        return root/'a9-20261130'/rel, pins(DOC/'a9pg/inputs-a9.sha256')[rel]
    rel = f"{w['workload']}-{w['seed']}/plan.json"
    return (root/'final-benchmark-20261126/plans'/rel,
            DPG_PLAN if w['study'] == 'a14.3' else pins(DOC/'stream_plans.sha256')[rel])


def entry(w, e, commit, root, out, hosts):
    job = job_number(e['job'])
    d = outpath(out, w, e['job'])
    sums = {l.split(maxsplit=1)[1].removeprefix('./'): l.split()[0] for l in (d/'SHA256SUMS').read_text().splitlines()}
    path, pin = stream_plan(root, w)
    require(digest(path) == pin, 'plan pin')
    p = json.loads(path.read_text())
    low, high = map(int, w['batches'].split(':'))
    panel = hashlib.sha256()
    for b in range(low, high):
        panel.update(p['files'][p['batches'][b]['sets'][w['panel']]['queries']].encode())
    if w['study'] == 'a14.3':
        probes = [json.loads(f.read_text()) for f in sorted((d/'nodes').glob('*.probe.json'))]
        nodes, cpus = [x['host'].split('.')[0] for x in probes], sorted({x['cpu_model'].strip() for x in probes})
    else:
        nodes, cpus = hosts.get(job,{}).get('hosts',[]), [(d/'cpu.txt').read_text().split(':',1)[1].strip()]
    require(len(cpus) == 1, 'mixed processors')
    clusters = sorted({re.match('[a-z]+', n)[0] for n in nodes})
    require(len(clusters) <= 1, 'mixed clusters')
    arm = w['arm']
    metric = {'agnews-mxbai-1024-euclidean':'euclid','llama-128-ip':'dot'}.get(w['dataset'],'cosine')
    return dict(job=job, dir='$OUT/'+d.name, sha256sums_sha256=digest(d/'SHA256SUMS'), build='26336463',
                source_commit=commit, dataset=w['dataset'], dimension=p.get('dim',768), metric=metric,
                workload=w['workload'], seed=w['seed'], arm=arm, S=w['S'], panel=w['panel'], batches=w['batches'],
                queries=w['queries'], plan_sha256=pin, panel_sha256=panel.hexdigest(),
                gold_sha256=sums[arm+'/oracle.jsonl'], grid=GRIDS[arm],
                cleanup='VACUUM after every delete batch' if arm in ('hnsw','ivfflat','slmi','slmi4') else 'native',
                cluster=clusters[0] if clusters else None, cpu=cpus[0])


def build(study, plan, state, root, out, hosts, plan_sha):
    last, stage, rejected = ledger(state)
    windows = needed(plan, study)
    missing = [(w['id'], last.get(w['id'],{}).get('status','not submitted')) for w in windows
               if last.get(w['id'],{}).get('status') != 'passed']
    require(not missing, f'{study} incomplete: {missing}')
    commits = {}
    for f in sorted(state.glob('approval*.json')):
        for s in json.loads(f.read_text())['studies'].values():
            require(commits.setdefault(s['sha256'], s['commit']) == s['commit'], 'stage commit')
    runs = []
    for w in windows:
        e = last[w['id']]
        runs.append(entry(w, e, commits[stage[w['id'],e['attempt']]], root, out, hosts))
    passed = {w['id']: job_number(last[w['id']]['job']) for w in windows}
    rows = [dict(job=job_number(e['job']), window=e['id'], reason=e['detail'], replacement_job=passed.get(e['id']))
            for e in rejected if any(e['id'].startswith(s+'-') for s in SCOPE[study])]
    if study == 'a9':
        rows += [dict(job=job_number(last[w['id']]['job']), window=w['id'], replacement_job=None,
                      reason='Llama W1 HNSW stream incomplete, excluded whole') for w in plan
                 if w['stream'] == LLAMA and last[w['id']]['status'] == 'passed']
    return dict(study=study, complete=True, windows_sha256=plan_sha,
                not_admitted=sorted(rows, key=lambda r: (r['window'], r['job'])), runs=runs)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('study', choices=[*SCOPE,'coverage'])
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--plan', type=Path, required=True)
    for flag in ('--out-root','--hosts','--output'):
        p.add_argument(flag, type=Path)
    a = p.parse_args()
    plan = json.loads(a.plan.read_text())
    state = a.root/'a10-20261202/pg-primary-dispatch-20261213'
    if a.study == 'coverage':
        rows, open_windows = coverage(plan, ledger(state)[0])
        for k, v in sorted(rows.items()):
            print(k, dict(v))
        print(*(' '.join(x) for x in open_windows), sep='\n')
        return
    data = build(a.study, plan, state, a.root, a.out_root.resolve(), json.loads(a.hosts.read_text()), digest(a.plan))
    with a.output.open('x') as f:
        json.dump(data, f, indent=1)
        f.write('\n')


if __name__ == '__main__':
    main()
