"""D-PG coordinator: one independent PostgreSQL server per shard, shared-plan replay, fan-out queries and gates.

A research coordinator, not distributed MVCC. Every shard finishes its writes and maintenance before a snapshot is
queried (quiescent boundaries); a failure after any shard commits poisons the run (the disposable databases are
discarded, never continued). Point p belongs to shard splitmix64(p) mod S.

Arms (one per coordinator process, its own database on every shard):
  dli_best  native temporal DLI with track_live + consolidation, maintained per shard by TemporalBatch;
  hnsw      pgvector HNSW, built after batch 0 and maintained by inserts/deletes (BatchApply);
  cli/ccli  native CLI (MLP / centroid router, b_max 500), built and maintained per shard on that shard's own live
            vectors by the frozen trainer (no model is shared across shards or topologies).

Known answer (PostgreSQL G1, 6 December 2026 amendment): global gold = first 30 live rows by (<=>, id) over the union
of the shards, from verified sequential plans on every shard; ties = live rows with distance <= d_30 + EPS. An
independent float64 computation on the raw float16 rows must agree with it (each gold inside the other's tie set).
"""
from hashlib import sha256
import json
from time import perf_counter

import numpy as np

from native.dli.experiments.distributed_coordinator import membership_digest, shard_for
from native.dli.experiments.r3_validation import id_digest
from native.dli.experiments.task43_batch_apply import BatchApply
from native.dli.experiments.task43_copy import copy_to_live
from native.dli.experiments.task43_coordinator import coordinate
from native.dli.experiments.task43_g1 import recall_g1
from native.dli.experiments.task43_pg_gold import EPS
from native.dli.experiments.task43_plan_gate import require_plan
from native.dli.experiments.task43_plan_replay import PlanReplay
from native.dli.experiments.task43_shard_query import audit_plan, prepare, metric_sql
from native.dli.experiments.task43_temporal_batch import TemporalBatch
from native.dli.experiments.temporal_quality import literal, write

ARMS = ("dli_best", "hnsw", "cli", "ccli", "e1", "ivfflat")  # e1 and ivfflat: M-PG builds (S = 1)
METHOD = {"dli_best": "dli", "e1": "dli", "hnsw": "hnsw", "ivfflat": "ivfflat", "cli": "cli", "ccli": "ccli"}
INDEX = {"dli_best": "temporal_idx", "e1": "temporal_idx", "hnsw": "control_idx", "ivfflat": "control_idx",
         "cli": "cli_idx", "ccli": "cli_idx"}
B_MAX = 500
K = 30


class ShardView:
    """One shard's slice of a globally validated plan batch, in the shape TemporalBatch / CliShard consume."""
    shards = 1

    def __init__(self, shard, count):
        self.shard, self.count = shard, count
        self.live = set()
        self.pending = None

    def feed(self, batch):
        own = lambda ids: [i for i in ids if shard_for(i, self.count) == self.shard]  # noqa: E731
        inserts, deletes = own(batch["insert_ids"]), own(batch["delete_ids"])
        live = (self.live | set(inserts)) - set(deletes)
        summary = batch["shards"][self.shard]
        if membership_digest(live) != (summary["count"], summary["sha256_u64le"]):
            raise ValueError(f"shard {self.shard} view differs from the plan's shard ledger")
        self.live = live
        self.pending = {"batch": batch["batch"], "insert_ids": inserts, "delete_ids": deletes,
                        "live_count": len(live), "live_sha256_u32le": id_digest(live)}

    def advance(self):
        if self.pending is None:
            raise ValueError("shard view advanced without a fed batch")
        batch, self.pending = self.pending, None
        return batch


class CliShard:
    """Build (batch 0) and maintain (later batches) one shard's native CLI index on its own live vectors."""

    def __init__(self, view, db, vectors, payload_r, payload_rc, arm, settings):
        if arm not in ("cli", "ccli") or not db.autocommit:
            raise ValueError("CLI shard needs a declared CLI arm and an autocommit connection")
        self.view, self.db, self.vectors, self.arm = view, db, vectors, arm
        self.payload_r, self.payload_rc, self.settings = payload_r, payload_rc, settings
        self.built, self.poisoned = False, False

    def _census(self):
        from psycopg import sql
        from native.cli.tests.smoke import read_census
        return read_census(self.db, sql.Identifier("live"), INDEX[self.arm])

    def advance(self):
        from native.cli.tests.smoke import router_input
        from native.cli.trainer import build, maintain, visible_insertions
        if self.poisoned:
            raise RuntimeError("partial CLI batch: rebuild the disposable shard")
        batch = self.view.advance()
        try:
            with self.db.transaction():
                if batch["insert_ids"]:
                    copy_to_live(self.db, batch["insert_ids"], self.vectors, self.payload_r, self.payload_rc)
                if batch["delete_ids"]:
                    n = self.db.execute("DELETE FROM live WHERE id = ANY(%s)", (batch["delete_ids"],)).rowcount
                    if n != len(batch["delete_ids"]):
                        raise ValueError("CLI shard delete count differs from the plan")
            cleanup = None
            if batch["delete_ids"]:
                self.db.execute("VACUUM (INDEX_CLEANUP ON, TRUNCATE OFF) live")
                if self.built:  # execution-only amendment of 8 December 2026 (R3 post-fix port); gates unchanged
                    from native.dli.experiments.task43_cleanup import reconcile_cli
                    cleanup = reconcile_cli(self.db, INDEX[self.arm])
            ids = np.array(sorted(self.view.live), dtype=np.uint64)
            vectors = router_input(np.asarray(self.vectors[ids.astype(np.int64) - 1]))
            started = perf_counter()
            if not self.built:
                seal = self.db.execute("SELECT cli_research.heap_digest('live','embedding')").fetchone()[0]
                model, trace = build(ids, vectors, B_MAX, self.settings, centroid=self.arm == "ccli")
                trace["training_wall_seconds"] = perf_counter() - started
                with self.db.transaction():
                    for name, value in (("build_model", model.hex()), ("build_heap_digest", seal),
                                        ("build_entropy", str(trace["initial_entropy"] or 0)),
                                        ("build_bucket_max", str(B_MAX)), ("build_imbalance", "off")):
                        self.db.execute("SELECT set_config(%s,%s,true)", ("cli." + name, value))
                    self.db.execute("CREATE INDEX cli_idx ON live USING cli (embedding cli_research.halfvec_cosine_ops)")
                self.built = True
                trace["publication"] = "build"
                visible, _, current = self._census()
            else:
                actual, old, before = self._census()
                before["batch"] = batch["batch"]  # the trainer's seed label, as in run_primary.maintain_index
                if not np.array_equal(ids, actual):
                    raise ValueError("CLI shard heap differs from its planned membership")
                # A15-PG completes an interrupted batch with its own COPY and passes the batch's full insert list here.
                inserted = visible_insertions(np.array(batch.get("maintain_insert_ids", batch["insert_ids"]),
                                                       dtype=np.uint64), actual)
                model, trace = maintain(ids, vectors, old, inserted, before["model"], before, self.settings)
                trace["training_wall_seconds"] = perf_counter() - started
                if trace["path"] in ("noop", "idle_empty"):
                    trace["publication"] = trace["path"]
                else:
                    outcome = self.db.execute(
                        "SELECT cli_research.maintenance_publish(%s::regclass,%s,%s,%s::bigint[],%s::bigint[],%s,true)",
                        (INDEX[self.arm], before["digest"], model, trace["bucket_ids"], trace["affected"],
                         trace["recluster"])).fetchone()[0]
                    if outcome != "published":
                        raise ValueError(f"CLI shard maintenance failed: {outcome}")
                    trace["publication"] = outcome
                visible, after, current = self._census()
                affected = np.isin(old, trace["affected"])
                if not np.array_equal(old[~affected], after[~affected]):
                    raise ValueError("CLI maintenance changed untouched assignments")
                if current["generation"] != before["generation"] + (trace["publication"] == "published"):
                    raise ValueError("unexpected CLI selected generation")
            if not np.array_equal(visible, ids):
                raise ValueError("CLI index census differs from the shard's live rows")
        except Exception:
            self.poisoned = True
            raise
        keep = ("path", "publication", "training_wall_seconds", "initial_entropy", "bucket_ids", "recluster")
        return {"batch": batch["batch"], "live_count": len(ids), "live_sha256_u32le": batch["live_sha256_u32le"],
                "generation": current["generation"], "model_sha256": sha256(current["model"]).hexdigest(),
                "cleanup": cleanup, **{k: trace.get(k) for k in keep}}


def tie_width(query, max_norm, dim, metric):
    """Float32 accumulation bound, as in the Qdrant A9 plan. Squared units for euclid."""
    unit = dim * 2.0 ** -24
    if metric == "cosine":
        return unit
    norm = float(np.linalg.norm(np.asarray(query, np.float32).astype(np.float16).astype(np.float64)))
    return unit * norm * max_norm if metric == "dot" else unit * (norm + max_norm) ** 2


def tie_bound(distance, epsilon, metric):
    """Largest operator value inside the tie set of a 30th distance."""
    return (distance * distance + epsilon) ** 0.5 if metric == "euclid" else distance + epsilon


def exact_top(db, query, limit=K, metric="cosine"):
    """(rows [(id, distance)], plan) from a verified sequential plan on one shard."""
    statement = metric_sql("SELECT id, embedding <=> %s::halfvec AS distance FROM live ORDER BY distance, id LIMIT %s", metric)
    with db.transaction():
        db.execute("SET LOCAL enable_indexscan=off")
        db.execute("SET LOCAL enable_bitmapscan=off")
        plan = db.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + statement, (query, limit)).fetchone()[0]
        require_plan(plan, relation="live")
        rows = db.execute(statement, (query, limit)).fetchall()
    return [(int(i), float(d)) for i, d in rows], plan


def within(db, query, bound, metric="cosine"):
    with db.transaction():
        db.execute("SET LOCAL enable_indexscan=off")
        db.execute("SET LOCAL enable_bitmapscan=off")
        return sorted(int(r[0]) for r in db.execute(
            metric_sql("SELECT id FROM live WHERE (embedding <=> %s::halfvec) <= %s", metric), (query, bound)).fetchall())


# IVFFlat's own measure (author decision of 7 December 2026, M-PG): pgvector's IVFFlat halfvec_cosine_ops ranks by
# its support function 1, the negative inner product of l2_normalize'd halfvecs, not by <=> on the raw halfvec.
IVF_MEASURE = "-inner_product(l2_normalize(embedding), l2_normalize(%s::halfvec))"


def ivf_own_top(connections, query):
    """Exact top 30 under IVFFlat's own measure over the union of shards, with ties within EPS (sequential plans)."""
    rows = []
    for db in connections:
        with db.transaction():
            db.execute("SET LOCAL enable_indexscan=off")
            db.execute("SET LOCAL enable_bitmapscan=off")
            rows += [(int(i), float(m)) for i, m in db.execute(
                "SELECT id, " + IVF_MEASURE + " AS m FROM live ORDER BY m, id LIMIT %s", (query, K)).fetchall()]
    top = sorted(rows, key=lambda r: (r[1], r[0]))[:K]
    bound = top[-1][1] + EPS
    ties = []
    for db in connections:
        with db.transaction():
            db.execute("SET LOCAL enable_indexscan=off")
            db.execute("SET LOCAL enable_bitmapscan=off")
            ties += [int(r[0]) for r in db.execute(
                "SELECT id FROM live WHERE " + IVF_MEASURE + " <= %s", (query, bound)).fetchall()]
    return [i for i, _ in top], sorted(ties)


def global_oracle(connections, query, epsilon=EPS, metric="cosine"):
    """PostgreSQL G1 over the union of shards, plus each shard's own local known answer."""
    local = [exact_top(db, query, metric=metric) for db in connections]
    merged = sorted((r for rows, _ in local for r in rows), key=lambda r: (r[1], r[0]))[:K]
    if len(merged) != K:
        raise ValueError("global exact oracle underfilled")
    bound = tie_bound(merged[-1][1], epsilon, metric)
    ties = sorted(i for db in connections for i in within(db, query, bound, metric))
    gold = [i for i, _ in merged]
    if not set(gold) <= set(ties):
        raise ValueError("global gold outside its own tie set")
    shards = []
    for db, (rows, plan) in zip(connections, local):
        shard_ties = within(db, query, tie_bound(rows[-1][1], epsilon, metric), metric) if len(rows) == K else [i for i, _ in rows]
        shards.append({"gold": [i for i, _ in rows], "ties": shard_ties, "plan": plan})
    return {"gold": gold, "ties": ties, "d30": merged[-1][1], "shards": shards}


class NumpyOracle:
    """Independent float64 cosine distance on the raw float16 rows and the float16-cast query.

    The normalised float64 matrix of one live set is built once and reused for that snapshot's queries.
    """

    def __init__(self, vectors, live, metric="cosine", max_norm=None):
        self.metric, self.max_norm = metric, max_norm
        self.ids = np.array(sorted(live), dtype=np.int64)
        rows = np.asarray(vectors[self.ids - 1], dtype=np.float64)
        if metric == "cosine":
            rows /= np.linalg.norm(rows, axis=1)[:, None]
        if metric == "euclid":
            self.norms = np.einsum("ij,ij->i", rows, rows)
        self.rows = rows

    def __call__(self, query):
        q = np.asarray(query, dtype=np.float32).astype(np.float16).astype(np.float64)
        if self.metric == "euclid":
            d = np.sqrt(np.maximum(0, self.norms + q @ q - 2 * (self.rows @ q)))
        elif self.metric == "dot":
            d = -(self.rows @ q)
        else:
            d = 1.0 - self.rows @ (q / np.linalg.norm(q))
        order = np.lexsort((self.ids, d))[:K]
        bound = tie_bound(d[order[-1]], tie_width(query, self.max_norm, self.rows.shape[1], self.metric), self.metric)
        return [int(i) for i in self.ids[order]], sorted(int(i) for i in self.ids[d <= bound])


def numpy_oracle(vectors, live, query):
    return NumpyOracle(vectors, live)(query)


def corpus_max_norm(vectors, chunk=65536):
    """Largest stored row norm of the whole corpus, as in the Qdrant A9 plan."""
    return max(float(np.sqrt(np.einsum("ij,ij->i", x, x).max()))
               for x in (np.asarray(vectors[i:i + chunk], np.float64) for i in range(0, len(vectors), chunk)))


def oracles_agree(pg, independent):
    gold, ties = independent
    return set(pg["gold"]) <= set(ties) and set(gold) <= set(pg["ties"])


def connect_all(shards, dbname, password, connect):
    out = []
    for s in shards:
        db = connect(host=s["address"], port=s["port"], user="task43", password=password, dbname=dbname,
                     autocommit=True, prepare_threshold=None, connect_timeout=30)
        db.execute("SET jit=off")
        db.execute("SET max_parallel_workers_per_gather=0")
        out.append(db)
    return out


def setup_arm(admin, shards, arm, dbname, password, connect, dim=768, metric="cosine", reuse=False):
    if metric != "cosine":
        if arm not in ("hnsw", "e1", "dli_best") or len(shards) != 1 or (metric, dim) not in (("euclid",1024),("dot",128)):
            raise ValueError("unsupported native metric cell")
    elif dim not in (640, 768, 1024):
        raise ValueError("unapproved cosine dimension")
    for db in admin:
        db.execute("CREATE DATABASE " + dbname)
    conns = connect_all(shards, dbname, password, connect)
    extensions = ("vector", "lmi VERSION '0.4'", "cli") if arm in ("cli", "ccli") else ("vector", "lmi", "dli")
    for db in conns:
        for ext in extensions:
            db.execute("CREATE EXTENSION " + ext)
        db.execute(f"CREATE TABLE live(id int PRIMARY KEY, embedding halfvec({dim}) NOT NULL, payload_r int NOT NULL,"
                   " payload_rc int NOT NULL) WITH (autovacuum_enabled=off)")
        if arm in ("dli_best", "e1"):
            flags = ",track_live=true" if arm == "dli_best" else ""
            if reuse:  # page reuse, off in the Task 4.3 runs
                flags += ",recycle_drained_buffer=true,recycle_buffer_anchors=true,recycle_metadata=true"
            opclass = {"cosine": "cosine", "euclid": "l2", "dot": "ip"}[metric]
            db.execute("CREATE INDEX temporal_idx ON live USING dli(embedding dli_research.dli_halfvec_" + opclass + "_ops)"
                       " WITH (temporal=true,recycle_postings=true" + flags + ")")
            db.execute("SET dli.temporal_consolidate=" + ("on" if arm == "dli_best" else "off"))
        prepare(db, metric)
    return conns


def run_arm(config, checked, vectors, payload_r, payload_rc, shards, password, connect, output, log=print):
    """Replay the plan into S shards for one arm, evaluate the configured snapshots, enforce the gates."""
    arm, S = config["arm"], len(shards)
    if arm not in ARMS or S not in (1, 2, 4, 8):
        raise ValueError("unknown arm or shard count")
    if arm in ("e1", "ivfflat") and S != 1:
        raise ValueError("E1 and IVFFlat are M-PG arms (one server)")
    grid = config["grid"]
    if not grid or grid != sorted(set(grid)) or any(type(x) is not int or x <= 0 for x in grid):
        raise ValueError("grid must be strictly increasing positive integers")
    exhaustive = grid[-1] if arm != "hnsw" else None  # HNSW is never exhaustive (amendment of 6 December 2026)
    if arm == "ivfflat":  # exhaustive at probes = lists
        if exhaustive != config.get("ivfflat_lists"):
            raise ValueError("IVFFlat's highest knob must equal its lists")
    elif exhaustive is not None and exhaustive < checked.plan["rows"]:
        raise ValueError("highest knob of an exhaustive arm must cover every row")
    method, index = METHOD[arm], INDEX[arm]
    admin = connect_all(shards, "postgres", password, connect)
    dbname = "dpg_" + arm
    dim = vectors.shape[1]
    metric = config.get("metric", "cosine")
    conns = setup_arm(admin, shards, arm, dbname, password, connect, dim, metric, config.get("page_reuse", False))
    replay = PlanReplay(checked, S)
    views = [ShardView(i, S) for i in range(S)]
    if arm in ("dli_best", "e1"):
        ctrl = [TemporalBatch(v, db, vectors, payload_r, payload_rc, arm, threads=config.get("threads", 4), metric=metric)
                for v, db in zip(views, conns)]
    elif arm in ("hnsw", "ivfflat"):
        ctrl = BatchApply(replay, conns, vectors, payload_r, payload_rc, arm)
    else:
        from native.cli.trainer import Settings, configure_runtime
        configure_runtime(1)
        ctrl = [CliShard(v, db, vectors, payload_r, payload_rc, arm, Settings()) for v, db in zip(views, conns)]
    set_name, k = config["set"], K
    max_norm = None if metric == "cosine" else corpus_max_norm(vectors)
    first = config.get("query_start", 0)

    def panel(b):
        meta = checked.plan["batches"][b]["sets"][set_name]
        rows = np.frombuffer(checked.read(meta["queries"]), dtype="<f4").reshape(meta["n"], dim)
        rows = rows[:config.get("queries", meta["n"])]
        end = config.get("query_end", len(rows))
        if not 0 <= first < end <= len(rows):
            raise ValueError("invalid query range")
        return rows[first:end]

    queries = panel(0)
    evaluate = set(config["eval_batches"])
    gates = {"membership": 0, "global_oracle_independent": 0, "exhaustive_global": 0, "exhaustive_shard": 0,
             "named_plans": 0, "accounting": 0}
    logs = {n: (output / (n + ".jsonl")).open("x") for n in ("batches", "rows", "oracle", "plans", "runtime")}
    audit = config.get("empty_ivf_20261215", False)
    if audit:
        if arm != "ivfflat" or S != 1:
            raise ValueError("invalid empty-reply scope")
        logs["empty"] = (output / "empty_replies.jsonl").open("x")
        counts = {(b, k): dict(batch=b, budget=k, warmup=0, measured=0)
                  for b in sorted(evaluate) for k in grid}
    live = set()
    try:
        last = config.get("last_batch", len(checked.plan["batches"]) - 1)  # local tests only; jobs replay all
        for b in range(last + 1):
            started = perf_counter()
            if arm in ("hnsw", "ivfflat"):
                batch = ctrl.advance()
                if b == 0:
                    opts = " WITH (lists=" + str(int(config["ivfflat_lists"])) + ")" if arm == "ivfflat" else ""
                    for db in conns:
                        statement = ("CREATE INDEX control_idx ON live USING " + arm +
                                     "(embedding " + {"cosine":"halfvec_cosine_ops", "dot":"halfvec_ip_ops",
                                     "euclid":"halfvec_l2_ops"}[metric] + ")" + opts)
                        if arm == "ivfflat" and (config.get("ivf_build_mem") or config.get("ivf_build_2g")):
                            # Build-only memory for the 10,000-list IVF index (14 Dec amendment: 1M needs 4,993 MB,
                            # so 8GB; 2GB kept for older configs). Scoped to CREATE INDEX, checked reset before queries.
                            build_mem = config.get("ivf_build_mem", "2GB")
                            if build_mem not in ("2GB", "8GB"):
                                raise ValueError("unregistered IVF build memory")
                            previous = db.execute("SHOW maintenance_work_mem").fetchone()
                            with db.transaction():
                                db.execute("SET LOCAL maintenance_work_mem='" + build_mem + "'")
                                db.execute(statement)
                            if db.execute("SHOW maintenance_work_mem").fetchone() != previous:
                                raise ValueError("IVF build setting leaked into query phase")
                        else:
                            db.execute(statement)
                ledgers = [{"shard": i, **batch["shards"][i]} for i in range(S)]
                if config.get("matched_cleanup") and checked.plan["batches"][b]["deletes"]:
                    for db, ledger in zip(conns, ledgers):
                        before = perf_counter()
                        db.execute("VACUUM (INDEX_CLEANUP ON) live")
                        ledger["control_vacuum_s"] = perf_counter() - before
            else:
                batch = replay.advance()
                for v in views:
                    v.feed(batch)
                ledgers = []
                for i, (c, db) in enumerate(zip(ctrl, conns)):
                    if arm in ("dli_best", "e1"):
                        db.execute("SET dli.temporal_allocation=mdn_code")
                    ledgers.append({"shard": i, **c.advance()})
            live = set(replay.live)
            for i, db in enumerate(conns):
                db.execute("ANALYZE live")
                observed = [r[0] for r in db.execute("SELECT id FROM live ORDER BY id").fetchall()]
                summary = batch["shards"][i]
                if membership_digest(observed) != (summary["count"], summary["sha256_u64le"]):
                    raise ValueError(f"shard {i} heap differs from the plan's shard ledger")
                if arm == "dli_best":
                    db.execute("SET dli.temporal_allocation=proportional")
                gates["membership"] += 1
            if {r[0] for db in conns for r in db.execute("SELECT id FROM live").fetchall()} != live:
                raise ValueError("union of shard heaps differs from the plan's live set")
            write(logs["batches"], {"arm": arm, "S": S, "batch": b, "live_count": len(live),
                                    "live_sha256_u32le": checked.plan["batches"][b]["live_sha256"],
                                    "shards": ledgers, "maintenance_seconds": perf_counter() - started})
            if b in evaluate:
                if config.get("changing_panel"):
                    queries = panel(b)
                independent = NumpyOracle(vectors, live, metric, max_norm)
                for qi, vector in enumerate(queries, start=first):
                    q = literal(vector)
                    base = {"arm": arm, "S": S, "batch": b, "set": set_name, "query": qi}
                    oracle = global_oracle(conns, q, tie_width(vector, max_norm, dim, metric), metric)
                    reference = independent(vector)
                    agree = oracles_agree(oracle, reference)
                    if config.get("diagnostic_ip"):
                        if (arm, metric, dim, b, qi, S) != ("hnsw", "dot", 128, 17, 805, 1):
                            raise ValueError("unexpected diagnostic scope")
                        ids = sorted(set(reference[1]) | set(oracle["ties"]))
                        rows = conns[0].execute(
                            "SELECT id, embedding <#> %s::halfvec FROM live WHERE id = ANY(%s) ORDER BY id",
                            (q, ids)).fetchall()
                        q64 = np.asarray(vector, np.float32).astype(np.float16).astype(np.float64)
                        scores = -(independent.rows @ q64)
                        oracle["diagnostic"] = dict(
                            independent_gold=reference[0], independent_ties=reference[1],
                            epsilon=dim * 2.0 ** -24, postgres=rows,
                            float64=[(i, float(scores[np.searchsorted(independent.ids, i)])) for i in ids])

                    write(logs["oracle"], {**base, "gold": oracle["gold"], "ties": oracle["ties"],
                                           "d30": oracle["d30"], "independent_agrees": agree,
                                           "shards": oracle["shards"]})
                    if not agree:
                        raise ValueError("independent float64 oracle disagrees with the PostgreSQL global oracle")
                    gates["global_oracle_independent"] += 1
                    for knob in grid:
                        if qi == first:
                            for i, db in enumerate(conns):
                                plan = audit_plan(db, method, knob, index, q, metric=metric)
                                write(logs["plans"], {**base, "shard": i, "budget": knob, "plan": plan})
                                gates["named_plans"] += 1
                        if audit:
                            for phase in ("warmup", "measured"):
                                evidence = []
                                try:
                                    merged = coordinate(conns, method, knob, q, empty_audit=evidence)
                                finally:
                                    for raw in evidence:
                                        write(logs["empty"], {**base, "phase": phase, "budget": knob, **raw})
                                if not merged["rows"]:
                                    counts[b, knob][phase] += 1
                        else:
                            coordinate(conns, method, knob, q)  # untimed warm-up
                            merged = coordinate(conns, method, knob, q)
                        gates["accounting"] += 1
                        ids = [r[0] for r in merged["rows"]]
                        rec = recall_g1(ids, oracle["ties"], k)
                        row = {**base, "budget": knob, "ids": ids, "recall30_g1": rec["hits"], "k_eff": k,
                               "scored_total": merged["scored_total"], "shard_scored": merged["shard_scored"],
                               "index_scored": merged["index_scored"], "executor_scored": merged["executor_scored"],
                               "shard_server_ns": merged["shard_server_ns"], "shard_client_ns": merged["shard_client_ns"],
                               "client_elapsed_ns": merged["client_elapsed_ns"]}
                        write(logs["rows"], row)
                        if knob == exhaustive and arm == "ivfflat":
                            # Author decision of 7 December 2026: at probes = lists IVFFlat is exact in its own
                            # measure; its merged top 30 must lie in that measure's exact top-30 tie set. G1 recall
                            # stays recorded in the row above, not gated.
                            own, own_ties = ivf_own_top(conns, q)
                            if len(ids) != K or not set(ids) <= set(own_ties):
                                raise ValueError("IVFFlat at probes = lists differs from its own exact top 30")
                            gates["exhaustive_global"] += 1
                            gates["exhaustive_shard"] += len(conns)
                        elif knob == exhaustive:
                            if rec["hits"] != k:
                                raise ValueError("exhaustive merged result misses the global G1")
                            gates["exhaustive_global"] += 1
                            for i, rows in enumerate(merged["shard_rows"]):
                                local = oracle["shards"][i]
                                got = [r[0] for r in rows]
                                if len(got) != len(local["gold"]) or not set(got) <= set(local["ties"]):
                                    raise ValueError(f"exhaustive shard {i} result differs from its local exact top")
                                gates["exhaustive_shard"] += 1
                del independent
            write(logs["runtime"], {"arm": arm, "batch": b, "wall_seconds": perf_counter() - started})
            log(json.dumps({"arm": arm, "batch": b, "live": len(live), "seconds": round(perf_counter() - started, 1)}),
                flush=True)
    finally:
        for f in logs.values():
            f.close()
        for db in conns + admin:
            db.close()
    if audit:
        (output / "empty_counts.json").write_text(json.dumps(list(counts.values())) + "\n")
    return gates
