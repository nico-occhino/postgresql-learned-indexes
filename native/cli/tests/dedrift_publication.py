"""Force exactly one drift signal at a time through SQL publication."""

import argparse
import json
from pathlib import Path

import numpy as np
import psycopg
from psycopg import sql
import torch

from native.cli.tests.smoke import check_queries, digest, insert, read_census, router_input
from native.cli.trainer import Router, Settings, configure_runtime, maintain


def fixture(conn, arm):
    is_imbalance = arm == "cli_i"
    dims = 10 if is_imbalance else 2
    capacity = 200 if is_imbalance else 120
    model = Router(dims, dims, dims)
    with torch.no_grad():
        model.hidden.weight.copy_(torch.eye(dims))
        model.hidden.bias.zero_()
        model.output.weight.copy_(8 * torch.eye(dims))
        model.output.bias.zero_()
    # Controlled inputs give every bucket a member. The large bucket
    # passes the imbalance threshold while leaving DEDRIFT's k guard open.
    counts = [910, *([10] * 9)] if is_imbalance else [60, 60]
    raw = np.repeat(np.eye(dims, dtype="<f2"), counts, axis=0)
    incoming = np.repeat(raw[:1], 5, axis=0)
    if not is_imbalance:
        incoming[:] = 1    # Equal logits give one bit, above H_init + 0.3.
    source = np.concat((raw, incoming))
    n = len(raw)
    table = sql.Identifier(arm)
    idx = arm + "_idx"
    conn.execute(sql.SQL("CREATE TABLE {}(id bigint PRIMARY KEY, embedding halfvec({}) NOT NULL)")
                 .format(table, sql.Literal(dims)))
    insert(conn, table, np.arange(1, n + 1), raw)
    seal = conn.execute("SELECT cli_research.heap_digest(%s::regclass,'embedding')", (arm,)).fetchone()[0]
    current = model.encode()
    entropy = 0.2 if is_imbalance else 0.01
    for key, value in (("build_model", current.hex()), ("build_heap_digest", seal),
                       ("build_bucket_max", str(capacity)), ("build_entropy", str(entropy)),
                       ("build_imbalance", "on" if is_imbalance else "off")):
        conn.execute("SELECT set_config(%s,%s,true)", ("cli." + key, value))
    conn.execute(sql.SQL("CREATE INDEX {} ON {} USING cli (embedding cli_research.halfvec_cosine_ops)")
                 .format(sql.Identifier(idx), table))
    conn.commit()
    ids_inserted = np.arange(n + 1, len(source) + 1)
    insert(conn, table, ids_inserted, incoming)
    conn.commit()
    ids, assigned, state = read_census(conn, table, idx)
    state["batch"] = 1
    assert np.array_equal(ids, np.arange(1, len(source) + 1))
    assert state["imbalance"] == is_imbalance
    assert state["generation"] == 1
    raw_model, trace = maintain(ids, router_input(source), assigned, ids_inserted, state["model"], state, Settings())
    assert trace["recluster"] and trace["path"] == "recluster" and trace["drift"] and not trace["growth"]
    assert trace["entropy"] < entropy + 0.3 if is_imbalance else trace["entropy"] > entropy + 0.3
    assert trace["replay_target"] == len(ids) // 50
    assert trace["replay_rows"] == sum(trace["replay_quotas"].values())
    assert trace["fine_tune_epochs_configured"] == trace["fine_tune_epochs_run"] == 20
    result = conn.execute("SELECT cli_research.maintenance_publish(%s::regclass,%s,%s,%s::bigint[],%s::bigint[],true,true)",
                          (idx, state["digest"], raw_model, trace["bucket_ids"], trace["affected"])).fetchone()[0]
    assert result == "published"
    conn.commit()
    after, membership, published = read_census(conn, table, idx)
    assert np.array_equal(after, ids)
    assert published["generation"] == 2 and published["buckets_last"] == len(published["bucket_ids"])
    assert set(membership) == set(published["bucket_ids"])
    affected = np.isin(assigned, trace["affected"])
    assert np.array_equal(membership[~affected], assigned[~affected])
    # Compare each affected member with the published model's argmax.
    with torch.no_grad():
        logits = Router.decode(published["model"])(torch.from_numpy(router_input(source[affected])))
        expected = np.array(published["bucket_ids"])[logits.argmax(dim=1).numpy()]
    np.testing.assert_array_equal(membership[affected], expected)
    check_queries(conn, table, idx, raw[0], len(ids))
    return {"trace": trace, "publication": result, "selected_generation": published["generation"],
            "model_sha256": digest(published["model"]), "preparation_digest": published["digest"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--socket", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    runtime = configure_runtime(1)
    with psycopg.connect(host=str(args.socket), dbname="cli_dedrift") as conn:
        conn.execute("CREATE EXTENSION vector")
        conn.execute("CREATE EXTENSION cli")
        conn.commit()
        records = {arm: fixture(conn, arm) for arm in ("cli_entropy", "cli_i")}
    args.out.write_text(json.dumps({"runtime": runtime, "gates": records}, sort_keys=True, indent=2) + "\n")
    for arm in records:
        print(f"{arm}: generation 2, DEDRIFT argmax and exact SQL verified")


if __name__ == "__main__":
    main()
