"""Pool independently validated trigger windows without counting prefixes twice."""
import argparse
import json
from pathlib import Path

import numpy as np

from native.dli.experiments.r3_validation import LATE_BUDGETS, paired_batch_difference
from native.dli.experiments.run_shift_imbalance import ARMS, WINDOWS


def analyze(windows):
    ordered = sorted(windows, key=lambda report: report["window"])
    if [tuple(report["window"]) for report in ordered] != list(WINDOWS):
        raise ValueError("each preregistered window must appear exactly once")
    all_curves = []
    readings = {arm:[] for arm in ARMS}
    for report in ordered:
        first, last = report["window"]
        n = last - first + 1
        if (report["timed_rows"] != len(ARMS)*n*len(LATE_BUDGETS)*1032 or
            {(row["arm"],row["batch"]) for row in report["curves"]} !=
            {(arm,batch) for arm in ARMS for batch in range(first,last+1)}):
            raise ValueError("incomplete validated window")
        all_curves.extend(report["curves"])
        for arm in ARMS:
            recall = np.asarray(report["paired_recall_at_50k"][arm],dtype=float)
            if recall.shape != (n,1000) or not np.isfinite(recall).all() or not ((recall>=0)&(recall<=1)).all():
                raise ValueError("invalid paired recall rows")
            readings[arm].append(recall)
    readings = {arm:np.concatenate(parts) for arm,parts in readings.items()}
    shared = np.random.default_rng(20261127).integers(0,1000,size=(10_000,1000))
    contrasts = {}
    for arm,reference in (("trigger","e1"),("e1r","e1"),("trigger","e1r")):
        left,right = readings[arm],readings[reference]
        gain,interval = paired_batch_difference(left,right,seed=20261127)
        sampled = (left-right).mean(axis=0)[shared].mean(axis=1)
        contrasts[f"{arm}_minus_{reference}"] = {
            "recall_delta":gain,"ci95":interval,"shared_query_ci95":np.percentile(sampled,[2.5,97.5]).tolist()
        }
    e1r_gain = contrasts["e1r_minus_e1"]["recall_delta"]
    trigger_gain = contrasts["trigger_minus_e1"]
    recovery = trigger_gain["recall_delta"] / e1r_gain if e1r_gain>0 else None
    # The final job replays the entire prefix on one node, including all fits.
    final = ordered[-1]
    fit = final["trainer_wall_s"]
    fraction = fit["trigger"]/fit["e1r"]
    return {"mean_recall_at_50k":{arm:float(rows.mean()) for arm,rows in readings.items()},
            "paired_contrasts":contrasts,"recovered_fraction":recovery,"train_time_fraction":fraction,
            "quality_criterion_pass":recovery is not None and recovery>=.5 and trigger_gain["ci95"][0]>0 and fraction<=.5,
            "trainer_wall_s":fit,"maintenance_s":final["maintenance_s"],
            "triggered_retrains":final["triggered_retrains"],"census_decision_s":final["census_decision_s"],
            "curves":all_curves}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("verified_reports",nargs="+",type=Path)
    inputs = p.parse_args().verified_reports
    report = analyze([json.loads(path.read_text()) for path in inputs])
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
