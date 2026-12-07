"""Checked validation-only filtered cohorts for the F-PG rehearsal.

No test panel is accepted here. The exact PostgreSQL oracle must be checked
separately before shared G1 membership can be used to score an ANN response.
"""
import numpy as np

from native.dli.experiments.task43_filter_policy import candidate_cap
from native.dli.experiments.task43_g1 import require_eligible, recall_g1


def load_cohort(checked, batch, name, live, *, primary=False, unfiltered_val=False):
    # The rehearsal reads validation panels only; the primary (author freeze) reads the test panels only.
    # The 1M timing run reads the plan's unfiltered validation set "val" as s = 1: the shared predicate r < 10,000
    # matches every row, so its G1 is the unfiltered G1 (k = 30).
    if unfiltered_val:
        if name != "val" or primary:
            raise ValueError("the 1M timing run reads the unfiltered validation set only")
        meta = dict(checked.plan["batches"][batch]["sets"]["val"], filter={"key": "r", "lt": 10000}, k_eff=30,
                    live_matches=len(live), selectivity=1)
    else:
        prefixes = ("test_ind_", "test_cor_") if primary else ("val_ind_", "val_cor_")
        if not name.startswith(prefixes):
            raise ValueError("the rehearsal reads validation panels only; the primary reads test panels only")
        meta = checked.plan["batches"][batch]["sets"][name]
    field, threshold = meta["filter"]["key"], meta["filter"]["lt"]
    payload = checked.payload(field)
    matches = sum(payload[i - 1] < threshold for i in live)
    if matches != meta["live_matches"] or meta["k_eff"] != min(30, matches):
        raise ValueError("filtered live population differs from the plan")
    queries = np.frombuffer(checked.read(meta["queries"]), dtype="<f4")
    if queries.size != meta["n"] * 768:
        raise ValueError("filtered query shape differs from plan")
    queries = queries.reshape(meta["n"], 768)
    if not np.isfinite(queries).all() or not np.any(queries != 0, axis=1).all():
        raise ValueError("invalid cosine query")
    gold = checked.gold(batch, name, k_eff=30) if unfiltered_val else checked.gold(batch, name)
    for row, ties in zip(gold["gold"], gold["ties"], strict=True):
        require_eligible(row[:gold["k_eff"]], live, payload, threshold)
        require_eligible(ties, live, payload, threshold)
        if not set(row[:gold["k_eff"]]).issubset(ties):
            raise ValueError("stored gold is outside G1 tie membership")
    return {"queries": queries, "payload": payload, "field": field,
            "threshold": threshold, "cap": candidate_cap(len(live), format(meta["selectivity"], "g")),
            "gold": gold, "live_matches": matches}


def verify_exact(ids, cohort, query):
    k = cohort["gold"]["k_eff"]
    if len(ids) != k:
        raise ValueError("exact PostgreSQL oracle underfilled")
    # G1 permits a different ordering among IDs in the registered rank-30
    # tie set. It never permits an ID outside that stored-representation set.
    result = recall_g1(ids, cohort["gold"]["ties"][query], k)
    if k and result["hits"] != k:
        raise ValueError("PostgreSQL exact filtered oracle disagrees with shared G1")
    return result
