"""List every field mismatch between normalized analyzer outputs."""
import argparse
import json
import math
from pathlib import Path
from compare import compare


def report(a,b):
    def keyed(d):
        return {(r["gold_variant"],r["dataset"],r["workload"],r["family"],tuple(r["comparison"])):r
                for r in d["comparisons"]}
    left,right=keyed(a),keyed(b)
    result=compare(a,b)
    result["counts"]={k:dict(matching=0,mismatching=0,null_pairs=0)
                       for k in ("numeric_endpoints","decision","label","resamples_not_reached","metadata")}
    result["field_mismatches"]=[]
    result["cells"]=[]
    def record(key,field,x,y,kind):
        if kind=="numeric_endpoints":
            if x is None or y is None:
                equal=x is None and y is None
            else:
                equal=math.isfinite(x) and math.isfinite(y) and math.isclose(x,y,rel_tol=1e-9,abs_tol=0.)
        else:
            equal=x==y
        c=result["counts"][kind]
        c["matching" if equal else "mismatching"]+=1
        if x is None and y is None:
            c["null_pairs"]+=1
        if not equal:
            entry=dict(comparison=list(key[:-1])+[list(key[-1])],field=field,independent=x,qdrant=y)
            if kind=="numeric_endpoints" and x is not None and y is not None:
                entry["absolute_difference"]=abs(x-y)
                entry["relative_difference"]=abs(x-y)/max(abs(x),abs(y)) if x or y else 0.
            result["field_mismatches"].append(entry)
        return equal
    for key in sorted(left.keys() | right.keys()):
        if key not in left or key not in right:
            result["field_mismatches"].append(dict(comparison=str(key),field="missing comparison",
                independent=key in left,qdrant=key in right))
            continue
        x,y=left[key],right[key]
        metric=key[-1][-1]
        l,r=x["metrics"][metric],y["metrics"][metric]
        equal=True
        equal &= record(key,"R",l.get("R"),r.get("R"),"numeric_endpoints")
        for field in ("ci95","ci_bonferroni"):
            for i,side in enumerate(("lower","upper")):
                v=l.get(field)
                w=r.get(field)
                equal &= record(key,field+"."+side,None if v is None else v[i],
                                None if w is None else w[i],"numeric_endpoints")
        for field,kind in (("decision","decision"),("decision_before_bound_rule","decision"),("resamples_not_reached","resamples_not_reached")):
            equal &= record(key,field,l.get(field),r.get(field),kind)
        equal &= record(key,"labels",x["label"],y["label"],"label")
        for field in ("analysis_label","attained_share","upper_bound_batches"):
            equal &= record(key,field,x.get(field),y.get(field),"metadata")
        result["cells"].append(dict(variant=key[0],dataset=key[1],workload=key[2],
                                  family=key[3],comparison=list(key[4]),all_fields_match=bool(equal)))
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("left",type=Path)
    p.add_argument("right",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    if a.output.exists():
        raise ValueError("output exists")
    d=report(json.loads(a.left.read_bytes()),json.loads(a.right.read_bytes()))
    a.output.write_text(json.dumps(d,indent=2,allow_nan=False)+"\n")
    print(json.dumps({"pass":d["pass"],"counts":d["counts"],
                      "comparisons":len(d["cells"]),"mismatches":len(d["field_mismatches"])},indent=2))
