"""Generate shared synthetic archives only. Expected decisions are hand-authored."""
import hashlib
import json
from pathlib import Path

FAMILIES = {"A9-A":14, "A9-B":56, "A9-C":70}


def write(path, value, lines=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row)+"\n" for row in value) if lines
                    else json.dumps(value,indent=2)+"\n")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_arm(root, name, scale, shape="interpolated", layout="native", gate="pass"):
    folder=root/name.replace("/","_")
    files=[]
    end=4 if gate=="failed" else 20 if gate=="partial" else 21
    grid=[1000,2000]
    hits=[18,30] if shape=="interpolated" else [29,30] if shape=="upper_bound" else [12,24]
    cli=[]
    ledger=[]
    for b in range(end):
        rows=[]
        timed=[]
        for knob,h,work in zip(grid,hits,[10*scale,30*scale]):
            for q in range(2):
                row=dict(set="test",query=q,budget=knob,policy="synthetic",recall30_g1=h,
                         scored_total=work,elapsed_ns=int(scale*1e6))
                if layout=="cli":
                    row.update(batch=b,scored=work)
                rows.append(row)
                timed.append(dict(set="test",query=q,budget=knob,policy="synthetic",
                                  elapsed_ns=int(scale*1e6)))
        ledger.append(dict(batch=b,index=b,live_count=100,live_sha256="synthetic-live-ids",synthetic=True))
        if layout=="cli":
            cli.extend(rows)
        else:
            for kind,filename,content in (("work","rows.jsonl",rows),("timed","timed_rows.jsonl",timed)):
                p=folder/"run"/f"batch_{b:02d}"/filename
                write(p,content,True)
                files.append(dict(path=str(p.relative_to(root)),sha256=digest(p),kind=kind,batch=b))
    if layout=="cli":
        p=folder/"rows.jsonl"
        write(p,cli,True)
        files.append(dict(path=str(p.relative_to(root)),sha256=digest(p),kind="work"))
    run=folder/"run" if layout=="native" else folder
    write(run/"batches.jsonl",ledger,True)
    if gate=="pass":
        write(run/"summary.json",dict(synthetic=True,complete=True,batches=21))
    else:
        write(folder/"FAILED.json",dict(synthetic=True,reason="walltime",completed_batches=list(range(end))))
    return dict(name=name,gate=gate,plan_sha256="synthetic-plan",batches=list(range(end)),
                query_ids=[0,1],grid=grid,panel="test",work_field="scored" if layout=="cli" else "scored_total",files=files)


def build(root):
    root.mkdir(exist_ok=False)
    arms={}
    for key,name,scale,shape,layout,gate in [
        ("reference","E1",1,"interpolated","native","pass"),
        ("improved","DLI-best",.8,"interpolated","native","pass"),
        ("identical","DLI-best",1,"interpolated","native","pass"),
        ("upper","DLI-best",1,"upper_bound","native","pass"),
        ("never","DLI-best",1,"never","native","pass"),
        ("killed","DLI-best",1,"interpolated","native","failed"),
        ("hnsw","HNSW",1,"interpolated","native","pass"),
        ("cli","C-CLI",.8,"interpolated","cli","pass"),
        ("a75","S-LMI/4",1,"interpolated","native","partial")]:
        arm=make_arm(root/key,name,scale,shape,layout,gate)
        for f in arm["files"]:
            f["path"]=str(Path(key)/f["path"])
        arms[key]=arm
    missing=dict(arms["reference"],name="E1",gate="missing",batches=[],files=[])
    cases=[
        ("interpolation","fixture","W1","A9-A","primary",arms["improved"],arms["reference"]),
        ("identical","fixture","W1","A9-A","primary",arms["identical"],arms["reference"]),
        ("upper_bound","fixture","W1","A9-A","primary",arms["upper"],arms["reference"]),
        ("nonattainment","fixture","W1","A9-A","primary",arms["never"],arms["reference"]),
        ("killed","fixture","W1","A9-A","primary",arms["killed"],arms["reference"]),
        ("unindexed","llama-128-ip","W2","A9-B","primary",arms["improved"],arms["hnsw"]),
        ("f16q","llama-128-ip","W1","A9-A","f16_query",arms["improved"],arms["reference"]),
        ("missing","fixture","W1","A9-A","primary",arms["improved"],missing),
        ("cli_layout","fixture","W1","A9-C","primary",arms["cli"],arms["reference"]),
        ("equivalence","fixture","W1","A9-C","primary",arms["cli"],dict(arms["improved"],name="CLI"))]
    comparisons=[dict(case_id=key,dataset=dataset,workload=w,family=f,gold_variant=g,
                      plan_sha256="synthetic-plan",left=a,right=b)
                 for key,dataset,w,f,g,a,b in cases]
    comparisons.append(dict(case_id="a75",dataset="landmark-nomic-768-normalized",
        workload="W1",family="A9-B",gold_variant="primary",plan_sha256="synthetic-plan",
        a75=True,left=arms["improved"],right=arms["a75"]))
    write(root/"manifest.json",dict(family_sizes=FAMILIES,comparisons=comparisons))
    pins={str(p.relative_to(root)):digest(p) for p in root.rglob("*") if p.is_file()}
    write(root/"FILES_SHA256.json",pins)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    build(parser.parse_args().output)
