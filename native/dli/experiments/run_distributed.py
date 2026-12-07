"""D-PG coordinator entry point: one arm over S running shard servers (see task43_dpg.py).

    run_distributed.py --config CONFIG.json --shards SHARDS.json --password-file FILE --output DIR

CONFIG: plan {path, sha256}, corpus, corpus_sha256, arm, grid, set, eval_batches, [queries], [threads].
SHARDS: [{"host", "address", "port"}] in shard order (shard i = splitmix64(id) mod S == i).
Writes rows/oracle/plans/batches/runtime JSONL, gates.json and driver_complete.json; FAILED.json on any stop.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import psycopg

from native.dli.experiments.task43_dpg import run_arm
from native.dli.experiments.task43_plan_io import CheckedPlan
from native.dli.experiments.temporal_quality import sha256


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--shards", type=Path, required=True)
    p.add_argument("--password-file", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    config = json.loads(a.config.read_text())
    shards = json.loads(a.shards.read_text())
    password = a.password_file.read_text().strip()
    a.output.mkdir()
    try:
        if sha256(Path(config["corpus"])) != config["corpus_sha256"]:
            raise ValueError("corpus hash mismatch")
        checked = CheckedPlan(config["plan"]["path"], config["plan"]["sha256"])
        if config.get("synthetic_fixture"):
            if not checked.plan.get("synthetic_fixture"):
                raise ValueError("fixture config needs a synthetic plan")
        elif checked.plan["rows"] != 100000 and config.get("mode") not in ("mpg-build", "main"):
            raise ValueError("feasibility runs use the 100K validation plan")
        if not config["set"].startswith("val") and config.get("mode") not in ("mpg-build", "main"):
            raise ValueError("feasibility runs read validation queries only")
        corpus = np.memmap(config["corpus"], dtype="<f2", mode="r").reshape(-1, 768)
        vectors = corpus[:checked.plan["rows"]]
        if checked.plan.get("payload_fields"):
            r, rc = checked.payload("r"), checked.payload("rc")
        elif config.get("mode") in ("mpg-build", "main"):
            # The unfiltered 1M W1 plan has no payloads; the columns are unused there and hold zeros (same schema).
            r = rc = np.zeros(checked.plan["rows"], dtype=np.int32)
        else:
            raise ValueError("plan has no filter payloads")
        gates = run_arm(config, checked, vectors, r, rc, shards, password, psycopg.connect, a.output)
        # HNSW has no exhaustive knob (amendment of 6 December 2026): its exhaustive gates are not applicable.
        required = [g for g in gates if not (config["arm"] == "hnsw" and g.startswith("exhaustive"))]
        if any(gates[g] <= 0 for g in required):
            raise ValueError(f"a gate was never exercised: {gates}")
        (a.output / "gates.json").write_text(json.dumps({"pass": True, "arm": config["arm"], "S": len(shards),
                                                         "counts": gates}, indent=2) + "\n")
    except Exception as exc:
        (a.output / "FAILED.json").write_text(json.dumps({"error": repr(exc)}) + "\n")
        raise
    (a.output / "driver_complete.json").write_text(json.dumps({"complete": True}) + "\n")


if __name__ == "__main__":
    main()
