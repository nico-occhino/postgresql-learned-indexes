"""Independent A12 secondary computation from checksummed primary rows.

Reads the frozen run list and raw inputs, never the peer analysis. Output is
written once. Mean curves use sorted knob order; no extrapolation.
"""
import argparse, hashlib, json, math, statistics
from collections import defaultdict
from pathlib import Path

POLICY = {"DLI-best": "proportional_native", "E1": "mdn_code", "HNSW": "hnsw_ef",
          "IVF": "static_nprobe", "S-LMI": "static_nprobe"}
QF = (.001, .01, .1, 1, 10, 100, 1000)
DELETES_PER_BATCH = {"W1": 0, "W2": 45000, "W3": 0, "W4": 4500, "W5": 22500}
MANIFEST_HASH = "8a2e0b9766dd9ae190b8d9b0f3afc32e61943f6d939430205c435d3cc1e3aba9"


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_manifest(path):
    result = {}
    for line in path.read_text().splitlines():
        h, name = line.split(maxsplit=1)
        name = name.strip().removeprefix("./")
        if name in result: raise ValueError("duplicate checksum entry")
        result[name] = h
    return result


def checked_jsonl(root, filename, hashes):
    name = str(filename.relative_to(root))
    if name not in hashes: raise ValueError("missing checksum: " + name)
    h = hashlib.sha256()
    with filename.open("rb") as src:
        for line in src:
            h.update(line)
            yield json.loads(line)
    if h.hexdigest() != hashes[name]: raise ValueError("checksum mismatch: " + name)


def reaches_c1(hits, k, queries):
    """Frozen C1 threshold on the summed integer G1 hits."""
    return 10 * hits >= 9 * k * queries


def translate(sc, mc, workload):
    """A12.3 throughput units from measured search and batch-upkeep seconds."""
    deleted = DELETES_PER_BATCH[workload]
    return {
        "QPS_single_thread": 1/sc if sc else None,
        "IPS": 45000/mc,
        "DPS": deleted/mc if deleted else None,
        "deletes_per_batch": deleted,
    }


def at_50k(points):
    """First upward work crossing in knob order; include censored endpoints."""
    target = 50000.0
    if all(p["work"] > target for p in points):
        return {"kind": "not reachable", "recall": None, "max_work": max(p["work"] for p in points)}
    for index, cur in enumerate(points):
        if cur["work"] == target:
            return {"kind": "exact", "recall": cur["g1"], "max_work": max(p["work"] for p in points)}
        if index and points[index-1]["work"] < target < cur["work"]:
            prev = points[index-1]
            t = (target-prev["work"])/(cur["work"]-prev["work"])
            return {"kind": "interpolated", "recall": prev["g1"] + t*(cur["g1"]-prev["g1"]),
                    "max_work": max(p["work"] for p in points)}
    if all(p["work"] < target for p in points):
        return {"kind": "<= 50K", "recall": points[-1]["g1"], "max_work": points[-1]["work"]}
    raise ValueError("ambiguous nonmonotone 50K crossing")


def process(run, root):
    runpath = Path(run["dir"].replace("$ROOT", str(root))).resolve()
    archive = runpath.parent
    if not runpath.is_relative_to(root): raise ValueError("input escapes root")
    hashes = read_manifest(archive/"SHA256SUMS")
    batches = list(checked_jsonl(archive, runpath/"batches.jsonl", hashes))
    upkeep = [float(x["ingest_seconds"]) for x in batches if x["batch"] >= 1]
    if not upkeep: raise ValueError("missing maintenance")
    mc = sum(upkeep)/len(upkeep)
    schedule = range(20) if run["workload"] == "W3" else range(1,21)
    perpanel = defaultdict(list)
    for batch in schedule:
        directory = runpath/f"batch_{batch:02d}"
        work = defaultdict(lambda: {"g1":0, "source":0, "work":0, "queries":set()})
        timed = defaultdict(list)
        for row in checked_jsonl(archive, directory/"rows.jsonl", hashes):
            if row["policy"] != POLICY[run["arm"]]: continue
            key = row["set"], int(row["budget"])
            group = work[key]; q = int(row["query"])
            if q in group["queries"]: raise ValueError("duplicate work row")
            group["queries"].add(q)
            group["g1"] += int(row["recall30_g1"])
            group["source"] += int(row["recall30"])
            group["work"] += int(row["scored_total"])
        for row in checked_jsonl(archive, directory/"timed_rows.jsonl", hashes):
            if row["policy"] == POLICY[run["arm"]]:
                timed[row["set"], int(row["budget"])].append((int(row["query"]),int(row["elapsed_ns"])))
        panels = ("mq","ids","ood") if run["workload"] == "W3" else ("test",)
        for panel in panels:
            points=[]
            for key, group in sorted(work.items(), key=lambda x:x[0][1]):
                if key[0]!=panel: continue
                ids=group["queries"]; times=timed.get(key,[])
                if ids != set(range(1000)) or len(times)!=1000 or {x[0] for x in times}!=ids:
                    raise ValueError("incomplete or unpaired rows: "+str((run["arm"],batch,key)))
                points.append({"budget":key[1], "g1_hits":group["g1"],
                               "g1":group["g1"]/30000.0,
                               "source":group["source"]/30000.0,
                               "work":group["work"]/1000.0,
                               "median_ns":statistics.median(v for _,v in times)})
            if not points: raise ValueError("missing panel")
            above = next((p for p in points if reaches_c1(p["g1_hits"], 30, 1000)), None)
            f = at_50k(points)
            perpanel[panel].append({"batch":batch,"at50":f,"crossing":above})
    cells=[]
    for panel, records in perpanel.items():
        reachable=[r["at50"]["recall"] for r in records if r["at50"]["recall"] is not None]
        above=[r["crossing"] for r in records if r["crossing"] is not None]
        cells.append({"workload":run["workload"],"seed":run["seed"],"arm":run["arm"],"panel":panel,
                      "MC":mc,"maintenance_batches":len(upkeep),
                      "at50_mean":sum(reachable)/len(reachable) if reachable else None,
                      "at50_range":[min(reachable),max(reachable)] if reachable else None,
                      "source_mean":sum(p["source"] for p in above)/len(above) if above else None,
                      "g1_mean":sum(p["g1"] for p in above)/len(above) if above else None,
                      "SC":sum(p["median_ns"] for p in above)/len(above)/1e9 if above else None,
                      "n_crossing":len(above),"records":records})
    return cells


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,required=True);p.add_argument("--inputs",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    if digest(a.inputs)!=MANIFEST_HASH: raise ValueError("frozen manifest hash mismatch")
    runs=json.loads(a.inputs.read_text())["runs"]
    if len(runs)!=39:raise ValueError("expected 39 runs")
    cells=[]
    for i,run in enumerate(runs,1):
        cells.extend(process(run,a.root.resolve()))
        print("checked",i,"of",len(runs),run["workload"],run["seed"],run["arm"],flush=True)
    for c in cells:
        c["AC"] = {str(q):c["SC"]+c["MC"]/(q*45000) for q in QF} if c["SC"] is not None else None
        c["translation"] = translate(c["SC"], c["MC"], c["workload"])
    comparisons=[]
    table={(c["workload"],c["seed"],c["panel"],c["arm"]):c for c in cells}
    for key in sorted({(x["workload"],x["seed"],x["panel"]) for x in cells}):
        best=table.get((*key,"DLI-best"))
        if best is None:continue
        for arm in ("E1","S-LMI","IVF","HNSW"):
            other=table.get((*key,arm))
            if other is None or best["SC"] is None or other["SC"] is None:
                comparisons.append({"key":key,"other":arm,"kind":"unavailable","qf_star":None});continue
            dmc=best["MC"]-other["MC"]; dsc=other["SC"]-best["SC"]
            if dsc and (value:=dmc/(45000*dsc))>0 and math.isfinite(value):
                kind="cheaper above" if dsc>0 else "cheaper below"
            else:
                value=None
                kind="always cheaper" if dmc<=0 and best["SC"]<=other["SC"] else "never cheaper"
            comparisons.append({"key":key,"other":arm,"kind":kind,"qf_star":value})
    result={"input_sha256":MANIFEST_HASH,"cells":cells,"comparisons":comparisons}
    with a.output.open("x") as f:json.dump(result,f,indent=2,allow_nan=False);f.write("\n")


if __name__ == "__main__":main()
