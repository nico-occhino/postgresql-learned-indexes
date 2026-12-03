"""Run the frozen-plan batches 0–4 as a local pre-data correctness gate."""
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
import json, os, sys
import psycopg
from native.dli.experiments.r3_validation import load_plan, run, sha256
from native.dli.experiments.validate_r3_validation import validate

plan_dir, reference, corpus, out = map(Path, sys.argv[1:])
if sha256(corpus) != 'f5868d6e002a6e73aea47491ee040a70a151406fe9e4552292428e2bfe0616e5':
    raise ValueError('wrong frozen corpus')
plan = load_plan(plan_dir, reference)
if (plan['scenario'], plan['rows'], plan['seed']) != ('constant_r', 1_000_000, 20261121):
    raise ValueError('wrong frozen plan')
args = SimpleNamespace(plan=plan_dir, corpus=corpus, snapshots=5, arms=['e1'], threads=4,
                       primary_window=None, late_timing=False, bucket_fixture=False,
                       scenario='constant_r', source_rows=plan['rows'])
out.mkdir()
with ExitStack() as stack:
    streams = {n: stack.enter_context((out / (n+'.jsonl')).open('x')) for n in
               ('plans','known','gates','batches','rows','publications-e1','cleanup')}
    db = stack.enter_context(psycopg.connect(autocommit=True, prepare_threshold=None))
    run(db, args, plan, streams)
(out/'COMPLETE').write_text('pre-data prefix gate completed\n')
report=validate(out, plan, ['e1'], 5, plan_dir=plan_dir)
(out/'independent_validation.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
if not report['known_answer_pass'] or not report['brackets_pass']:
    raise SystemExit('validation did not pass')
print('PASS: independent validation, known answers and brackets')
