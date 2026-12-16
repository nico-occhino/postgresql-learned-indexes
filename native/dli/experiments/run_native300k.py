"""Drive native PostgreSQL E1 against the verified local SISAP23 references."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import random
import re
import struct
import tempfile
import time

import numpy as np
import psycopg

from native.dli.train_router import sample_indices, train
from native.dli.experiments.preflight import digest, plan_nodes, read_json_lines

BUDGETS = (2000, 8000, 32000)
FULL = 2**31 - 1
INDEX = "temporal_idx"
QUERY = "SELECT ARRAY(SELECT id FROM live ORDER BY embedding <=> %s::halfvec LIMIT 30)"


def copy_into(db, table, path):
    with path.open("rb") as source, db.cursor() as cursor:
        with cursor.copy(f"COPY {table} FROM STDIN (FORMAT binary)") as stream:
            while data := source.read(1024 * 1024):
                stream.write(data)


def write(stream, row):
    stream.write(json.dumps(row, allow_nan=False) + "\n")
    stream.flush()


def train_locked(db, iteration, retrain, threads, chunk_rows, index=INDEX, metric="cosine"):
    if not chunk_rows:
        payload = db.execute("SELECT dli_research.temporal_training(%s::regclass,%s)",
                             (index, retrain), binary=True).fetchone()[0]
        if not payload:
            return None, None
        dims, buckets, rows = struct.unpack_from(">III", payload)
        data = np.frombuffer(payload, dtype=">f2", offset=12).reshape(rows, dims)
        model, training = train(data.astype("<f2"), buckets, 42 + iteration, threads, metric=metric)
        training["export_sha256"] = hashlib.sha256(payload).hexdigest()
        return model, training

    statement = "SELECT dli_research.temporal_training_range(%s::regclass,%s,%s,%s)"
    started = time.perf_counter()
    cpu_started = time.process_time()
    write_seconds = 0.0
    header = db.execute(statement, (index,retrain,0,0), binary=True).fetchone()[0]
    if not header:
        return None, None
    dims,buckets,rows = struct.unpack(">III",header)
    digest = hashlib.sha256(header)
    # Keep the stored matrix on node-local temporary space. Sampling/training
    # reads only the selected Float16 rows into its numerical working set.
    with tempfile.TemporaryDirectory(prefix="dli-training-") as temp:
        data = np.memmap(Path(temp)/"vectors.f16le",mode="w+",dtype="<f2",shape=(rows,dims))
        for first in range(0,rows,chunk_rows):
            count = min(chunk_rows,rows-first)
            block = db.execute(statement,(index,retrain,first,count),binary=True).fetchone()[0]
            if struct.unpack_from(">III",block) != (dims,buckets,count):
                raise ValueError("locked training range changed shape")
            digest.update(memoryview(block)[12:])
            before_write = time.perf_counter()
            data[first:first+count] = np.frombuffer(block,dtype=">f2",offset=12).reshape(count,dims)
            write_seconds += time.perf_counter() - before_write
        export_seconds = time.perf_counter() - started
        export_cpu = time.process_time() - cpu_started
        model,training = train(data,buckets,42+iteration,threads,metric=metric)
        del data
    training["export_sha256"] = digest.hexdigest()
    training.update(export_mode="range", export_chunk_rows=chunk_rows,
                    stream_and_spool_seconds=export_seconds, stream_client_cpu_seconds=export_cpu,
                    client_matrix_write_seconds=write_seconds, exported_rows=rows,
                    exported_vector_bytes=rows * dims * 2,
                    source_export_visits=rows * ((rows + chunk_rows - 1) // chunk_rows))
    return model,training


def read_stream(db, data, index, retrain, ordered, positions, header):
    """Transfer bounded target-list SRF frames into the selected mmap."""
    statement = "SELECT dli_research.temporal_training_stream(%s::regclass,%s,%s::bigint[])"
    dimensions, _, population = struct.unpack(">III", header)
    width = dimensions * 2
    offset = 0
    write_seconds = 0.0
    frames = 0
    output_hash = hashlib.sha256(header)
    started = time.perf_counter()
    cpu = time.process_time()
    with db.cursor() as cursor:
        stream = cursor.stream(statement, (index, retrain, ordered), binary=True)
        source_header = next(stream, (None,))[0]
        if source_header != header:
            raise ValueError("locked temporal stream changed shape")
        while offset < len(data):
            (block,) = next(stream, (b"",))
            count, remainder = divmod(len(block), width)
            if remainder or not count or offset + count > len(data):
                raise ValueError("invalid temporal training stream frame")
            values = np.frombuffer(block, dtype=">f2").reshape(count, dimensions)
            before_write = time.perf_counter()
            end = offset + count
            if positions is None:
                data[offset:end] = values
                output_hash.update(block)
            else:
                data[positions[offset:end]] = values
            write_seconds += time.perf_counter() - before_write
            offset = end
            frames += 1
        (footer,) = next(stream, (b"",))
        if len(footer) != 56 or next(stream, None) is not None:
            raise ValueError("missing or repeated temporal source digest")

    generation, visited, traversal_us = struct.unpack_from(">QQQ", footer)
    source_hash = footer[24:].hex()
    if visited != population or (positions is None and output_hash.hexdigest() != source_hash):
        raise ValueError("temporal source digest or population mismatch")
    return {"source_generation": generation, "source_export_visits": visited,
            "native_traversal_seconds": traversal_us / 1_000_000,
            "stream_and_spool_seconds": time.perf_counter() - started,
            "stream_client_cpu_seconds": time.process_time() - cpu,
            "client_matrix_write_seconds": write_seconds, "stream_frames": frames,
            "exported_rows": len(data), "exported_vector_bytes": len(data) * width,
            "export_sha256": source_hash}


def export_stream(db, index, retrain, iteration, threads, mode, temp):
    start = time.perf_counter()
    header = db.execute("SELECT dli_research.temporal_training_range(%s::regclass,%s,0,0)",
                        (index, retrain), binary=True).fetchone()[0]
    if not header:
        return None
    header_seconds = time.perf_counter() - start
    dimensions, buckets, population = struct.unpack(">III", header)
    seed = 42 + iteration
    start = time.perf_counter()
    ordinals = sample_indices(population, buckets, seed, threads) if mode == "sample" else None
    positions = np.argsort(ordinals) if ordinals is not None else None
    ordered = ordinals[positions].tolist() if ordinals is not None else None
    select_seconds = time.perf_counter() - start
    count = len(ordinals) if ordinals is not None else population
    data = np.memmap(Path(temp) / "vectors.f16le", mode="w+", dtype="<f2", shape=(count, dimensions))
    profile = read_stream(db, data, index, retrain, ordered, positions, header)
    profile.update(export_mode=mode, metadata_seconds=header_seconds, select_ordinals_seconds=select_seconds)
    return header, data, ordinals, profile


def train_export(export, iteration, threads, observe=None, metric="cosine"):
    header, data, ordinals, profile = export
    _, buckets, population = struct.unpack(">III", header)
    compute_started = time.perf_counter()
    model, training = train(data, buckets, 42 + iteration, threads, population=population, ordinals=ordinals,
                            metric=metric)
    training["trainer_wall_seconds"] = time.perf_counter() - compute_started
    if observe:
        observe("after_training")
    training.update(profile)
    return model, training


def train_stream(db, iteration, retrain, threads, index, mode, observe=None, metric="cosine"):
    with tempfile.TemporaryDirectory(prefix="dli-training-") as temp:
        export = export_stream(db, index, retrain, iteration, threads, mode, temp)
        if export is None:
            return None, None
        if observe:
            observe("after_export")
        model, training = train_export(export, iteration, threads, observe, metric)
        del export
        return model, training


def publish(db, index, model, retrain, training, wal, observe=None):
    native_started = time.perf_counter()
    event = db.execute("SELECT dli_research.compact_temporal(%s::regclass,%s,%s)",
                       (index, model, retrain)).fetchone()[0]
    native_seconds = time.perf_counter() - native_started
    if observe:
        observe("after_native_publication")
    size, wal_bytes = db.execute(
        "SELECT pg_relation_size(%s),pg_wal_lsn_diff(pg_current_wal_insert_lsn(),%s)",
        (index, wal)).fetchone()
    if event["published"]:
        if (training is None) != event["model_reused"]:
            raise ValueError("training and model-reuse markers disagree")
        if training and training["model_sha256"] != event["model_sha256"]:
            raise ValueError("trained model does not match the published router")
        if training and training.get("source_generation", event["generation"] - 1) != event["generation"] - 1:
            raise ValueError("training stream and publication generations disagree")
    return event, size, int(wal_bytes), native_seconds


def finish_compaction(result, training, started, commit_started, iteration):
    event, size, wal_bytes, native_seconds = result
    event.update(iteration=iteration, index_bytes=size, wal_bytes=wal_bytes,
                 maintenance_ms=1000 * (time.perf_counter() - started), training=training,
                 native_call_seconds=native_seconds, commit_seconds=time.perf_counter() - commit_started)
    return event


def compact(db, events, iteration, retrain, threads, chunk_rows=0, index=INDEX, *, export_mode="range", observe=None,
            metric="cosine"):
    # The default path keeps the original locks from training export to commit.
    with db.transaction():
        started = time.perf_counter()
        wal = db.execute("SELECT pg_current_wal_insert_lsn()").fetchone()[0]
        if export_mode == "range":
            model, training = train_locked(db, iteration, retrain, threads, chunk_rows, index, metric)
        else:
            model, training = train_stream(db, iteration, retrain, threads, index, export_mode, observe, metric)
        result = publish(db, index, model, retrain, training, wal, observe)
        commit_started = time.perf_counter()
    event = finish_compaction(result, training, started, commit_started, iteration)
    write(events, event)
    return event


def scan_names(plan):
    return {(n["Node Type"], n.get("Index Name")) for n in plan_nodes(plan[0]["Plan"])
            if n["Node Type"].endswith("Scan")}


def measure(db, phase, expected, queries, warmup, truth, out):
    if db.execute("SELECT count(*) FROM live").fetchone()[0] != expected:
        raise ValueError(f"wrong row count at {phase}")
    qids = [qid for (p, qid) in truth if p == phase]
    if not qids:
        raise ValueError(f"missing independent ground truth for {phase}")
    point_data = defaultdict(list)
    notices = []
    with db.transaction():
        default = db.execute("EXPLAIN (FORMAT JSON) " + QUERY, (queries[1001],)).fetchone()[0]
        write(out["plans"], {"phase":phase, "budget":"default", "plan":default})
        db.execute("SET LOCAL enable_seqscan=off")
        for budget in (*BUDGETS, FULL):
            db.execute("SELECT set_config('dli.temporal_budget',%s,true)", (str(budget),))
            def capture(diagnostic):
                match = re.search(r"posting_slots=(\d+) scored=(\d+) fallbacks=(\d+)",
                                  diagnostic.message_primary or "")
                if match:
                    notices.append([int(value) for value in match.groups()])

            notices.clear()
            db.add_notice_handler(capture)
            try:
                db.execute("SET LOCAL dli.trace=on")
                plan = db.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + QUERY,
                                  (queries[1001],)).fetchone()[0]
                db.execute("SET LOCAL dli.trace=off")
            finally:
                db.remove_notice_handler(capture)
            if len(notices) != 1 or notices[0][2] != 0:
                raise ValueError(f"missing or unexpected candidate accounting: {notices}")
            if scan_names(plan) != {("Index Scan",INDEX)}:
                raise ValueError(f"not a named ordered scan at {phase}/{budget}")
            write(out["plans"], {"phase":phase,"budget":budget,"plan":plan,"candidate_trace":notices[0]})
            if budget == FULL:
                if notices[0][1] != expected:
                    raise ValueError(f"full-route physical candidates disagree at {phase}")
                for qid in (1001, next(q for q in qids if q != 1001)):
                    actual = db.execute(QUERY, (queries[qid],)).fetchone()[0]
                    expected_ids = truth[phase,qid]
                    if len(actual) != 30 or len(set(actual)) != 30:
                        raise ValueError("exhaustive route underfilled")
                    # Use the heap operator to disambiguate equal-score ties.
                    if set(actual) != set(expected_ids):
                        scores = "SELECT array_agg(embedding <=> %s::halfvec ORDER BY 1) FROM live WHERE id=ANY(%s)"
                        def ranked(ids):
                            return sorted(db.execute(scores, (queries[qid],ids)).fetchone()[0])
                        if ranked(actual) != ranked(expected_ids):
                            raise ValueError(f"exhaustive search disagrees at {phase}/{qid}")
                    write(out["audits"], {"phase":phase,"qid":qid,"ids":actual})
                continue
            for probe in warmup:
                db.execute(QUERY, (probe,)).fetchone()
        order = [(qid,budget) for qid in qids for budget in BUDGETS]
        random.Random(20261121).shuffle(order)
        current = None
        for qid, budget in order:
            if current != budget:
                db.execute("SELECT set_config('dli.temporal_budget',%s,true)", (str(budget),))
                current = budget
            ms, ids = db.execute("SELECT * FROM measure_temporal(%s::halfvec)", (queries[qid],)).fetchone()
            if len(ids) != len(set(ids)) or any(i < 1 or i > 300000 for i in ids):
                raise ValueError("invalid returned IDs")
            if phase == "post_update" and any(129 <= i <= 256 for i in ids):
                raise ValueError("returned a deleted ID")
            ref = truth[phase,qid]
            recall = [len(set(ids[:k]) & set(ref[:k]))/k for k in (10,30)]
            panel = "validation" if qid > 1000 else "qdrant"
            point_data[budget,panel].append((ms,*recall))
            write(out["queries"],{"phase":phase,"budget":budget,"qid":qid,"ids":ids,"ms":ms})
    for (budget,panel), rows in sorted(point_data.items()):
        lat,r10,r30 = np.asarray(rows).T
        write(out["summary"],{"phase":phase,"budget":budget,"panel":panel,
                              "queries":len(rows),"p50_p95_p99_ms":np.percentile(lat,[50,95,99]).tolist(),
                              "recall_at_10":float(r10.mean()),"recall_at_30":float(r30.mean())})


def run(db, args):
    for command in (
        "CREATE EXTENSION vector",
        "CREATE EXTENSION lmi VERSION '0.4'",
        "CREATE EXTENSION dli",
        "SET jit=off",
        "SET track_io_timing=on",
        "SET max_parallel_workers_per_gather=0",
        "SET work_mem='96MB'",
        "CREATE TABLE incoming(id int PRIMARY KEY, embedding halfvec(768) NOT NULL)",
        "CREATE TABLE queries(LIKE incoming INCLUDING ALL)",
        "CREATE TABLE warmup(LIKE incoming INCLUDING ALL)",
        "CREATE TABLE live(LIKE incoming INCLUDING ALL)",
        "CREATE INDEX temporal_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops) "
        + ("WITH(temporal=true, recycle_postings=true)" if args.recycle_postings else "WITH(temporal=true)"),
        """CREATE FUNCTION measure_temporal(q halfvec) RETURNS TABLE(ms float8, ids int[])
        LANGUAGE plpgsql AS $$
        DECLARE started timestamptz := clock_timestamp();
        BEGIN
          EXECUTE 'SELECT ARRAY(SELECT id FROM live ORDER BY embedding <=> $1 LIMIT 30)'
              INTO ids USING q;
          ms := extract(epoch FROM clock_timestamp()-started)*1000;
          RETURN NEXT;
        END $$""",
    ):
        db.execute(command)
    copy_into(db, "incoming", args.inputs / "corpus.copy")
    copy_into(db, "queries", args.inputs / "queries.copy")
    copy_into(db, "warmup", args.warmup)
    queries = dict(db.execute("SELECT id,embedding::text FROM queries").fetchall())
    warmup = [probe for probe, in db.execute("SELECT embedding::text FROM warmup ORDER BY id")]
    truth = {(r["phase"],r["qid"]):r["ids"] for r in read_json_lines(args.exact / "exact_results.jsonl")}
    outputs = {name:(args.out / f"{name}.jsonl").open("x")
               for name in ("publications","mutations","queries","plans","audits","summary")}
    try:
        for end in range(5000,300001,5000):
            t = time.perf_counter()
            db.execute("INSERT INTO live SELECT * FROM incoming WHERE id>%s AND id<=%s ORDER BY id",
                       (end-5000,end))
            write(outputs["mutations"],{"end":end,"insert_ms":1000*(time.perf_counter()-t)})
            event = compact(db,outputs["publications"],end//5000,args.retrain,args.threads,args.training_chunk_rows,
                            export_mode=args.training_export)
            if not event["published"]:
                raise ValueError("a full committed buffer did not publish")
            if end % 50000 == 0:
                db.execute("ANALYZE live")
                print(f"Checkpoint {end}", flush=True)
                measure(db,str(end),end,queries,warmup,truth,outputs)
        db.execute("UPDATE live l SET embedding=s.embedding FROM incoming s WHERE s.id=l.id AND l.id<=128")
        db.execute("DELETE FROM live WHERE id BETWEEN 129 AND 256")
        # AUTO can skip the index when few heap pages contain dead TIDs.
        db.execute("VACUUM (INDEX_CLEANUP ON, ANALYZE ON) live")
        measure(db,"post_update",299872,queries,warmup,truth,outputs)
        if db.execute("SELECT to_regprocedure('dli_research.temporal_page_census(regclass)') IS NOT NULL").fetchone()[0]:
            with (args.out / "census.jsonl").open("x") as file:
                write(file, db.execute("SELECT dli_research.temporal_page_census('temporal_idx')").fetchone()[0])
    finally:
        for stream in outputs.values():
            stream.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("inputs","exact","warmup","out"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--threads",type=int,default=4)
    parser.add_argument("--retrain",action="store_true")
    parser.add_argument("--training-chunk-rows",type=int,default=100_000)
    parser.add_argument("--recycle-postings", action="store_true")
    parser.add_argument("--training-export", choices=("range", "full", "sample"), default="sample")
    args = parser.parse_args()
    if args.training_chunk_rows < 0:
        parser.error("--training-chunk-rows must be nonnegative")
    args.out.mkdir()
    exact = json.loads((args.exact / "exact_validation.json").read_text())
    if exact["status"] != "passed" or any(digest(args.exact / k) != v for k,v in exact["artifacts_sha256"].items()):
        raise ValueError("independent exact archive did not verify")
    with psycopg.connect("",autocommit=True) as db:
        run(db,args)
    (args.out / "COMPLETE").write_text("All 300K temporal checkpoints finished.\n")


if __name__ == "__main__":
    main()
