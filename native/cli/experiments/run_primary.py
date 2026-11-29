"""Run the registered CLI arm against a private PostgreSQL socket."""

import argparse
from collections import Counter
import os
from pathlib import Path
import platform
import re
from time import perf_counter

import numpy as np
import psycopg
from psycopg import sql
import torch

from native.cli.experiments.replication_contract import Inputs, emit, live_digest, require
from native.cli.tests.smoke import apply_batch, digest, read_census, router_input
from native.cli.trainer import CentroidRouter, Router, Settings, build, configure_runtime, maintain, visible_insertions

INDEX = "cli_primary_idx"
TABLE = sql.Identifier("cli_primary")
TRACE = re.compile(r"CLI generation=(\d+) logits=(\d+) buckets=(\d+) slots=(\d+) "
                   r"tombstones=(\d+) visibility_probes=(\d+) scored=(\d+)")
COUNTERS = ("generation", "logits", "buckets", "slots", "tombstones", "visibility_probes", "scored")
EXACT = """WITH scored AS MATERIALIZED (
    SELECT id, embedding <=> %(q)s::halfvec AS d FROM cli_primary
), boundary AS (
    SELECT d FROM scored ORDER BY d,id OFFSET %(offset)s LIMIT 1
)
SELECT scored.id, scored.d FROM scored CROSS JOIN boundary
WHERE scored.d <= boundary.d + %(epsilon)s ORDER BY scored.d, scored.id"""
APPROX = """SELECT id, embedding <=> %(q)s::halfvec AS d
            FROM cli_primary ORDER BY d,id LIMIT %(k)s"""


def plan_nodes(node):
    yield node
    for child in node.get("Plans", ()):
        yield from plan_nodes(child)


def explain(conn, statement, params):
    return conn.execute("EXPLAIN (FORMAT JSON) " + statement, params).fetchone()[0][0]["Plan"]


def vector_literal(vector):
    return "[" + ",".join(str(float(x)) for x in vector) + "]"


def tune_scan(conn, approx, budget=None):
    for name, value in (("enable_seqscan", not approx), ("enable_indexscan", approx),
                        ("enable_bitmapscan", False), ("enable_indexonlyscan", False),
                        ("cli.trace_search", approx)):
        conn.execute("SELECT set_config(%s,%s,true)", (name, "on" if value else "off"))
    if budget is not None:
        conn.execute("SELECT set_config('cli.search_budget',%s,true)", (str(budget),))


def oracle(conn, params):
    with conn.transaction():
        tune_scan(conn, False)
        plan = explain(conn, EXACT, params)
        scans = [p for p in plan_nodes(plan) if p.get("Relation Name") == "cli_primary"]
        require(len(scans) == 1 and scans[0]["Node Type"] == "Seq Scan", "oracle must be sequential")
        pairs = conn.execute(EXACT, params).fetchall()
    require(len(pairs) >= params["k"], "oracle lacks a rank boundary")
    return plan, {"top": [i for i, _ in pairs[:params["k"]]], "ties": [i for i, _ in pairs],
                  "threshold_distance": pairs[params["k"] - 1][1],
                  "best_distance": pairs[0][1]}


def approximate(conn, params, budget, notices):
    with conn.transaction():
        tune_scan(conn, True, budget)
        plan = explain(conn, APPROX, params)
        scans = [p for p in plan_nodes(plan) if p.get("Relation Name") == "cli_primary"]
        require(len(scans) == 1 and scans[0].get("Index Name") == INDEX, "query did not use its named CLI plan")
        notices.clear()
        start = perf_counter()
        pairs = conn.execute(APPROX, params).fetchall()
        traced_elapsed = perf_counter() - start
        messages = [TRACE.fullmatch(msg) for msg in notices if msg.startswith("CLI generation=")]
        require(len(messages) == 1 and messages[0] is not None, "expected one native CLI work record")
        counters = dict(zip(COUNTERS, map(int, messages[0].groups())))
    return plan, {"returned": [i for i, _ in pairs], "distances": [d for _, d in pairs],
                  "counters": counters, "traced_wall_seconds": traced_elapsed}


def write_sample(conn, ids, corpus, batch, stream, sample_size=1000):
    sample = ids[np.linspace(0, len(ids) - 1, min(sample_size, len(ids)), dtype=np.int64)]
    rows = conn.execute("SELECT id,halfvec_send(embedding) FROM cli_primary WHERE id=ANY(%s) ORDER BY id",
                        (sample.tolist(),)).fetchall()
    require([i for i, _ in rows] == sample.tolist(), "stored-byte sampling IDs changed")
    for point, raw in rows:
        expected = corpus[point - 1].astype(">f2").tobytes().hex()
        require(raw[4:].hex() == expected, "stored heap bytes differ from input")
        emit(stream, {"batch": batch, "id": point, "halfvec_network_hex": raw.hex()})
    conn.commit()


def create_index(conn, inputs, ids, settings):
    raw = inputs.corpus[ids.astype(np.int64) - 1]
    seal = conn.execute("SELECT cli_research.heap_digest('cli_primary','embedding')").fetchone()[0]
    conn.commit()
    start = perf_counter()
    trained, trace = build(ids, router_input(raw), inputs.job["b_max"], settings,
                           centroid=inputs.job["arm"] == "C-CLI")
    duration = perf_counter() - start
    with conn.transaction():
        for setting, value in dict(build_model=trained.hex(), build_heap_digest=seal,
                                   build_entropy=str(trace["initial_entropy"] or 0),
                                   build_bucket_max=str(inputs.job["b_max"]),
                                   build_imbalance="on" if inputs.job["arm"] == "CLI-I" else "off").items():
            conn.execute("SELECT set_config(%s,%s,true)", ("cli." + setting, value))
        conn.execute(f"CREATE INDEX {INDEX} ON cli_primary USING cli (embedding cli_research.halfvec_cosine_ops)")
    return dict(trace, publication="build", training_wall_seconds=duration)


@torch.no_grad()
def model_diagnostics(model_bytes, bucket_ids, vectors, inserted, old_assignment, affected, actual=None, conn=None):
    centroid = model_bytes[:4] == b"CLC1"
    model = CentroidRouter.decode(model_bytes) if centroid else Router.decode(model_bytes)
    total, maximum, cells, untouched, mismatch = 0.0, None, 0, 0, 0
    for start in range(0, len(vectors), 2048):
        stop = min(start + 2048, len(vectors))
        vectors_chunk = vectors[start:stop]
        logits = (torch.from_numpy(model.logits(vectors_chunk)) if centroid
                  else model(torch.from_numpy(vectors_chunk)))
        if actual is None:
            selected = logits[inserted[start:stop]]
            if selected.numel():
                total += selected.double().sum().item()
                peak = selected.max().item()
                maximum = peak if maximum is None else max(maximum, peak)
                cells += selected.numel()
        else:
            proposed = bucket_ids[logits.argmax(dim=1).numpy()]
            stable = ~affected[start:stop]
            untouched += int(stable.sum())
            mismatch += int(np.count_nonzero(proposed[stable] != old_assignment[start:stop][stable]))
            # The external BLAS can break nearly tied logits differently.
            # Confirm disagreements through the native scalar router.
            for j in np.flatnonzero(~stable & (proposed != actual[start:stop])):
                vector = vectors[start + int(j)]
                if centroid:
                    exact = np.zeros(len(bucket_ids), dtype=np.float32)
                    for d, coordinate in enumerate(vector):
                        exact += model.centers[:, d] * coordinate
                else:
                    raw = vector_literal(vector)
                    exact = conn.execute("SELECT lmi_research.router_logits(%s,%s::vector)",
                                         (model_bytes, raw)).fetchone()[0]
                require(bucket_ids[int(np.argmax(exact))] == actual[start + j], "affected argmax mismatch")
    return ({"batch_logit_mean": total / cells if cells else None, "batch_logit_max": maximum}
            if actual is None else {"routing_loss": None if centroid else mismatch / untouched if untouched else 0.0})


def maintain_index(conn, inputs, ids, inserted_ids, batch, settings):
    actual, old, before = read_census(conn, TABLE, INDEX)
    require(np.array_equal(ids, actual), "preparation membership differs from plan")
    before["batch"] = batch
    vectors = router_input(inputs.corpus[ids.astype(np.int64) - 1])
    inserted_ids = visible_insertions(inserted_ids, actual)
    inserted = np.isin(ids, inserted_ids)
    start = perf_counter()
    trained, trace = maintain(ids, vectors, old, inserted_ids, before["model"], before, settings)
    duration = perf_counter() - start
    trace.update(model_diagnostics(before["model"], np.asarray(before["bucket_ids"]), vectors[inserted],
                                   np.ones(int(inserted.sum()), dtype=bool), old, None),
                 initial_entropy=None if trained[:4] == b"CLC1" else before["initial_entropy"],
                 training_wall_seconds=None if trained[:4] == b"CLC1" else duration,
                 preparation_and_training_wall_seconds=duration)
    if trace["path"] in ("noop", "idle_empty"):
        trace["publication"] = trace["path"]
    else:
        publish_start = perf_counter()
        outcome = conn.execute(
            "SELECT cli_research.maintenance_publish(%s::regclass,%s,%s,%s::bigint[],%s::bigint[],%s,true)",
            (INDEX, before["digest"], trained, trace["bucket_ids"], trace["affected"], trace["recluster"])
        ).fetchone()[0]
        require(outcome == "published", f"isolated maintenance failed: {outcome}")
        conn.commit()
        trace.update(publication=outcome, publication_wall_seconds=perf_counter() - publish_start)
    visible, after, current = read_census(conn, TABLE, INDEX)
    affected = np.isin(old, trace["affected"])
    require(np.array_equal(visible, ids) and np.array_equal(old[~affected], after[~affected]),
            "maintenance changed live IDs or untouched assignments")
    require(current["generation"] == before["generation"] + (trace["publication"] == "published"),
            "unexpected selected generation")
    trace.update(model_diagnostics(current["model"], np.asarray(current["bucket_ids"]), vectors, inserted,
                                   old, affected, after, conn), affected_rows=int(affected.sum()),
                 reassigned_rows=int(np.count_nonzero(after[affected] != old[affected])),
                 created_ids=sorted(set(current["bucket_ids"]) - set(before["bucket_ids"])),
                 removed_ids=sorted(set(before["bucket_ids"]) - set(current["bucket_ids"])))
    conn.commit()
    return trace, after, current


def evaluate(conn, inputs, batch, rows, gold, plans, notices):
    for panel_name in inputs.panels:
        panel = inputs.panel(batch, panel_name)
        for order, (qid, query, source) in enumerate(zip(panel.ids, panel.queries, panel.source_gold)):
            identity = {"batch": batch, "panel": panel_name, "position": order, "query_id": int(qid)}
            params = {"q": vector_literal(query), "offset": inputs.k - 1, "k": inputs.k, "epsilon": inputs.epsilon}
            plan, truth = oracle(conn, params)
            emit(gold, dict(identity, **truth, source=source.tolist()))
            emit(plans, dict(identity, budget=None, plan=plan))
            for budget in inputs.budgets(batch, panel_name, order, len(panel.ids)):
                plan, result = approximate(conn, params, budget, notices)
                returned = set(result["returned"])
                result["g1"] = len(returned & set(truth["ties"])) / inputs.k
                result["strict_recall"] = len(returned & set(truth["top"])) / inputs.k
                result["source_recall"] = len(returned & set(source.tolist())) / inputs.k
                emit(rows, dict(identity, budget=budget, **result))
                emit(plans, dict(identity, budget=budget, plan=plan))


def run(conn, inputs, output, config, *, fixture_state=None):
    notices = []
    conn.add_notice_handler(lambda Diagnostic: notices.append(Diagnostic.message_primary))
    settings = Settings()
    for extension in ("vector", "lmi VERSION '0.4'", "cli"):
        conn.execute("CREATE EXTENSION " + extension)
    conn.execute(f"CREATE TABLE cli_primary (id bigint PRIMARY KEY, embedding halfvec({inputs.dims}) NOT NULL) "
                 "WITH (autovacuum_enabled=off)")
    conn.commit()
    with ((output / "rows.jsonl").open("x") as rows, (output / "oracle.jsonl").open("x") as gold,
          (output / "plans.jsonl").open("x") as plans, (output / "batches.jsonl").open("x") as batches,
          (output / "stored.jsonl").open("x") as stored, (output / "run.jsonl").open("x") as manifest):
        emit(manifest, {"job": inputs.job, "postgres": conn.info.server_version, "runtime": config,
                        "architecture": platform.machine(), "logical_cpus": os.cpu_count(),
                        "live_definition": "visible heap rows", "latency_status": "traced diagnostic only",
                        "unsupported_counters": ["isolated_lock_wait_seconds", "untraced_server_latency"]})
        conn.commit()
        live = np.zeros(inputs.rows + 1, dtype=bool)
        for batch, claim in enumerate(inputs.batches[:inputs.last + 1]):
            lsn = conn.execute("SELECT pg_current_wal_insert_lsn()").fetchone()[0]
            conn.commit()
            start = perf_counter()
            inserted, deleted = inputs.mutations(batch)
            require(not live[inserted].any(), "inserted ID is already live")
            live[inserted] = True
            require(live[deleted].all(), "deleted ID is absent")
            live[deleted] = False
            ids = np.flatnonzero(live).astype(np.uint64)
            require(len(ids) == claim["live_count"] and live_digest(ids) == claim["live_sha256"],
                    "mutation stream mismatches live ID ledger")
            apply_batch(conn, TABLE, inserted, deleted, inputs.corpus)
            ingest = perf_counter() - start
            if batch == 0:
                trace = create_index(conn, inputs, ids, settings)
                visible, assignment, current = read_census(conn, TABLE, INDEX)
                require(np.array_equal(ids, visible), "build membership differs from plan")
            else:
                trace, assignment, current = maintain_index(conn, inputs, ids, inserted, batch, settings)
            counts = Counter(assignment.tolist())
            sizes = [counts[b] for b in current["bucket_ids"]]
            install_size, relation_size, wal = conn.execute(
                "SELECT pg_relation_size('cli_primary_idx'), pg_total_relation_size('cli_primary'), "
                "pg_wal_lsn_diff(pg_current_wal_insert_lsn(),%s::pg_lsn)", (lsn,)).fetchone()
            conn.commit()
            emit(batches, dict(trace, batch=batch, live_count=len(ids), live_sha256=live_digest(ids),
                               selected_generation=current["generation"], model_sha256=digest(current["model"]),
                               preparation_digest=current["digest"], bucket_sizes=sizes,
                               allocated_buckets=len(sizes), residual_overflow=sum(n > inputs.job["b_max"] for n in sizes),
                               max_mean=max(sizes) * len(sizes) / len(ids), ingest_wall_seconds=ingest,
                               wal_cluster_delta=int(wal), index_bytes=install_size, table_total_bytes=relation_size))
            if batch < inputs.first:
                continue
            if fixture_state is not None:
                fixture_state(conn, batch)
            if batch in (inputs.first, inputs.last):
                write_sample(conn, ids, inputs.corpus, batch, stored)
            evaluate(conn, inputs, batch, rows, gold, plans, notices)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inputs", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--socket", type=Path, required=True)
    p.add_argument("--fixture", action="store_true")
    args = p.parse_args()
    require(args.socket.is_dir() and args.socket.is_absolute(), "only a private Unix-domain socket is accepted")
    if not args.fixture:
        require((args.inputs / "frozen_protocol.sha256").is_file(), "launch through the admitted release wrapper")
    inputs = Inputs(args.inputs, args.fixture)
    config = configure_runtime(1)
    with psycopg.connect(host=str(args.socket), dbname="cli_replication") as conn:
        require(conn.execute("SELECT NOT EXISTS (SELECT FROM pg_extension WHERE extname IN ('cli','vector','lmi'))")
                .fetchone()[0], "primary database must be empty")
        conn.commit()
        run(conn, inputs, args.output, config)


if __name__ == "__main__":
    main()
