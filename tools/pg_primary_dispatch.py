"""One guarded tick on the frontend. No submission or mutation without --dispatch."""
import argparse
import csv
import datetime as dt
import fcntl
import getpass
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess

from pg_primary_plan import eligible, group, make

EXCLUDE = 'cl_zenon=False:cl_halmir=False:cl_turin=False'
RUNTIME = '48b51ab1bea516a0f6a286c05b55ee7b46f8f290617bffe4db50595629800e5d'


def require(cond, msg):
    if not cond:
        raise ValueError(msg)


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def amount(s):
    v, unit = s.split()
    x = float(v)
    require(math.isfinite(x) and x >= 0, 'invalid byte usage')
    return x * 1000 ** ['B','kB','MB','GB','TB','PB'].index(unit)


def baseline(home):
    # A dash in motd is not evidence of zero usage. Check only the known tiny
    # home baseline and our two output namespaces. No recursive home traversal.
    project=home/'lmi-metacentrum'
    require({p.name for p in home.iterdir()}<={'.config','.k5login','.singularity',project.name},
            'new unaccounted home entries')
    for folder,allowed in [(home/'.config',{'procps'}),(home/'.config/procps',set()),
                            (home/'.singularity',set()),
                            (project,{'mpg-used-20261213','pg-primary-20261214'})]:
        if folder.exists():
            require(not folder.is_symlink() and {p.name for p in folder.iterdir()}<=allowed,
                    'unaccounted storage')
    total=1_000_000_000
    count=20
    # Only count known campaign subtrees, bounded to prevent an accidental tree walk.
    if project.exists():
        pending=[project]
        while pending:
            parent=pending.pop()
            for item in parent.iterdir():
                require(not item.is_symlink() and count<60000,'unbounded output namespace')
                st=item.stat()
                total+=max(st.st_blocks*512,st.st_size,4096)
                count+=1
                if item.is_dir(): pending.append(item)
    return total,count


def quota(text, home, jobs, *, checked_home=False):
    rows = [r for r in csv.reader(text.splitlines()) if r[:2]==[home.name,str(home)]]
    require(len(rows)==1, 'personal quota unavailable')
    r=rows[0]
    # Dash/unknown never converted to zero. Reserve outstanding work too.
    limit=min(amount(r[3]),amount(r[4]))
    if r[2]=='-' and checked_home:
        used,observed=baseline(home)
        r=r+[str(used),str(observed)]
    else:
        used,observed=amount(r[2]),0
    files,fmax=max(observed,int(r[6])),min(int(r[7]),int(r[8]))
    require(0<=files and limit>0 and fmax>0, 'invalid quota')
    require(used+jobs*500_000_000<=.9*limit and files+jobs*50<=.9*fmax,'quota headroom below 10%')
    return r


def stage_check(stage,pin,plan,script):
    require(digest(stage/'inputs.sha256')==pin['sha256'],'stage hash')
    require((stage/'source_commit.txt').read_text().strip()==pin['commit']
            and re.fullmatch('[a-f0-9]{40}',pin['commit']),'source pin')
    entries={line.split(maxsplit=1)[1].removeprefix('./'):line.split()[0]
             for line in (stage/'inputs.sha256').read_text().splitlines()}
    require(entries.get('runtime.tar.gz')==RUNTIME and
            {script,'source.tar','source_commit.txt','trainer.tar.gz','binaries.sha256',
             'ubuntu-26.04.sif'}<=entries.keys(),'incomplete stage')
    if script=='pg_primary.pbs':
        require(entries.get('windows.json')==digest(plan),'window pin')
    subprocess.run(['sha256sum','-c','--quiet','inputs.sha256'],cwd=stage,check=True)


def script_for(w):
    return 'task43_dpg.pbs' if w['study']=='a14.3' else 'pg_primary.pbs'


def outpath(out,w,job):
    prefix='pg-primary-'+w['id']
    if w['study']=='a14.3':
        prefix=f"dpg-main-S{w['S']}-{w['arm']}-q"+w['queries'].replace(':','-')
    return out/(prefix+'-'+job)


def command(w,stage,out,root,attempt,*,replacement_vnodes=None,avoid_vnode=None):
    require(0<w['hours']<=12 and 1.5*w['hours']<=w['request_h']<=22,'unsafe duration')
    select=f"select={w['S']}:ncpus=8:mem=96gb:scratch_ssd=100gb:cpu_vendor=amd:{EXCLUDE}"
    env=f'IN={stage},OUT_ROOT={out},LMI_ROOT={root}'
    flags=[]
    if w['study']=='a14.3':
        select+=':cl_adan=True'
        flags=['-l','place=scatter:group=cluster']
        env+=f",MODE=main,S={w['S']},ARMS={w['arm']},PART="+w['queries'].replace(':','-')
    else:
        env+=',WINDOW='+w['id']
    if avoid_vnode is not None:
        require(attempt>1 and replacement_vnodes is None and w['study']=='a14.3'
                and re.fullmatch(r'adan[1-9][0-9]*',avoid_vnode),'invalid avoided node')
        select+=':vnode=^'+avoid_vnode
    if replacement_vnodes is not None:
        require(attempt==2 and len(replacement_vnodes)==w['S']
                and len(set(replacement_vnodes))==w['S']
                and all(re.fullmatch(r'adan[1-9][0-9]*',v) and v!='adan42'
                        for v in replacement_vnodes),'invalid replacement placement')
        resources=select.split(':',1)[1]
        select='select='+'+'.join(f'1:{resources}:vnode={v}' for v in replacement_vnodes)
    log=out/(w['id']+f'.{attempt}')
    return ['qsub','-l',select,'-l',f"walltime={w['request_h']:02}:00:00",*flags,
            '-o',str(log)+'.out','-e',str(log)+'.err','-v',env,script_for(w)]


def verify(d,w):
    require(not list(d.rglob('FAILED.json')),'FAILED.json')
    subprocess.run(['sha256sum','--quiet','-c','SHA256SUMS'],cwd=d,check=True)
    names={l.split(maxsplit=1)[1].removeprefix('./') for l in (d/'SHA256SUMS').read_text().splitlines()}
    def checked(p):
        require(p.relative_to(d).as_posix() in names,'unhashed '+p.name)
        return p.read_text()
    arm=w['arm']
    a=d/arm
    require(json.loads(checked(a/'driver_complete.json'))['complete'] is True,'incomplete')
    g=json.loads(checked(a/'gates.json'))
    require(g['pass'] is True and g['arm']==arm and g['S']==w['S'],'gate failure')
    cfg=json.loads(checked(d/f'config-{arm}.json'))
    if arm=='ivfflat':
        from pg_ivf_empty import REPLACES,validate
        if w['id'] in REPLACES:
            for name in ('empty_replies.jsonl','empty_counts.json'):
                require('ivfflat/'+name in names, 'unhashed empty reply audit')
            validate(a,cfg)
    lo,hi=map(int,w['batches'].split(':'))
    q,r=map(int,w['queries'].split(':'))
    require(cfg['arm']==arm and cfg['set']==w['panel'] and cfg['eval_batches']==list(range(lo,hi))
            and (cfg['query_start'],cfg['query_end'])==(q,r),'window mismatch')
    k=len(cfg['grid'])
    n=(r-q)*(hi-lo)
    expected=dict(membership=w['S']*hi,global_oracle_independent=n,
                  accounting=k*n,named_plans=w['S']*k*(hi-lo),
                  exhaustive_global=0 if arm=='hnsw' else n,
                  exhaustive_shard=0 if arm=='hnsw' else n*w['S'])
    require(g['counts']==expected,'coverage')
    for f in ('rows.jsonl','runtime.jsonl','oracle.jsonl','plans.jsonl'):
        require(f'{arm}/{f}' in names and (a/f).stat().st_size>0,f)
    batches=[json.loads(l) for l in checked(a/'batches.jsonl').splitlines()]
    require([b['batch'] for b in batches]==list(range(hi)),'prefix gap')
    if w['workload'] in ('W2','W4','W5') and arm in ('hnsw','ivfflat','slmi','slmi4'):
        require(all(b['shards'][0]['control_vacuum_s']>=0 for b in batches[1:]),'cleanup')
    if w['study']=='a14.3':
        probes=[json.loads(checked(p)) for p in (d/'nodes').glob('*.probe.json')]
        require(len(probes)==w['S'] and len({p['host'] for p in probes})==w['S']
                and all(p['host'].startswith('adan') and 'EPYC 9554 ' in p['cpu_model'] for p in probes)
                and len(list((d/'nodes').glob('*.stopped')))==w['S'],'placement or shutdown')
    else:
        require('database system is shut down' in checked(d/'server.log'),'unclean stop')
    return digest(d/'SHA256SUMS')


def append(path,line):
    with path.open('a') as f:
        f.write(line+'\n')
        f.flush()
        os.fsync(f.fileno())


def pbs_states(ids):
    if not ids: return {}
    raw=subprocess.check_output(['qstat','-xf',*ids],text=True)
    records={}
    for block in raw.split('Job Id: ')[1:]:
        job=block.splitlines()[0].strip()
        require(job in ids and job not in records,'unexpected PBS identity')
        fields=dict(re.findall(r'^ +([A-Za-z_0-9.]+) = (.*)$',block,re.M))
        require('job_state' in fields,'missing scheduler state')
        if 'Exit_status' in fields: fields['Exit_status']=int(fields['Exit_status'])
        records[job]=fields
    require(set(ids)==set(records),'partial PBS response')
    return records


def node_budget(args, occupied_nodes):
    if args.queue_all:
        require(not args.reserve, 'reserve requires a node limit')
        return math.inf
    return args.nodes - args.reserve - occupied_nodes


def named_retries(events, byid, authorized):
    # Multiple infrastructure failures can share a group. An unnamed failure,
    # an uncertain receipt or an in-progress stop still blocks the entire group.
    candidates = {k for k,e in events.items() if e['status'] in ('cut','failed')
                  and authorized.get(k)==e['job']}
    held = {group(byid[k]) for k,e in events.items() if k not in candidates
            and e['status'] in ('cut','failed','stopping','reserved')}
    return [byid[k] for k in sorted(candidates) if group(byid[k]) not in held]


def tick(args):
    jobs=json.loads(args.plan.read_text())
    from pg_recovery_20261215 import recovery, diagnostic, CUTS
    is_diag = jobs == diagnostic()
    from pg_recovery_20261215_agnews import make as agnews, ORIGINAL
    is_agnews = jobs == agnews()
    from pg_recovery_20261215_cuts import make as later, CUTS as LATER
    is_later = bool(LATER) and jobs == later()
    is_agnews = is_agnews or is_later
    is_recovery = jobs == recovery() or is_agnews
    later_cuts = {k: v[0] for k,v in LATER.items()} if is_later else {}
    require(is_diag or is_recovery or jobs==make(),'unrecognized plan')
    byid={j['id']:j for j in jobs}
    if not args.dispatch:
        for w in eligible(jobs,set(),set(),set(),node_budget(args, 0)):
            print(w['id'],w['S'],w['request_h'])
        return
    require(args.approval and args.pin and digest(args.approval)==args.pin,'missing frozen dispatch pin')
    cfg=json.loads(args.approval.read_text())
    require(cfg['plan']==digest(args.plan) and cfg['build']==26336463,'wrong plan or build')
    home=Path('/storage')/args.storage/'home'/getpass.getuser()
    out=home/'lmi-metacentrum'/'pg-primary-20261214'
    state=args.state.resolve()
    require(state.is_dir() and state.is_relative_to(args.root.resolve()),'use one persistent campaign ledger')
    require(is_diag == (state.name=='diagnostic-26515988'), 'diagnostic ledger isolation')
    if is_diag:
        out=out.parent/'pg-diagnostic-26515988'
    lock=(state/'dispatch.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    manifest=state/'TASK43_FEASIBILITY_MANIFEST.md'
    events={}
    attempts={}
    superseded=set(cfg.get('superseded',[]))
    replaced={}
    for path in state.glob('*.jsonl'):
        for line in path.read_text().splitlines():
            e=json.loads(line)
            if e['id'] in superseded and e['id'] not in byid:
                if e['id'] in CUTS or (is_agnews and e['id']==ORIGINAL) or e['id'] in later_cuts:
                    replaced[e['id']]=e
                continue  # replaced by the approved re-plan; its events stay in the ledger as evidence
            require(e['id'] in byid and path.stem==byid[e['id']]['study'],'ledger identity')
            events[e['id']]=e
            attempts[e['id']]=e['attempt']
    if is_recovery:
        for k,job in {**CUTS, **({ORIGINAL:'26515966'} if is_agnews else {}), **later_cuts}.items():
            e=replaced.get(k,{})
            require(e.get('status')=='cut' and e.get('job')==job+'.pbs-m1.metacentrum.cz',
                    'recovery requires the recorded walltime cut')
    def record(w,status,job,attempt,dest,detail=''):
        now=dt.datetime.now(dt.timezone.utc).isoformat()
        e=dict(id=w['id'],status=status,job=job,attempt=attempt,out=str(dest),detail=detail,time=now)
        append(state/(w['study']+'.jsonl'),json.dumps(e))
        msg=f"- {now} {status} {w['id']} attempt {attempt} PBS {job} {w['S']} nodes {w['request_h']} h {dest.parts[2]} {detail}"
        append(manifest,msg)
        print(msg,flush=True)
        events[w['id']]=e
    # Inspect only this campaign. No elapsed-time completion or automatic retry.
    active=[e for e in events.values() if e['status'] in ('submitted','resume','stopping')]
    states={}
    for i in range(0,len(active),100):
        ids=[e['job'] for e in active[i:i+100]]
        states.update(pbs_states(ids))
    for e in active:
        job=e['job']
        w=byid[e['id']]
        dest=Path(e['out'])
        d=outpath(dest,w,job)
        pbs=states[job]
        terminated=pbs['job_state']=='F'
        failure=any(d.rglob('FAILED.json')) or e['status']=='stopping'
        if not terminated and not failure: continue
        if not terminated and e['status']=='stopping': continue
        rc=pbs.get('Exit_status')
        if failure or rc!=0:
            status=('stopping' if not terminated else 'cut' if rc==-29 and not failure else 'failed')
            detail=f'exit={rc} failure_marker={failure}'
        else:
            try:
                detail=verify(d,w)
                status='passed'
            except (OSError,ValueError,KeyError,TypeError,subprocess.CalledProcessError) as err:
                status,detail='failed',type(err).__name__+' archive or gate check failed'
        record(w,status,job,e['attempt'],dest,detail)
    done={k for k,e in events.items() if e['status']=='passed'}
    occupied={k for k,e in events.items() if e['status'] in ('submitted','resume','stopping','reserved')}
    blocked={group(byid[k]) for k,e in events.items() if e['status'] in ('failed','stopping','reserved','cut')}
    # Author-approved full-window replacement only, original attempt retained and excluded.
    resumes=named_retries(events,byid,cfg.get('resume',{}))
    free=node_budget(args, sum(byid[k]['S'] for k in occupied))
    ready=[]
    authorized_children = [w for w in jobs if is_agnews and w['stream'] == ORIGINAL.rsplit('-b',1)[0]
                           and w['batches'] in ('10:15','15:20') and w['id'] not in events]  # never an automatic retry
    for w in [*resumes,*authorized_children,*eligible(jobs,done,blocked,occupied,10**9)]:
        if w['study'] not in cfg['studies'] or w['S']>free: continue
        if w['arm'] not in cfg['studies'][w['study']]['admitted_arms']: continue
        ready.append(w)
        free-=w['S']
        if len(ready)==args.group_size: break
    if not ready: return
    pins={}
    for w in ready:
        pin=cfg['studies'][w['study']]
        stage=Path(pin['stage'])
        if (stage,script_for(w)) not in pins:
            stage_check(stage,pin,args.plan,script_for(w))
            pins[stage,script_for(w)]=pin
        require(pin['sha256']==pins[stage,script_for(w)]['sha256'] and pin['commit']==pins[stage,script_for(w)]['commit'],'conflicting pins')
    row=quota(Path('/var/cache/motd.users').read_text(),home,len(ready)+len(occupied),checked_home=True)
    out.mkdir(parents=True,exist_ok=True)
    append(out/'quota.log',json.dumps([dt.datetime.now(dt.timezone.utc).isoformat(),row]))
    for w in ready:
        stage=Path(cfg['studies'][w['study']]['stage'])
        attempt=1+attempts.get(w['id'],0)
        cmd=command(w,stage,out,args.root,attempt,
                    replacement_vnodes=cfg.get('replacement_vnodes',{}).get(w['id']),
                    avoid_vnode=cfg.get('avoid_vnode',{}).get(w['id']))
        record(w,'reserved','pending',attempt,out,pins[stage,script_for(w)]['sha256'])
        job=subprocess.check_output(cmd,cwd=stage,text=True).strip()
        require(re.fullmatch(r'\d+\.pbs[\w.-]+',job),'ambiguous PBS receipt')
        record(w,'resume' if attempt>1 else 'submitted',job,attempt,out,
               ('replaces '+cfg['resume'][w['id']]) if attempt>1 else '')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('plan',type=Path)
    capacity=p.add_mutually_exclusive_group()
    capacity.add_argument('--nodes',type=int,default=100)
    capacity.add_argument('--queue-all',action='store_true',
                          help='Let PBS schedule eligible windows, still checking each dispatch group')
    p.add_argument('--reserve',type=int,default=0)
    p.add_argument('--group-size',type=int,default=12)
    p.add_argument('--dispatch',action='store_true')
    p.add_argument('--approval',type=Path)
    p.add_argument('--pin')
    p.add_argument('--root',type=Path)
    p.add_argument('--state',type=Path)
    p.add_argument('--storage',choices=['plzen1','vestec1-elixir'],default='plzen1')
    args=p.parse_args()
    require(args.nodes>0 and args.reserve>=0 and 1<=args.group_size<=100,'capacity')
    if args.dispatch:
        require(args.root and args.state and args.root.is_absolute(),'missing ledger or data root')
    tick(args)
