"""One guarded dispatch tick for the 13 December authorization. Run from $A10. Dry by default."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import csv
import hashlib
import itertools
import re
import subprocess
import sys

from pg_feasibility_check import require, verify

FIRST = {'cli':'26498716', 'streams':'26498718', 'a9':'26498720', 'static':'26498721'}
WAVES = {
    'cli': [('gate','cli'),('gate','ccli')],
    'streams': list(itertools.product(['W3-20261201','W3-20261205','W4-20261201','W5-20261201'],
                                      ['dli_best','ivfflat','e1','hnsw'])),
    'a9': [(d+'-'+w,a) for d in ['arxiv-nomic-768-normalized','coco-nomic-768-normalized',
                                 'landmark-nomic-768-normalized','imagenet-align-640-normalized','dreams']
           for w in ['W2','W1'] for a in ['dli_best','e1','hnsw','cli','ccli']],
    'static': [('768','slmi'),('640','slmi'),('1024','slmi')]}
# Expansion outputs and logs go to brno2 (13 Dec 2026, 19:05 UTC): budejovice1 has 29k of 1M files free.
# Inputs (stages, plans, corpora) stay on budejovice1, read-only; the ledger stays in $A10.
OUT = Path('/storage/brno2/home/nico/lmi-metacentrum/pg-feasibility-out-20261213')
STAGES = {'static': ('pg-static-6dddc24','fefaa72e89586323fcc318f23cfcebead387c516fd007808ba58fb834bb4b6ad'),
          'other': ('pg-feasibility-87fce45','f1da6b868431066074a6682be215564bfe90023e30f47f71e297078abf3afc51')}


def state(ids):
    raw = subprocess.check_output(['qstat','-xf',*ids],text=True,timeout=180)
    records = {}
    for part in raw.split('Job Id: ')[1:]:
        job = part.split()[0]
        attrs = dict(re.findall(r'^\s*(job_state|Exit_status) = (\S+)',part,re.M))
        records[job] = attrs
    require(set(ids)==set(records),'incomplete scheduler response')
    return records


def command(root, stage, wave, key, arm, log):
    require((key,arm) in WAVES[wave], 'outside approved scope')
    settings = f'IN={stage},OUT_ROOT={OUT}'
    args = ['qsub','-o',str(log/'stdout'),'-e',str(log/'stderr')]
    if wave == 'static':
        return args+['-v',settings+f',DIM={key}','pg_static_fixture.pbs']
    settings += f',LMI_ROOT={root.parent}'
    if wave == 'cli':
        return args+['-l','select=2:ncpus=8:mem=96gb:scratch_ssd=100gb:cpu_vendor=amd:cl_zenon=False:cl_halmir=False:cl_turin=False:cl_adan=True',
                     '-l','place=scatter:group=cluster','-l','walltime=03:00:00','-v',
                     settings+f',S=2,ARMS={arm},MODE=gate','task43_dpg.pbs']
    return args+['-v',settings+f',STREAM={key},ARM={arm}','pg_stream_pilot.pbs']


def tick(dispatch):
    root = Path.cwd()
    ledger = root/'pg-feasibility-20261213'/'submissions.tsv'
    with ledger.open() as f:
        lines = list(csv.reader(f,delimiter='\t'))
    jobs = {(w,k,a):j for j,w,k,a in lines}
    require(len(jobs)==len(lines)==len(set(jobs.values())), 'duplicate in ledger')
    for (w,k,a),j in jobs.items():
        require((k,a) in WAVES[w] and re.fullmatch(r'\d+\.pbs-m1\.metacentrum\.cz',j), 'invalid ledger')
    for w in FIRST:
        require(jobs[w,*WAVES[w][0]].split('.')[0]==FIRST[w], 'wrong representative')
    print(datetime.now(timezone.utc),len(jobs),'submitted',flush=True)
    records = state(list(jobs.values()))
    ready, failed = set(), set()
    for (w,k,a),j in jobs.items():
        st = records[j]
        if st['job_state']!='F':
            if (k,a)==WAVES[w][0]:
                print(w,j,st,flush=True)
            continue
        if st.get('Exit_status')!='0':
            failed.add(w)
            print('STOP',w,j,st,flush=True)
        elif (k,a)==WAVES[w][0]:
            try:
                result = verify(w,k,a,j)
            except Exception as exc:
                failed.add(w)
                print('STOP',w,j,repr(exc),flush=True)
            else:
                print(w,j,'verified',result,flush=True)
                ready.add(w)
    for w in WAVES:
        todo = [(k,a) for k,a in WAVES[w] if (w,k,a) not in jobs]
        if w not in ready-failed or not todo:
            continue
        name,pin = STAGES['static' if w=='static' else 'other']
        stage = root/name
        require(hashlib.sha256((stage/'inputs.sha256').read_bytes()).hexdigest()==pin,'stage pin')
        subprocess.run(['sha256sum','-c','--quiet','inputs.sha256'],cwd=stage,check=True)
        for k,a in todo:
            log = OUT/'logs'/f'{w}-{k}-{a}'
            args = command(root,stage,w,k,a,log)
            if not dispatch:
                print('eligible',w,k,a)
                continue
            # Atomic reservation. An ambiguous qsub outcome requires human reconciliation.
            log.mkdir()
            job = subprocess.check_output(args,cwd=stage,text=True).strip()
            require(re.fullmatch(r'\d+\.pbs-m1\.metacentrum\.cz',job),'ambiguous scheduler receipt')
            with ledger.open('a') as f:
                print(job,w,k,a,sep='\t',file=f)
            print(job,w,k,a,flush=True)
    return 2 if failed else 0


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dispatch',action='store_true')
    sys.exit(tick(parser.parse_args().dispatch))
