"""Compare normalized independent analysis outputs without changing estimators."""
import argparse
import json
import math
from pathlib import Path


def compare(left, right):
    mismatches=[]
    if not left.get("manifest_sha256") or left.get("manifest_sha256") != right.get("manifest_sha256"):
        mismatches.append("frozen input manifest hash differs or is missing")
    def indexed(value):
        result={}
        for cell in value["comparisons"]:
            key=(cell["dataset"],cell["workload"],cell["family"],cell["gold_variant"],tuple(cell["comparison"]),cell.get("case_id"))
            if key in result:
                raise ValueError(f"duplicate comparison: {key}")
            result[key]=cell
        return result
    a,b=indexed(left),indexed(right)
    if a.keys()!=b.keys():
        mismatches.append("comparison inventories differ")
    for key in a.keys() & b.keys():
        x,y=a[key],b[key]
        for field in ("label","analysis_label","attained_share","upper_bound_batches"):
            if x.get(field)!=y.get(field):
                mismatches.append(f"{key}: {field}")
        if x["metrics"].keys()!=y["metrics"].keys():
            mismatches.append(f"{key}: metric inventories")
        for metric in x["metrics"].keys() & y["metrics"].keys():
            one,two=x["metrics"][metric],y["metrics"][metric]
            for field in ("decision","resamples_not_reached","valid_resamples"):
                if one.get(field)!=two.get(field):
                    mismatches.append(f"{key}: {metric}.{field}")
            for field in ("R","ci95","ci_bonferroni"):
                l,r=one.get(field),two.get(field)
                if l is None or r is None:
                    equal=l is None and r is None
                else:
                    l=l if isinstance(l,list) else [l]
                    r=r if isinstance(r,list) else [r]
                    equal=len(l)==len(r) and all(math.isfinite(u) and math.isfinite(v) and
                        math.isclose(u,v,rel_tol=1e-9,abs_tol=0.) for u,v in zip(l,r))
                if not equal:
                    mismatches.append(f"{key}: {metric}.{field}")
    if left.get("family_A9_A")!=right.get("family_A9_A"):
        mismatches.append("Family A9-A summary differs")
    return {"pass":not mismatches,"relative_tolerance":1e-9,"mismatches":mismatches}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("left",type=Path)
    p.add_argument("right",type=Path)
    args=p.parse_args()
    result=compare(json.loads(args.left.read_bytes()),json.loads(args.right.read_bytes()))
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result["pass"] else 1)
