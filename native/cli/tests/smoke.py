"""Local CLI correctness smoke. No timing or benchmark recall is collected."""

import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np
import psycopg
from psycopg import sql

from native.cli.trainer import Settings, build, configure_runtime, maintain, visible_insertions


def digest(data):
    return hashlib.sha256(data).hexdigest()


def router_input(half):
    # Same stages as halfvec_l2_normalize: double norm, Float32 quotient
    # conversion, then the half conversion before inference widening.
    wide = half.astype(np.float32)
    norm = np.sqrt(np.sum(wide.astype(np.float64) ** 2, axis=1))
    return (wide / norm[:, None]).astype("<f4").astype("<f2").astype(np.float32)


def insert(conn, table, ids, vectors):
    # PostgreSQL's binary COPY fields use network byte order, including
    # pgvector's halfvec send/receive payload.
    fmt = [("fields", ">i2"), ("id_size", ">i4"), ("id", ">i8"), ("vector_size", ">i4"),
           ("dimensions", ">i2"), ("unused", ">i2"), ("values", ">f2", vectors.shape[1])]
    with conn.cursor().copy(sql.SQL("COPY {} (id,embedding) FROM STDIN BINARY").format(table)) as copy:
        copy.write(b"PGCOPY\n\xff\r\n\0" + struct.pack(">ii", 0, 0))
        for start in range(0, len(ids), 2048):
            stop = min(start + 2048, len(ids))
            rows = np.zeros(stop - start, dtype=fmt)
            rows["fields"], rows["id_size"], rows["id"] = 2, 8, ids[start:stop]
            rows["vector_size"], rows["dimensions"] = 4 + 2 * vectors.shape[1], vectors.shape[1]
            rows["values"] = vectors[start:stop]
            copy.write(rows.tobytes())
        copy.write(struct.pack(">h", -1))


def apply_batch(conn, table, inserted, deleted, corpus):
    insert(conn, table, inserted, corpus[inserted.astype(np.int64) - 1])
    if len(deleted):
        query = sql.SQL("DELETE FROM {} WHERE id=ANY(%s)").format(table)
        result = conn.execute(query, (deleted.tolist(),))
        if result.rowcount != len(deleted):
            raise AssertionError("mutation deletes are not all live")
    conn.commit()
    if len(deleted):
        conn.autocommit = True
        try:
            conn.execute(sql.SQL("VACUUM (INDEX_CLEANUP ON, TRUNCATE OFF) {}").format(table))
        finally:
            conn.autocommit = False


def read_census(conn, table, index):
    data = conn.execute("SELECT cli_research.maintenance_export(%s::regclass)", (index,)).fetchone()[0]
    rows = conn.execute(sql.SQL("SELECT id,ctid::text FROM {} ORDER BY id").format(table)).fetchall()
    members = data.pop("members")
    ids = np.array([row[0] for row in rows], dtype=np.uint64)
    assigned = np.array([members.pop(tid) for _, tid in rows], dtype=np.int64)
    if members or data["invisible"]:
        raise AssertionError("unexpected protected or unmatched posting in the clean smoke")
    data["model"] = bytes.fromhex(data["model"])
    conn.commit()
    return ids, assigned, data


def sql_results(conn, table, index, vector, budget=None):
    text = "[" + ",".join(str(float(v)) for v in vector) + "]"
    query = sql.SQL("SELECT id, embedding <=> %s::halfvec AS d FROM {} ORDER BY d").format(table)
    with conn.transaction():
        conn.execute("SELECT set_config('enable_seqscan', %s, true)", ("on" if budget is None else "off",))
        conn.execute("SELECT set_config('enable_indexscan', %s, true)", ("off" if budget is None else "on",))
        if budget is not None:
            conn.execute("SELECT set_config('cli.search_budget', %s, true)", (str(budget),))
        plan = conn.execute(sql.SQL("EXPLAIN (FORMAT JSON) ") + query, (text,)).fetchone()[0][0]["Plan"]
        if budget is None:
            assert plan["Node Type"] == "Sort" and plan["Plans"][0]["Node Type"] == "Seq Scan", plan
        else:
            assert plan.get("Index Name") == index, plan
        rows = conn.execute(query, (text,)).fetchall()
    if any(a[1] > b[1] for a, b in zip(rows, rows[1:])):
        raise AssertionError("CLI distance order is not monotone")
    return rows


def check_queries(conn, table, index, query, live):
    exact = sql_results(conn, table, index, query)
    all_cli = sql_results(conn, table, index, query, live + 1)
    assert len(all_cli) == live and sorted(exact) == sorted(all_cli)
    a = sql_results(conn, table, index, query, 1)
    b = sql_results(conn, table, index, query, min(64, live))
    assert {row[0] for row in a} <= {row[0] for row in b} <= {row[0] for row in all_cli}


def check_normalization(conn, table, ids, raw):
    n = min(16, len(ids))
    rows = conn.execute(sql.SQL("SELECT halfvec_send(l2_normalize(embedding)) FROM {} WHERE id=ANY(%s) ORDER BY id")
                        .format(table), (ids[:n].tolist(),)).fetchall()
    native = np.stack([np.frombuffer(row[0], dtype=">f2", offset=4).astype(np.float32) for row in rows])
    np.testing.assert_array_equal(native, router_input(raw[:n]))
    conn.commit()


def workload(conn, name, batches, corpus, root, settings, runtime, live_claims=None, bucket_max=1000, centroid=False):
    table = sql.Identifier(name)
    index = name + "_cli"
    dimensions = corpus.shape[1]
    conn.execute(sql.SQL("CREATE TABLE {} (id bigint PRIMARY KEY, embedding halfvec({}) NOT NULL) "
                         "WITH (autovacuum_enabled=off)").format(table, sql.Literal(dimensions)))
    conn.commit()
    receipts = []
    for batch, (inserted, deleted) in enumerate(batches):
        apply_batch(conn, table, inserted, deleted, corpus)
        if batch == 0:
            ids = np.sort(inserted).astype(np.uint64)
            seal = conn.execute("SELECT cli_research.heap_digest(%s::regclass, 'embedding')", (name,)).fetchone()[0]
            conn.commit()
            raw = corpus[ids.astype(np.int64) - 1]
            check_normalization(conn, table, ids, raw)
            trained, trace = build(ids, router_input(raw), bucket_max, settings, centroid=centroid)
            with conn.transaction():
                for key, val in (("build_model", trained.hex()), ("build_heap_digest", seal),
                                 ("build_entropy", str(trace["initial_entropy"] or 0)), ("build_bucket_max", str(bucket_max))):
                    conn.execute("SELECT set_config(%s,%s,true)", ("cli." + key, val))
                conn.execute(sql.SQL("CREATE INDEX {} ON {} USING cli (embedding cli_research.halfvec_cosine_ops)")
                             .format(sql.Identifier(index), table))
            before = None
        else:
            ids, assignment, state = read_census(conn, table, index)
            before = dict(zip(ids.tolist(), assignment.tolist()))
            state["batch"] = batch
            trained, trace = maintain(ids, router_input(corpus[ids.astype(np.int64) - 1]), assignment,
                                      visible_insertions(inserted, ids), state["model"], state, settings)
            if trace["path"] not in ("noop", "idle_empty"):
                outcome = conn.execute(
                    "SELECT cli_research.maintenance_publish(%s::regclass,%s,%s,%s::bigint[],%s::bigint[],%s,true)",
                    (index, state["digest"], trained, trace["bucket_ids"], trace["affected"], trace["recluster"])).fetchone()[0]
                assert outcome == "published", outcome
                conn.commit()
            else:
                outcome = trace["path"]
            trace["publication"] = outcome
        live_ids, membership, current = read_census(conn, table, index)
        assert np.array_equal(ids, live_ids)
        if live_claims:
            assert {"count": len(ids), "sha256": digest(ids.astype("<u4").tobytes())} == live_claims[batch]
        if before is not None:
            affected = set(trace["affected"])
            assert all(old in affected or old == new for old, new in zip(before.values(), membership.tolist()))
            if trace["publication"] == "published":
                assert set(current["bucket_ids"]) == set(membership.tolist())
                assert current["generation"] == state["generation"] + 1
        query_id = int(ids[0])  # fixed correctness query per snapshot
        check_queries(conn, table, index, corpus[query_id - 1], len(ids))
        receipts.append(dict(trace, batch=batch, query_id=query_id, live_count=len(ids),
                             current_model_sha256=digest(current["model"]), selected_generation=current["generation"],
                             preparation_digest=current["digest"], live_sha256=digest(live_ids.astype("<u4").tobytes())))
        print(f"{name}: batch {batch} membership, named plan, exact order and monotone candidate coverage", flush=True)
    (root / f"{name}.json").write_text(json.dumps({"runtime": runtime, "batches": receipts},
                                                  sort_keys=True, indent=2) + "\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--socket", type=Path, required=True)
    p.add_argument("--prefixes", type=Path, required=True)
    p.add_argument("--corpus", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--centroid", action="store_true")
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    corpus = np.memmap(args.corpus, mode="r", dtype="<f2").reshape(-1, 768)
    rng = np.random.default_rng(17)
    tiny = rng.normal(size=(138, 4)).astype("<f2")
    with psycopg.connect(host=str(args.socket), dbname="cli_smoke") as conn:
        if args.verify:
            for name, data in (("w1", corpus), ("w3", corpus), ("small_delete", tiny)):
                state = json.loads((args.out / f"{name}.json").read_text())["batches"][-1]
                table = sql.Identifier(name)
                index = name + "_cli"
                ids, _, actual = read_census(conn, table, index)
                assert actual["digest"] == state["preparation_digest"]
                assert digest(actual["model"]) == state["current_model_sha256"]
                assert actual["generation"] == state["selected_generation"]
                check_queries(conn, table, index, data[state["query_id"] - 1], len(ids))
                print(f"{name}: restart state, named plan and exact order agree", flush=True)
            return
        args.out.mkdir(parents=True, exist_ok=False)
        runtime = configure_runtime(1)
        settings = Settings()
        conn.execute("CREATE EXTENSION vector")
        conn.execute("CREATE EXTENSION cli")
        conn.commit()
        for label in ("W1", "W3"):
            prefix = args.prefixes / label
            manifest = json.loads((prefix / "prefix-manifest.json").read_text())
            assert manifest["seed"] == 20261202
            for name, wanted in manifest["mutations"].items():
                assert digest((prefix / name).read_bytes()) == wanted
            batches = [[np.fromfile(prefix / f"batch_{i:02d}/{name}.u32", dtype="<u4")
                        for name in ("insert", "delete")] for i in range(3)]
            workload(conn, label.lower(), batches, corpus, args.out, settings, runtime, manifest["live"], centroid=args.centroid)
        workload(conn, "small_delete", [(np.arange(1, 121), np.empty(0, np.int64)),
                                       (np.arange(121, 139), np.r_[1:13, 121:127]),
                                       (np.empty(0, np.int64), np.arange(19, 42))],
                 tiny, args.out, settings, runtime, bucket_max=90, centroid=args.centroid)


if __name__ == "__main__":
    main()
