"""Draft the agreement inventory from receipt-only archive checks."""
import argparse
import hashlib
import json
from pathlib import Path


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def build(root, check):
    rows=[]
    issues=[]
    for receipt in check["jobs"]:
        if receipt["job"].startswith("26183810."):
            continue
        required=("path","job","dataset","workload","arm","plan_variant","plan_sha256","plan_path")
        if any(key not in receipt for key in required):
            issues.append({"job":receipt["job"],"problem":"incomplete archive-check metadata"})
            continue
        row={key:receipt[key] for key in required}
        archive=root/receipt["path"].removeprefix("$ROOT/")
        if receipt["disagreements"]:
            issues.append({"job":receipt["job"],"problem":receipt["disagreements"]})
        if receipt["job"].startswith("26183789."):
            row["admission"]="incomplete, descriptive (A7.5)"
            row["analysis_batches"]=list(range(1,20))
            # This is the separately authorised gate job's output, not a work stream.
            candidates=list((root/"a9-20261130/results").glob("*26209089.pbs-m1.metacentrum.cz/killed-run.sha256"))
            if len(candidates)==1:
                checksum=candidates[0]
                row["checksum_path"]="$ROOT/"+checksum.relative_to(root).as_posix()
                row["checksum_manifest_sha256"]=sha(checksum)
                plan_receipt=checksum.parent/"plan.json.sha256"
                if plan_receipt.exists():
                    row["archived_plan_sha256"]=plan_receipt.read_text().split()[0]
                    if row["archived_plan_sha256"] != row["plan_sha256"]:
                        issues.append({"job":row["job"],"problem":"A7.5 plan receipt disagrees"})
                else:
                    issues.append({"job":row["job"],"problem":"A7.5 plan receipt missing"})
                gate=checksum.parent/"gates_batches_0_19.json"
                oracle=checksum.parent/"oracle.json"
                row["partial_gate_pass"]=json.loads(gate.read_bytes()).get("pass") is True if gate.exists() else None
                row["oracle_pass"]=json.loads(oracle.read_bytes()).get("pass") is True if oracle.exists() else None
                if row["partial_gate_pass"] is not True or row["oracle_pass"] is not True:
                    issues.append({"job":row["job"],"problem":"A7.5 gate/oracle pending or failed"})
            else:
                row["checksum_manifest_sha256"]=None
                row["checksum_path"]=None
                issues.append({"job":row["job"],"problem":"26209089 killed-run.sha256 pending"})
        else:
            row["admission"]=receipt["admission"]
            row["checksum_path"]=receipt["path"]+"/SHA256SUMS"
            row["checksum_manifest_sha256"]=receipt.get("sha256sums_sha256")
            row["analysis_batches"]=list(range(1,21))
            pin=archive/"plan.json.sha256"
            if pin.exists():
                recorded=pin.read_text().split()[0]
                row["archived_plan_sha256"]=recorded
                if recorded!=row["plan_sha256"]:
                    issues.append({"job":row["job"],"problem":"archived plan digest disagrees"})
            else:
                issues.append({"job":row["job"],"problem":"archived plan receipt missing"})
        rows.append(row)
    return {"state":"DRAFT — independent author/Claude verification required",
            "source_manifests":check["source_manifests"],"inputs":rows,"issues":issues,
            "primary_analysis_not_run":True}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("archive_check",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    if a.output.exists():
        raise ValueError("output exists")
    d=build(a.root.resolve(),json.loads(a.archive_check.read_bytes()))
    d["archive_check_sha256"]=sha(a.archive_check)
    a.output.write_text(json.dumps(d,indent=2)+"\n")
