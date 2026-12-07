"""Arithmetic-only review of a blocked measured budget proposal.

Does not modify the operational guard, freeze the protocol or submit caps.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path


def review(path):
    raw=path.read_bytes();data=json.loads(raw);mib=1<<20
    b=data['B_bytes'];sb=256*mib
    rows=[]
    for r in data['runs']:
        f=r['footprint']['bytes']
        caps=[(b*d+f+d*mib-1)//(d*mib) for d in (1,2,4)]
        rows.append({'arm':r['arm'],'job':r['job'],'knob':r['knob'],
                     'peak_anon_plus_shmem_bytes':r['peak_anon_plus_shmem_bytes'],
                     'F_bytes':f,'formula_caps_mib':caps,
                     'all_complete_caps_at_least_shared_buffers':all(c*mib>=sb for c in caps)})
    return {'input_sha256':sha256(raw).hexdigest(),'B_bytes':b,'B_mib':b/mib,
            'configured_shared_buffers_mib':256,'B_source_arms':data['B_source_arms'],
            'operational_guard_error':data['feasibility_error'],
            'rows':rows,'fraction_order':['1','1/2','1/4'],
            'arithmetic_only_not_approved_caps':True,'guard_changed':False,
            'proposal':'retain sampled B and formula; validate each complete cap against configured shared_buffers rather than requiring sampled B alone to equal configured capacity',
            'limitations':['no guarantee of safe startup from a shared_buffers-only lower bound',
                           '10 Hz samples and 64-query smoke can miss transient or larger-working-set requirements',
                           'per-component peak/backing evidence is not archived, so complete attribution of the gap is unavailable']}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('input',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();a.output.write_text(json.dumps(review(a.input),indent=2,sort_keys=True)+'\n')
