"""Planning scenarios only. Seconds from 13 Dec operational audit, no scientific outcomes."""
from math import ceil
from datetime import datetime, timedelta

# M-PG 1M W1 build ledger seconds. Initial, summed updates incl. audits, final 1K query phase.
BASE = {'e1':(29,425,6168), 'dli_best':(35,703,7244), 'ivfflat':(5,67,20124),
        'cli':(23,4719,12976), 'ccli':(25,17334,12251), 'hnsw':(16,3347,1540)}
# D-PG rerun node hours for one full query panel across all parts at each S.
DPG = [(1,4,20.08,.09),(2,8,41.69,.45),(4,8,113.41,1.14)]


def windows(setup, updates, evaluation, start=1, end=20):
    """Split at batch boundaries. Include all earlier updates and startup in every new window."""
    result = []
    first = start
    while first <= end:
        last = first-1
        for b in range(first,end+1):
            seconds = setup + updates*b/end + evaluation*(b-first+1)
            if 1.5*seconds > 22*3600:
                break
            last = b
        if last < first:
            raise ValueError('query split or new checkpoint protocol needed')
        raw = setup + updates*last/end + evaluation*(last-first+1)
        result.append((first,last,raw/3600,ceil(raw*1.5/3600)))
        first = last+1
    return result


def estimate(factor):
    # Constant final-batch query cost for all snapshots at factor=1.
    # No discounts for smaller datasets. Rehearsal must replace this envelope.
    total = {}
    for study, panels, arms in [('W3–5',8,['e1','dli_best','ivfflat','hnsw']),
                                ('A9',10,['e1','dli_best','hnsw','cli','ccli'])]:
        jobs = []
        for panel in range(panels):
            for arm in arms:
                init, updates, query = BASE[arm]
                if arm == 'hnsw' and (panel >= 6 if study=='W3–5' else panel % 2):
                    updates = 8200  # late W2 matched HNSW prefix, inclusive of setup
                shift = study == "W3–5" and panel < 6
                jobs.extend(windows(init+120, updates, query*factor, 0 if shift else 1, 19 if shift else 20))
        total[study] = sum(j[2] for j in jobs)
        print(study,len(jobs),round(total[study]),sum(j[3] for j in jobs),max(j[3] for j in jobs))
    for arm in ('cli','ccli'):
        init, updates, query = BASE[arm]
        total[arm] = 0
        for nodes, parts, qhours, overhead in DPG:
            # Assume one complete maintenance stream per query partition. Shard training is serial.
            total[arm] += qhours*query/BASE['dli_best'][2]*factor + parts*nodes*(init+updates)/3600 + overhead
    total['matched HNSW'] = 18.48+37.85
    # Deliberate reserve per static stream, no measurements available.
    total['static reserve'] = 18*48
    total['feasibility ceiling'] = 69*2 + 2*2*3
    print({k:round(v,1) for k,v in total.items()})
    return sum(total.values())


if __name__ == '__main__':
    for f in (.6,1,1.4):
        h = estimate(f)
        print(f,round(h))
        for nodes in [10,15,20,30]:
            print(nodes, (datetime(2026,12,15)+timedelta(hours=h/nodes)).isoformat(timespec='hours'))
