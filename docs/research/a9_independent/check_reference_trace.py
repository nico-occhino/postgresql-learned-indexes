"""Author-requested black-box trace check on synthetic arrays only.

The frozen reference module is executed from a read-only Git object in
memory. Its algorithm is neither inspected nor copied into this repository.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from unittest.mock import patch

import numpy as np
from analyze import estimate, SEED

REFERENCE = "82d5cff00"
REFERENCE_PATH = "research/dli/final_benchmark/analyze_final.py"


class Trace:
    def __init__(self, generator):
        self.generator = generator
        self.draws = []

    def integers(self, *args, **kwargs):
        result = self.generator.integers(*args, **kwargs)
        self.draws.append(result.tolist())
        return result


def check(repository):
    raw = subprocess.check_output(["git","-C",str(repository),"show",REFERENCE+":"+REFERENCE_PATH])
    space={"__file__":"frozen_synthetic_reference.py","__name__":"frozen_synthetic_reference"}
    exec(compile(raw,"frozen_synthetic_reference","exec"),space)
    rng_factory=np.random.default_rng
    first=np.array([[.3,.4,.5,.6],[.8,.8,1.,1.]])
    second=np.array([[.3,.4,.5,.6],[.95,1.,.95,1.]])
    work=np.array([[10.,12.,13.,14.],[30.,34.,38.,42.]])
    timed=np.array([[1.,2.,3.,4.],[5.,7.,9.,11.]])
    left={1:(first,work,timed),2:(second,work*1.3,timed*1.4)}
    right={1:(first,work*1.7,timed*1.8),2:(second,work*1.5,timed*1.6)}
    def ref_input(values):
        return {b:dict(budgets=[1000,2000],recall=r.T,work=w.T,latency=t.T)
                for b,(r,w,t) in values.items()}
    a,b=ref_input(left),ref_input(right)
    ref_work=Trace(rng_factory(SEED))
    expected_work=space["ratio"](a,b,"W1",10_000,ref_work,family_size=56)
    ref_latency=Trace(rng_factory(SEED))
    expected_latency=space["ratio"](a,b,"W1",10_000,ref_latency,metric="latency",
                                     la=a,lb=b,family_size=56)
    streams=[]
    def record(seed):
        value=Trace(rng_factory(seed))
        streams.append(value)
        return value
    with patch("analyze.np.random.default_rng",side_effect=record):
        actual=estimate(left,right,[1,2],"A9-B",56)
    assert len(streams)==2
    assert streams[0].draws==ref_work.draws
    assert streams[1].draws==ref_latency.draws
    assert len(ref_work.draws)<20_000
    assert len(ref_latency.draws)==20_000
    for name,expected in (("work",expected_work),("latency",expected_latency)):
        got=actual["metrics"][name]
        for field in ("R","ci95","ci_bonferroni"):
            np.testing.assert_allclose(got[field],expected[field],rtol=1e-14,atol=0)
        assert got["resamples_not_reached"]==expected["resamples_not_reached"]
    assert actual["metrics"]["latency"]["resamples_not_reached"]==0
    return dict(reference_commit=subprocess.check_output(["git","-C",str(repository),"rev-parse",REFERENCE]).decode().strip(),
                reference_sha256=hashlib.sha256(raw).hexdigest(),resamples=10_000,seed=SEED,
                work_draw_calls=len(ref_work.draws),latency_draw_calls=len(ref_latency.draws),
                work_rejected=expected_work["resamples_not_reached"],
                latency_rejected=expected_latency["resamples_not_reached"],
                work_draws_sha256=hashlib.sha256(json.dumps(ref_work.draws).encode()).hexdigest(),
                latency_draws_sha256=hashlib.sha256(json.dumps(ref_latency.draws).encode()).hexdigest(),
                every_draw_matches=True,ratio_and_interval_check_pass=True,numpy=np.__version__)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("qdrant_repository",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    if a.output.exists():
        raise ValueError("output exists")
    result=check(a.qdrant_repository)
    a.output.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
