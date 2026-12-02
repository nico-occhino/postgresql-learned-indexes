"""Run the pinned independent estimator on the author-approved archive inventory."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import sys
import time

import numpy as np
from analyze import analyze, FAMILY_SIZES

INPUT_SHA = "78acc0832519d8cc5672d90495d71ae5a8f2dcfdc9c5c9cabbb523b64984ba8c"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def arm(root, row):
    archive = root / row["path"].removeprefix("$ROOT/")
    checksum = root / row["checksum_path"].removeprefix("$ROOT/")
    if sha(checksum) != row["checksum_manifest_sha256"]:
        raise ValueError("archive checksum manifest changed")
    plan = root / row["plan_path"].removeprefix("$ROOT/")
    if sha(plan) != row["plan_sha256"]:
        raise ValueError("plan changed")
    partial = row["admission"] == "incomplete, descriptive (A7.5)"
    cli = row["arm"] in ("CLI","C-CLI")
    pins = {}
    for line in checksum.read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        pins[name.removeprefix("./")] = digest
    policy = {"E1":"mdn_code","DLI-best":"proportional_native",
              "HNSW":"hnsw_ef","S-LMI4":"static_nprobe"}.get(row["arm"])
    files = []
    observed = {}
    for name,pin in pins.items():
        relative = Path(name)
        kind = "work" if relative.name == "rows.jsonl" else "timed" if relative.name == "timed_rows.jsonl" else None
        if kind is None:
            continue
        path = (archive / "run" / relative) if partial else archive / relative
        if cli:
            batch = None
        else:
            batch = next((int(p.split("_")[1]) for p in relative.parts if p.startswith("batch_")),None)
            if batch is None or batch > (19 if partial else 20):
                continue
        if sha(path) != pin:
            raise ValueError("row-file checksum changed")
        files.append(dict(path=str(path),sha256=pin,kind=kind,**({} if batch is None else {"batch":batch})))
        if kind == "work":
            with path.open() as stream:
                for line in stream:
                    r=json.loads(line)
                    if r["set"] != "test" or (policy is not None and r.get("policy") != policy):
                        continue
                    if cli and r["budget"] == 2_000_000:
                        continue
                    b=r.get("batch",batch)
                    observed.setdefault(b,{}).setdefault(r["budget"],set()).add(r["query"])
    batches=list(range(20 if partial else 21))
    if set(observed)!=set(batches):
        raise ValueError("batch inventory mismatch")
    grid=sorted(observed[0])
    queries=sorted(observed[0][grid[0]])
    if len(queries)!=1000 or any(sorted(observed[b])!=grid or
        any(sorted(observed[b][k])!=queries for k in grid) for b in batches):
        raise ValueError("query/grid inventory mismatch")
    return dict(name="S-LMI/4" if row["arm"]=="S-LMI4" else row["arm"],
                gate="partial" if partial else "pass",plan_sha256=row["plan_sha256"],
                batches=batches,grid=grid,query_ids=queries,files=files,panel="test",
                work_field="scored" if cli else "scored_total",**({} if policy is None else {"policy":policy}))


def evaluate(args):
    comparison, output = args
    started=time.monotonic()
    key="/".join(str(comparison[k]) for k in ("gold_variant","dataset","workload","family"))
    key += "/" + comparison["left"]["name"] + "/" + comparison["right"]["name"]
    try:
        result=analyze(dict(family_sizes=FAMILY_SIZES,comparisons=[comparison]),Path("."))["comparisons"][0]
    except Exception as error:
        result={k:comparison[k] for k in ("gold_variant","dataset","workload","family")}
        result.update(comparison=[comparison["left"]["name"],comparison["right"]["name"]],
                      metrics={},label="analysis failed",error=f"{type(error).__name__}: {error}")
    (Path(output)/(hashlib.sha256(key.encode()).hexdigest()+".json")).write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    return result, time.monotonic()-started


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("inventory",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--workers",type=int,default=6)
    p.add_argument("--analyzer-commit",required=True)
    a=p.parse_args()
    if sha(a.inventory)!=INPUT_SHA:
        raise ValueError("frozen inventory hash differs")
    if a.output.exists():
        raise ValueError("output exists")
    a.output.mkdir()
    d=json.loads(a.inventory.read_bytes())
    if d["issues"]:
        raise ValueError("unresolved inventory issues")
    runtime=dict(analyzer_commit=a.analyzer_commit,analyzer_sha256=sha(Path(__file__).with_name("analyze.py")),
                 driver_sha256=sha(Path(__file__)),input_sha256=INPUT_SHA,numpy=np.__version__,
                 python=platform.python_version(),seed=20261204,resamples=10000,workers=a.workers,
                 command="python run_agreement.py $ROOT AGREEMENT_INPUTS_DRAFT.json $OUTPUT --workers 6 --analyzer-commit $ANALYZER_COMMIT",
                 threads={k:os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")})
    (a.output/"runtime.json").write_text(json.dumps(runtime,indent=2)+"\n")
    cohort={}
    for row in d["inputs"]:
        key=(row["plan_variant"],row["dataset"],row["workload"],row["arm"])
        if key in cohort:
            raise ValueError("duplicate arm")
        cohort[key]=arm(a.root.resolve(),row)
        print("INPUT_BOUND",row["job"],flush=True)
    schedule=[]
    cells=sorted({key[:3] for key in cohort})
    for variant,dataset,workload in cells:
        def add(family,x,y):
            left=cohort[variant,dataset,workload,x]
            right=cohort[variant,dataset,workload,y]
            if left["plan_sha256"] != right["plan_sha256"]:
                raise ValueError("unpaired plan")
            c=dict(dataset=dataset,workload=workload,family=family,gold_variant=variant,
                   plan_sha256=left["plan_sha256"],left=left,right=right,
                   a75=left["gate"]=="partial" or right["gate"]=="partial")
            if y in ("HNSW","S-LMI4") and (dataset=="llama-128-ip" or dataset.startswith("coco-nomic")):
                # The topology annotation is attached during post-final normalization.
                # This value does not enter any estimator or decision.
                c["plain_tail_fraction_by_batch"]=None
            schedule.append(c)
        add("A9-A","DLI-best","E1")
        for baseline in ("HNSW","S-LMI4"):
            add("A9-B","DLI-best",baseline)
        if (variant,dataset,workload,"C-CLI") in cohort:
            for x in ("C-CLI","CLI"):
                for y in ("DLI-best","HNSW","S-LMI4"):
                    add("A9-C",x,y)
            add("A9-C","C-CLI","CLI")
    (a.output/"execution_manifest.json").write_text(json.dumps(dict(family_sizes=FAMILY_SIZES,comparisons=schedule),indent=2)+"\n")
    parts=a.output/"comparisons"
    parts.mkdir()
    results=[]
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        for index,(result,seconds) in enumerate(pool.map(evaluate,[(c,str(parts)) for c in schedule]),start=1):
            results.append(result)
            print("FINISHED",index,len(schedule),result["label"],round(seconds,2),flush=True)
    summary={}
    for variant in ("primary","f16_query"):
        cells=[c for c in results if c["family"]=="A9-A" and c["gold_variant"]==variant]
        summary[variant]=dict(cells_run=len(cells),cells_planned=len(cells),
            cells_gate_passing=sum(c["label"] not in ("failed gate","missing arm","analysis failed") for c in cells),
            supported=sum(c["metrics"].get("work",{}).get("decision")=="supported" for c in cells))
    result=dict(manifest_sha256=INPUT_SHA,seed=20261204,resamples=10000,family_sizes=FAMILY_SIZES,
                family_A9_A=summary,comparisons=results)
    (a.output/"independent_analysis.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    (a.output/"COMPLETE.json").write_text(json.dumps(dict(comparisons=len(results),
        errors=sum("error" in r for r in results),runtime=runtime),indent=2)+"\n")


if __name__=="__main__":
    main()
