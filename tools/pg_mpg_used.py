"""Frozen four-cell sensitivity. Use only after PBS exit and archive admission."""
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from native.dli.experiments.task43_memory_budget import budget_table, require_cgroup_limits

PIN='510f7f946b2a4e7d5d1cecbd2e61df6b4078c6a1d2537c7708184feb7468e3c5'
DOC=Path(__file__).resolve().parents[1]/'docs/research/task43/mpg/page-census-20261213'
ARMS={'e1':(5684077882,28000,'b63999891675a0c7fc4be77cbe959216d741784fc2216bfd340b46f5819be356'),
      'dli_best':(6278718778,20000,'e67af508231eda964ef4d65f2a04b0a2c2f9a95f8f02735980292b8c48e2d587')}
JOBS={('e1',.5):26505456,('dli_best',.5):26505457,('e1',.25):26505459,('dli_best',.25):26505460}


def check(condition,label):
    if not condition: raise ValueError(label)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def used(arm):
    c=read(DOC/arm/'census.json')
    check((c['generation'],c['block_bytes'],c['pending_retired_pages'])==(201,8192,0),'census')
    return ARMS[arm][0]-8192*(c['reusable_pages']+c['unclassified_unreachable_pages'])


def evaluate(d,arm,f,new,pin):
    F,knob,snapshot=ARMS[arm]
    U=used(arm)
    budget=budget_table(423067648,U if new else F,shared_buffers_bytes=268435456)[1 if f==.5 else 2]
    limit=budget['budget_bytes']
    check(sha(d/'SHA256SUMS')==pin,'archive digest')
    seen=set()
    for line in (d/'SHA256SUMS').read_text().splitlines():
        h,name=line.split(maxsplit=1)
        p=d/name
        check(p.resolve().is_relative_to(d.resolve()) and p not in seen and sha(p)==h,name)
        seen.add(p)
    for name in ['eval/rows.jsonl','eval/passes.json','eval/gate.json','snapshot.sha256',
                 'cgroup-host.json','cgroup-container.json','cpu.txt','server.log']:
        check(d/name in seen,name)
    check((d/'snapshot.sha256').read_text().strip()==snapshot,'wrong snapshot')
    check('EPYC 9474F ' in (d/'cpu.txt').read_text(),'CPU')
    log=(d/'job.log').read_text()
    check('host=elmu1-' in log and log.strip().endswith('rc=0') and
          'database system is shut down' in (d/'server.log').read_text(),'shutdown')
    for name,k in [('host','limit_verified'),('container','binding_verified')]:
        cg=read(d/f'cgroup-{name}.json')
        obs=cg['observation']
        check(cg[k] is True and obs['version']==1,'binding')
        require_cgroup_limits(limit,obs['memory_limit_bytes'],obs['memory_plus_swap_limit_bytes'])
    check(read(d/'eval/gate.json')=={'pass':True,'inconsistent_rows':0},'gate')
    meta=read(d/'eval/passes.json')
    check((meta['arm'],meta['knob'],meta['batch'],meta['set'],meta['cgroup_limit_bytes'])==
          (arm,knob,20,'test',limit),'window')
    check([p['pass'] for p in meta['passes']]==[1,2,3],'passes')
    rows={}
    for line in (d/'eval/rows.jsonl').read_text().splitlines():
        row=json.loads(line)
        key=row['pass'],row['query']
        check(key not in rows and row['arm']==arm and row['knob']==knob and row['consistent'] is True
              and row['client_ns']>0 and 0<=row['recall30_g1']==row['build_recall30_g1']<=30,'row')
        rows[key]=row
    check(set(rows)=={(p,q) for p in range(1,4) for q in range(1000)},'coverage')
    out=[]
    for m in meta['passes']:
        p=m['pass']
        ns=sorted(rows[p,q]['client_ns'] for q in range(1000))
        hits=[rows[p,q]['recall30_g1'] for q in range(1000)]
        check(m['queries']==1000 and hits==[rows[1,q]['recall30_g1'] for q in range(1000)],'answer')
        io=m.get('server_read_bytes')
        check(io is None or type(io) is int and io>=0,'IO')
        out.append(dict(arm=arm,f=f,queries=1000,recall=sum(hits)/30000,consistent=True,
                        p50_ms=ns[500]/1e6,p95_ms=ns[950]/1e6,read_bytes=io,
                        read_bytes_over_U=io/U if io is not None and p>1 else None,
                        major_faults=m.get('server_major_faults'),cgroup_peak=m.get('cgroup_peak'),
                        limit=limit,budget_mib=budget['budget_mib'],U_bytes=U,**{'pass':p}))
    return out,[rows[1,q]['recall30_g1'] for q in range(1000)],meta['settings']


def main(old,new,out):
    base=old/'task43-analysis-mpg/mpg_inputs.json'
    check(sha(base)==PIN,'released inputs')
    doc=read(base)
    inputs=dict(study='mpg-used',complete=True,not_admitted=[],evals=[],released_sha256=PIN)
    for key in ('builds','base'):
        inputs[key]=[r for r in doc[key] if r['arm'] in ARMS]
    pairs=[]
    for (arm,f),job in JOBS.items():
        ref,=[r for r in doc['evals'] if r['arm']==arm and r['f']==f]
        a,hits,settings=evaluate(old/Path(ref['dir']).name,arm,f,False,ref['sha256sums_sha256'])
        d,=new.glob(f'mpg-eval-{arm}-*-{job}.pbs-m1.metacentrum.cz')
        pin=sha(d/'SHA256SUMS')
        b,checkhits,cfg=evaluate(d,arm,f,True,pin)
        check(checkhits==hits and cfg==settings,'changed answers or settings')
        F,knob,snap=ARMS[arm]
        inputs['evals'].append(dict(arm=arm,f=f,job=f'{job}.pbs-m1.metacentrum.cz',kind='capped',
            dir='$USED/'+d.name,sha256sums_sha256=pin,knob=knob,F_bytes=F,U_bytes=used(arm),
            budget_bytes=b[0]['limit'],budget_mib=b[0]['budget_mib'],unread_bytes=F-used(arm),
            snapshot_sha256=snap,census_sha256=sha(DOC/arm/'census.json'),original_job=ref['job'],
            cluster='elmu1',cpu='AMD EPYC 9474F'))
        for x,y in zip(a,b):
            pairs.append(dict(original=x,sensitivity=y,p50_ratio=y['p50_ms']/x['p50_ms'],
                              p95_ratio=y['p95_ms']/x['p95_ms']))
    out.mkdir()
    for name,data in [('mpg-used_inputs',inputs),('MPG-USED',dict(study='mpg-used',pairs=pairs))]:
        path=out/(name+'.json')
        path.write_text(json.dumps(data,indent=1,sort_keys=True,allow_nan=False)+'\n')
        print(sha(path),path.name)


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
