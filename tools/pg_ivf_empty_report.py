"""Report W4/W5 IVFFlat empty replies. Never combine partial windows with replacements."""
import csv
import hashlib
import json
from pathlib import Path
import sys
from pg_ivf_empty import GRID, REPLACES, check


def report(plan, latest):
    table = {}
    for w in plan:
        if w['arm'] != 'ivfflat' or w['study'] not in ('w4','w5'):
            continue
        key = w['id']
        event = latest[key]
        measured = event['status']=='passed'
        counts = {}
        if measured and key in REPLACES:
            check(event['attempt']==2)
            folder=Path(event['out'])/('pg-primary-'+key+'-'+event['job'])
            manifest=(folder/'SHA256SUMS').read_bytes()
            check(hashlib.sha256(manifest).hexdigest()==event['detail'])
            digest, = [l.split()[0] for l in manifest.decode().splitlines()
                       if l.split()[1].removeprefix('./')=='ivfflat/empty_counts.json']
            raw=(folder/'ivfflat/empty_counts.json').read_bytes()
            check(hashlib.sha256(raw).hexdigest()==digest)
            for r in json.loads(raw):
                pair=r['batch'],r['budget']
                check(pair not in counts)
                counts[pair]=(r['measured'],r['warmup'])
        start,end=map(int,w['queries'].split(':'))
        for batch in range(*map(int,w['batches'].split(':'))):
            for probe in GRID:
                cell=table.setdefault((w['workload'],batch,probe),[])
                # The original gate rejected all empty replies, including warm-ups.
                values=counts.pop((batch,probe)) if measured and key in REPLACES else (0,0)
                check(all(type(n) is int and 0<=n<=end-start for n in values))
                cell.append((start,end,measured,values,event['job'].split('.')[0]))
        check(not counts)
    for (wl,b,k),parts in sorted(table.items()):
        pos=verified=hits=warm=0
        for start,end,passed,(n,m),job in sorted(parts):
            check(start==pos and start<end<=1000)
            pos=end
            if passed:
                verified+=end-start
                hits+=n
                warm+=m
        check(pos==1000)
        yield (wl,b,k,verified,hits if verified==1000 else 'pending',
               warm if verified==1000 else 'pending','+'.join(x[-1] for x in sorted(parts)))


if __name__=='__main__':
    root=Path(sys.argv[2])
    latest={e['id']:e for s in ('w4','w5') for e in map(json.loads,(root/(s+'.jsonl')).read_text().splitlines())}
    rows=list(report(json.loads(Path(sys.argv[1]).read_text()),latest))
    check(len(rows)==42*len(GRID))
    writer=csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow(['workload','batch','probes','verified_queries','empty_measured','empty_warmup','pbs_jobs'])
    writer.writerows(rows)
