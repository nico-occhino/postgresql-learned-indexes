"""Exercise C-CLI native growth DEDRIFT on a constructed census."""

import argparse
from pathlib import Path

import numpy as np
import psycopg
from psycopg import sql

from native.cli.tests.smoke import check_queries, insert, read_census, router_input
from native.cli.trainer import CentroidRouter, Settings, configure_runtime, maintain

TABLE = sql.Identifier("centroid_items")
INDEX = "centroid_items_idx"
PUBLISH = ("SELECT cli_research.maintenance_publish(%s::regclass,%s,%s,%s::bigint[],"
           "%s::bigint[],%s,true)")


def check(conn):
    basis = np.eye(21, dtype=np.float32)
    raw = np.repeat(basis, 20, axis=0).astype("<f2")
    ids = np.arange(1, len(raw) + 1, dtype=np.uint64)
    for extension in ("vector", "cli"):
        conn.execute("CREATE EXTENSION " + extension)
    conn.execute("CREATE TABLE centroid_items (id bigint PRIMARY KEY, embedding halfvec(21))")
    insert(conn, TABLE, ids, raw)
    seal = conn.execute("SELECT cli_research.heap_digest('centroid_items','embedding')").fetchone()[0]
    for key, value in (("build_model", CentroidRouter(basis[:2]).encode().hex()), ("build_heap_digest", seal),
                       ("build_bucket_max", "300")):
        conn.execute("SELECT set_config(%s,%s,true)", ("cli." + key, value))
    conn.execute("CREATE INDEX centroid_items_idx ON centroid_items USING cli (embedding cli_research.halfvec_cosine_ops)")
    conn.commit()
    initial_ids, _, initial = read_census(conn, TABLE, INDEX)
    np.testing.assert_array_equal(initial_ids, ids)

    # Set up a legal, intentionally wide publication while preserving
    # B_last=2. The next maintenance must come from the C-CLI growth rule.
    args = (INDEX, initial["digest"], CentroidRouter(basis).encode(), list(range(21)), [0, 1], False)
    assert conn.execute(PUBLISH, args).fetchone()[0] == "published"
    conn.commit()
    visible, before, state = read_census(conn, TABLE, INDEX)
    np.testing.assert_array_equal(ids, visible)
    assert state["buckets_last"] == 2 and len(state["bucket_ids"]) == 21
    state["batch"] = 1

    invalid = bytearray(state["model"])
    invalid[16:20] = b"\0" * 4
    try:
        with conn.transaction():
            conn.execute(PUBLISH, (INDEX, state["digest"], bytes(invalid), state["bucket_ids"], [], False))
    except psycopg.errors.InvalidParameterValue:
        pass
    else:
        raise AssertionError("native decoder accepted a non-unit centroid")

    payload, record = maintain(ids, router_input(raw), before, ids[:0], state["model"], state, Settings())
    assert record["growth"] and record["recluster"] and record["drift"] is None
    assert record["replay_rows"] is None and record["fine_tune_epochs_run"] is None
    assert conn.execute(PUBLISH, (INDEX, state["digest"], payload, record["bucket_ids"], record["affected"],
                                  record["recluster"])).fetchone()[0] == "published"
    conn.commit()
    _, after, published = read_census(conn, TABLE, INDEX)
    assert published["generation"] == 3
    assert published["buckets_last"] == len(published["bucket_ids"])
    affected = np.isin(before, record["affected"])
    np.testing.assert_array_equal(after[~affected], before[~affected])
    logits = CentroidRouter.decode(published["model"]).logits(router_input(raw[affected]))
    expected = np.asarray(published["bucket_ids"])[logits.argmax(axis=1)]
    np.testing.assert_array_equal(after[affected], expected)
    check_queries(conn, TABLE, INDEX, raw[0], len(ids))
    print("C-CLI growth-only DEDRIFT published generation 3; native non-unit centroid rejected")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--socket", type=Path, required=True)
    args = p.parse_args()
    configure_runtime(1)
    with psycopg.connect(host=str(args.socket), dbname="centroid_publication") as conn:
        check(conn)


if __name__ == "__main__":
    main()
