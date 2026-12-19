"""Scale study for PostgreSQL: one arm, one window of batches, with save and resume.

The stream is insert-only in corpus order, so the live IDs after batch b are 1 to n(b). A window that starts after batch 0
needs the stopped data directory and state.json of the window before it. Exact answers come from one streaming pass over
the stored rows, checked against a full SQL scan on a few queries.
"""
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import struct
import sys
import threading
from time import perf_counter

import numpy as np

from native.dli.experiments.run_native300k import compact
from native.dli.experiments.task43_coordinator import coordinate
from native.dli.experiments.task43_dpg import global_oracle, oracles_agree
from native.dli.experiments.task43_g1 import recall_g1
from native.dli.experiments.task43_shard_query import audit_plan, prepare
from native.dli.experiments.temporal_quality import literal

ARMS = ("e1", "dli_best", "hnsw", "ivf5", "cli", "ccli")
METHOD = dict(e1="dli", dli_best="dli", hnsw="hnsw", ivf5="ivfflat", cli="cli", ccli="ccli")
INDEX = dict(e1="temporal_idx", dli_best="temporal_idx", hnsw="control_idx", ivf5="control_idx", cli="cli_idx", ccli="cli_idx")
EPS, K, DIM = 768 * 2.0 ** -24, 30, 768


def require(condition, label):
    if not condition:
        raise ValueError(label)


def count(stream, b):
    return stream["first"] + b * stream["step"]


def live_digest(n):
    h = sha256()
    for start in range(1, n + 1, 1 << 22):
        h.update(np.arange(start, min(n + 1, start + (1 << 22)), dtype="<u4").tobytes())
    return h.hexdigest()


ROW = np.dtype([("fields", ">i2"), ("id_len", ">i4"), ("id", ">i4"), ("vector_len", ">i4"), ("dim", ">i2"), ("unused", ">i2"),
                ("vector", ">f2", (DIM,)), ("r_len", ">i4"), ("r", ">i4"), ("rc_len", ">i4"), ("rc", ">i4")])


def copy_range(db, vectors, low, high):
    """COPY the rows with IDs low to high - 1."""
    with db.cursor().copy("COPY live (id, embedding, payload_r, payload_rc) FROM STDIN (FORMAT binary)") as out:
        out.write(b"PGCOPY\n\xff\r\n\0" + struct.pack(">ii", 0, 0))
        for start in range(low, high, 5000):
            values = np.asarray(vectors[start - 1:min(high, start + 5000) - 1])
            require(np.isfinite(values).all() and np.any(values != 0, axis=1).all(), "corpus rows must be finite and nonzero")
            rows = np.zeros(len(values), dtype=ROW)
            rows["fields"], rows["id_len"], rows["r_len"], rows["rc_len"] = 4, 4, 4, 4
            rows["id"], rows["vector_len"], rows["dim"], rows["vector"] = np.arange(start, start + len(values)), 4 + 2 * DIM, DIM, values
            out.write(rows.tobytes())
        out.write(struct.pack(">h", -1))


def parallel_copy(connect, vectors, low, high, workers):
    """Each connection loads one contiguous part in transactions of 5,000 rows."""
    errors = []
    bounds = np.linspace(low, high, workers + 1).astype(int)

    def work(a, b):
        try:
            with connect() as db:
                for start in range(a, b, 5000):
                    copy_range(db, vectors, start, min(b, start + 5000))
        except Exception as error:  # noqa: BLE001 - reported by the parent
            errors.append(repr(error))
    threads = [threading.Thread(target=work, args=(int(a), int(b))) for a, b in zip(bounds, bounds[1:]) if a < b]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    require(not errors, "parallel insert: " + "; ".join(errors[:3]))


def heap_rows(db):
    """(IDs, tuple addresses) of all live rows, sorted by ID. An address is block * 65536 + offset."""
    with db.cursor().copy("COPY (SELECT id, ctid FROM live) TO STDOUT (FORMAT binary)") as source:
        data = b"".join(bytes(part) for part in source)
    require(data[:11] == b"PGCOPY\n\xff\r\n\0" and data[-2:] == b"\xff\xff", "COPY frame")
    rows = np.frombuffer(data[19:-2], dtype=[("fields", ">i2"), ("id_len", ">i4"), ("id", ">i4"), ("tid_len", ">i4"),
                                           ("block", ">u4"), ("offset", ">u2")])
    require(np.all(rows["fields"] == 2) and np.all(rows["id_len"] == 4) and np.all(rows["tid_len"] == 6), "COPY row")
    order = np.argsort(rows["id"], kind="stable")
    return rows["id"][order].astype(np.int64), (rows["block"][order].astype(np.int64) << 16) | rows["offset"][order]


class Gold:
    """Exact top 30 and tie sets over growing prefixes, in PostgreSQL's representation (stored Float16 rows, cosine)."""
    POOL = 2048

    def __init__(self, vectors, queries):
        self.vectors, self.done = vectors, 0
        q = np.asarray(queries, np.float32).astype(np.float16).astype(np.float64)
        self.q = q / np.linalg.norm(q, axis=1)[:, None]
        self.ids = np.zeros((len(q), 0), np.int64)
        self.score = np.zeros((len(q), 0), np.float32)

    def advance(self, n):
        q = self.q.astype(np.float32)
        while self.done < n:
            stop = min(n, self.done + 100_000)
            x = np.asarray(self.vectors[self.done:stop], np.float32)
            s = (q @ x.T) / np.linalg.norm(x, axis=1)
            keep = min(self.POOL, s.shape[1])
            top = np.argpartition(-s, keep - 1, axis=1)[:, :keep]
            ids = np.concatenate([self.ids, top + self.done + 1], axis=1)
            score = np.concatenate([self.score, np.take_along_axis(s, top, 1)], axis=1)
            if score.shape[1] > self.POOL:
                best = np.argpartition(-score, self.POOL - 1, axis=1)[:, :self.POOL]
                ids, score = np.take_along_axis(ids, best, 1), np.take_along_axis(score, best, 1)
            self.ids, self.score, self.done = ids, score, stop
        out = []
        for i in range(len(q)):
            order = np.sort(self.ids[i])
            x = np.asarray(self.vectors[order - 1], np.float64)
            d = 1.0 - (x @ self.q[i]) / np.linalg.norm(x, axis=1)
            rank = np.lexsort((order, d))[:K]
            bound = d[rank[-1]] + EPS
            # every row outside the pool must be clearly farther than the tie bound
            require(n <= self.POOL or 1.0 - float(self.score[i].min()) > bound + 1e-5, "gold pool too small")
            out.append((order[rank].tolist(), order[d <= bound].tolist()))
        return out


class Arm:
    def __init__(self, cfg, vectors, connect, log):
        self.cfg, self.vectors, self.connect, self.log = cfg, vectors, connect, log
        self.arm, self.iteration = cfg["arm"], 0
        self.db = connect()

    def create(self):
        db, arm = self.db, self.arm
        for extension in ("vector", "lmi VERSION '0.4'", "cli") if arm in ("cli", "ccli") else ("vector", "lmi", "dli"):
            db.execute("CREATE EXTENSION " + extension)
        db.execute(f"CREATE TABLE live(id int PRIMARY KEY, embedding halfvec({DIM}) NOT NULL, payload_r int NOT NULL,"
                   " payload_rc int NOT NULL) WITH (autovacuum_enabled=off)")
        if arm in ("e1", "dli_best"):
            db.execute("CREATE INDEX temporal_idx ON live USING dli(embedding dli_research.dli_halfvec_cosine_ops) WITH (temporal=true,"
                       "recycle_postings=true,recycle_drained_buffer=true,recycle_buffer_anchors=true,recycle_metadata=true"
                       + (",track_live=true)" if arm == "dli_best" else ")"))

    def session(self):
        """Settings that every evaluation and maintenance connection needs."""
        self.db.execute("SET jit=off")
        self.db.execute("SET max_parallel_workers_per_gather=0")
        if self.arm in ("e1", "dli_best"):
            self.db.execute("SET dli.temporal_consolidate=" + ("on" if self.arm == "dli_best" else "off"))

    def build_settings(self):
        self.db.execute("SELECT set_config('maintenance_work_mem',%s,false),set_config('max_parallel_maintenance_workers',%s,false)",
                        (self.cfg["build_memory"], str(self.cfg["workers"] - 1)))

    def ingest(self, b, low, high):
        arm, info, mark = self.arm, {}, perf_counter()

        def lap(name):
            nonlocal mark
            info[name] = round(perf_counter() - mark, 3)
            mark = perf_counter()
        if arm in ("e1", "dli_best"):
            self.db.execute("SET dli.temporal_allocation=mdn_code")
            start, events = low, []
            while start < high:
                s = self.db.execute("SELECT dli_research.temporal_status('temporal_idx')").fetchone()[0]
                require(s["buffer_capacity"] == self.cfg["buffer"], "the build has another buffer size")
                stop = min(high, start + s["buffer_capacity"] - s["buffer_entries"])
                require(stop > start, "full buffer without publication")
                copy_range(self.db, self.vectors, start, stop)
                full = stop - start == s["buffer_capacity"] - s["buffer_entries"]
                start = stop
                if full:
                    self.iteration += 1
                    e = compact(self.db, StringIO(), self.iteration, False, self.cfg["threads"], export_mode="sample")
                    require(e["published"], "full buffer did not publish")
                    self.log("events", dict(batch=b, start=start, **e))
                    events.append({k: e[k] for k in ("generation", "target_level", "buckets", "entries", "assigned", "maintenance_ms",
                                                     "index_bytes", "model_sha256", "model_reused")})
            if arm == "dli_best":
                self.db.execute("SET dli.temporal_allocation=proportional")
            slow = sorted(events, key=lambda e: -e["maintenance_ms"])[:3]
            info.update(publications=len(events), slowest=slow, models_sha256=sha256(
                "".join(e["model_sha256"] for e in events).encode()).hexdigest())
            lap("ingest_s")
        elif arm == "hnsw":
            parallel_copy(self.connect, self.vectors, low, high, self.cfg["workers"])
            lap("insert_s")
            if b == 0:
                self.build_settings()
                self.db.execute("CREATE INDEX control_idx ON live USING hnsw(embedding halfvec_cosine_ops)")
                lap("build_s")
        elif arm == "ivf5":
            # Rows of batches without an evaluation wait in the table. The index is rebuilt before every evaluation.
            if b:
                self.db.execute("DROP INDEX IF EXISTS control_idx")
            parallel_copy(self.connect, self.vectors, low, high, self.cfg["workers"])
            lap("insert_s")
            if b in self.cfg["eval"]:
                self.build_settings()
                self.db.execute(f"CREATE INDEX control_idx ON live USING ivfflat(embedding halfvec_cosine_ops) WITH (lists={self.cfg['lists']})")
                lap("build_s")
        else:
            self.cli(b, low, high, info, lap)
        return info

    def members(self):
        """(state, bucket of every ID) from the streamed export, joined to the table by tuple address."""
        ids, tids = heap_rows(self.db)
        frames = self.db.execute("SELECT * FROM cli_research.maintenance_stream('cli_idx'::regclass)", binary=True).fetchall()
        state = json.loads(bytes(frames[0][0]))
        m = np.frombuffer(b"".join(bytes(f[0]) for f in frames[1:]), dtype=[("block", ">u4"), ("offset", ">u2"), ("bucket", ">i8")])
        require(state.pop("members") == len(m) == len(ids) and not state["invisible"], "CLI membership differs from the table")
        key = (m["block"].astype(np.int64) << 16) | m["offset"]
        left, right = np.argsort(key), np.argsort(tids)
        require(np.array_equal(key[left], tids[right]), "CLI postings differ from the table")
        bucket = np.empty(len(ids), np.int64)
        bucket[right] = m["bucket"][left]
        state["model"] = bytes.fromhex(state["model"])
        return state, ids, bucket

    def cli(self, b, low, high, info, lap):
        from native.cli.trainer import RowsOnDemand, Settings, build, maintain
        parallel_copy(self.connect, self.vectors, low, high, self.cfg["workers"])
        lap("insert_s")
        rows, n = RowsOnDemand(self.vectors, high - 1), high - 1
        if b == 0:
            seal = self.db.execute("SELECT cli_research.heap_digest('live','embedding')").fetchone()[0]
            model, trace = build(np.arange(1, n + 1, dtype=np.uint64), rows, self.cfg["bucket_max"], Settings(), centroid=self.arm == "ccli")
            lap("train_s")
            with self.db.transaction():
                for name, value in (("build_model", model.hex()), ("build_heap_digest", seal),
                                    ("build_entropy", str(trace["initial_entropy"] or 0)),
                                    ("build_bucket_max", str(self.cfg["bucket_max"])), ("build_imbalance", "off")):
                    self.db.execute("SELECT set_config(%s,%s,true)", ("cli." + name, value))
                self.db.execute("CREATE INDEX cli_idx ON live USING cli (embedding cli_research.halfvec_cosine_ops)")
            lap("build_s")
            info.update(path="build", buckets=len(trace["bucket_ids"]), model_bytes=len(model), model_sha256=sha256(model).hexdigest())
            return
        state, ids, bucket = self.members()
        state["batch"] = b
        lap("export_s")
        model, trace = maintain(ids.astype(np.uint64), rows, bucket, np.arange(low, high, dtype=np.uint64), state["model"], state, Settings())
        lap("train_s")
        info.update(path=trace["path"], buckets=len(trace["bucket_ids"]), affected=len(trace["affected"]), model_bytes=len(model),
                    model_sha256=sha256(model).hexdigest())
        if trace["path"] not in ("noop", "idle_empty"):
            status = self.db.execute("SELECT cli_research.maintenance_publish('cli_idx'::regclass,%s,%s,%s::bigint[],%s::bigint[],%s,true)",
                                     (state["digest"], model, trace["bucket_ids"], trace["affected"], trace["recluster"])).fetchone()[0]
            require(status == "published", "CLI maintenance: " + status)
            lap("publish_s")

    def check(self, n, full):
        ids, _ = heap_rows(self.db)
        require(len(ids) == n and np.array_equal(ids, np.arange(1, n + 1)), "table rows differ from the stream")
        if not full:
            return
        if self.arm in ("e1", "dli_best"):
            c = self.db.execute("SELECT dli_research.temporal_bucket_census('temporal_idx')").fetchone()[0]
            require(c["buffer_live"] + sum(x["live"] for level in c["levels"] for x in level["buckets"]) == n, "index postings")
        elif self.arm in ("cli", "ccli"):
            self.members()


def load_gold(cfg, name, b):
    """Exact answers computed once by tools/pg_a13_gold.py, checked against the hashes in the configuration."""
    path = Path(cfg["gold_dir"]) / f"gold-{name}-b{b:02}.json"
    data = path.read_bytes()
    require(sha256(data).hexdigest() == cfg["gold_sha256"][path.name], "exact answers differ from their hash")
    gold = json.loads(data)
    require(gold["batch"] == b and gold["live"] == count(cfg["stream"], b) and len(gold["answers"]) >= len_queries(cfg, name),
            "exact answers belong to another batch")
    return [tuple(x) for x in gold["answers"]]


def len_queries(cfg, name):
    return cfg["pilot"]["queries"] if name == "val" and "pilot" in cfg else cfg["queries"]


def pilot_grid(arm, b, queries, gold, write):
    """The approved rule (protocol section 5): from the smallest grid point upwards on validation queries, stop three
    points after the first one whose mean recall is at least 0.90. Applied by the driver; nobody chooses the grid."""
    rule, grid, method = arm.cfg["pilot"], arm.cfg["grid"], METHOD[arm.arm]
    prepare(arm.db)
    reached = None
    for i, knob in enumerate(grid):
        hits = []
        for q, vector in enumerate(queries):
            r = coordinate([arm.db], method, knob, literal(vector))
            hits.append(recall_g1([x[0] for x in r["rows"]], gold[q][1], K)["hits"])
        mean = sum(hits) / (K * len(hits))
        write("pilot", dict(arm=arm.arm, batch=b, budget=knob, mean_recall=mean, queries=len(hits)))
        if reached is None and mean >= rule["target"]:
            reached = i
        if reached is not None and i >= reached + rule["after"]:
            return grid[:i + 1]
    return grid


def evaluate(arm, b, n, queries, gold, write, grid=None):
    db, cfg = arm.db, arm.cfg
    method, grid = METHOD[arm.arm], grid or cfg["grid"]
    prepare(db)
    counts = dict(rows=0, sql_checks=0, plans=0, full=0)
    for q, vector in enumerate(queries):
        text, (top, ties) = literal(vector), gold[q]
        if q < cfg["sql_checks"]:
            require(oracles_agree(global_oracle([db], text, EPS), (top, ties)), "stored-row gold differs from SQL")
            counts["sql_checks"] += 1
        for knob in grid:
            if q == 0:
                audit_plan(db, method, knob, INDEX[arm.arm], text)
                counts["plans"] += 1
            coordinate([db], method, knob, text)
            r = coordinate([db], method, knob, text)
            ids = [x[0] for x in r["rows"]]
            write("rows", dict(arm=arm.arm, batch=b, query=q, budget=knob, ids=ids, recall30_g1=recall_g1(ids, ties, K)["hits"],
                               k_eff=K, scored_total=r["scored_total"], index_scored=r["index_scored"],
                               executor_scored=r["executor_scored"], shard_server_ns=r["shard_server_ns"]))
            counts["rows"] += 1
        if q < cfg["full_checks"] and arm.arm != "hnsw":  # a real full search, as in A13.16
            r = coordinate([db], method, cfg["lists"] if arm.arm == "ivf5" else 2 * n, text)
            ids = [x[0] for x in r["rows"]]
            require(r["index_scored"] == [n], "full search missed postings")
            # pgvector's IVFFlat ranks normalized, rounded copies, so it can swap near ties
            require(len(set(ids) & set(ties)) >= (K - 1 if arm.arm == "ivf5" else K), "full search missed a neighbour")
            counts["full"] += 1
        write("gold", dict(batch=b, query=q, top=top, ties=ties)) if b == cfg["eval"][0] or q < cfg["sql_checks"] else None
    return counts


def probe(arm, queries):
    """Answers and work of ten queries. A resumed window must reproduce what the previous window saw before its stop."""
    if not arm.db.execute("SELECT to_regclass(%s) IS NOT NULL", (INDEX[arm.arm],)).fetchone()[0]:
        return None  # IVF has no index between evaluated batches
    prepare(arm.db)
    grid = arm.cfg["grid"]
    replies = [coordinate([arm.db], METHOD[arm.arm], grid[len(grid) // 2], literal(q)) for q in queries[:10]]
    return [[[int(x[0]) for x in r["rows"]], r["scored_total"]] for r in replies]


def backend_peak(db):
    pid = db.execute("SELECT pg_backend_pid()").fetchone()[0]
    try:
        return int(next(x for x in open(f"/proc/{pid}/status") if x.startswith("VmHWM")).split()[1]) * 1024
    except (OSError, StopIteration):
        return None


def check_plan(cfg, plan):
    """The stream must be the shared plan's: same live count and live-set hash at every batch of this window."""
    for b in range(cfg["low"], cfg["high"]):
        n, want = count(cfg["stream"], b), plan["batches"][b]
        require(want["live_count"] == n and want["live_sha256"] == live_digest(n), f"batch {b} differs from the plan")


def run(cfg, vectors, queries, connect, out, state=None, pilot_queries=None):
    """Batches cfg['low'] to cfg['high'] - 1. Returns the state that the next window must receive."""
    require(cfg["arm"] in ARMS and len(vectors) >= count(cfg["stream"], cfg["high"] - 1), "window")
    logs = {name: (out / (name + ".jsonl")).open("x") for name in ("batches", "rows", "gold", "events", "pilot")}

    def write(name, row):
        logs[name].write(json.dumps(row) + "\n")
        logs[name].flush()
    arm = Arm(cfg, vectors, connect, write)
    if "gold_dir" not in cfg:
        gold, pilot_gold = Gold(vectors, queries), Gold(vectors, pilot_queries) if "pilot" in cfg else None
    if cfg["low"] == 0:
        require(state is None, "unexpected state")
        arm.create()
    else:
        n = count(cfg["stream"], cfg["low"] - 1)
        require(state["arm"] == cfg["arm"] and state["next"] == cfg["low"] and state["live"] == n and state["stream"] == cfg["stream"]
                and state["live_sha256"] == live_digest(n), "state belongs to another window")
        arm.iteration = state["iteration"]
    arm.session()
    if cfg["low"]:
        arm.check(n, True)
        if cfg["arm"] == "dli_best":
            arm.db.execute("SET dli.temporal_allocation=proportional")
        require(probe(arm, queries) == state["probe"], "the resumed index answers differently")
    for b in range(cfg["low"], cfg["high"]):
        started = perf_counter()
        n = count(cfg["stream"], b)
        info = arm.ingest(b, 1 if b == 0 else count(cfg["stream"], b - 1) + 1, n + 1)
        update = perf_counter() - started
        arm.db.execute("ANALYZE live")
        arm.check(n, b in cfg["eval"] or b == cfg["high"] - 1)
        checked = perf_counter()
        index = INDEX[cfg["arm"]]
        size = arm.db.execute("SELECT coalesce(pg_relation_size(to_regclass(%s)),0),pg_total_relation_size('live')", (index,)).fetchone()
        row = dict(arm=cfg["arm"], batch=b, live=n, live_sha256=live_digest(n), update_s=update, check_s=checked - started - update,
                   index_bytes=size[0], total_bytes=size[1], backend_peak_bytes=backend_peak(arm.db), **info)
        if b in cfg["eval"]:
            t = perf_counter()
            if "gold_dir" in cfg:
                answers = load_gold(cfg, cfg["set"], b)
                pilot_answers = load_gold(cfg, "val", b) if "pilot" in cfg else None
            else:
                answers = gold.advance(n)
                pilot_answers = pilot_gold.advance(n) if "pilot" in cfg else None
            row["gold_s"], t = perf_counter() - t, perf_counter()
            grid = pilot_grid(arm, b, pilot_queries, pilot_answers, write) if "pilot" in cfg else None
            row["grid"] = grid or cfg["grid"]
            row["checks"] = evaluate(arm, b, n, queries, answers, write, grid)
            row["evaluate_s"] = perf_counter() - t
        write("batches", row)
        print(json.dumps({k: row[k] for k in ("batch", "live", "update_s", "check_s")} | {"evaluate_s": row.get("evaluate_s")}), flush=True)
    last = probe(arm, queries)
    arm.db.execute("CHECKPOINT")
    arm.db.close()
    for f in logs.values():
        f.close()
    return dict(arm=cfg["arm"], next=cfg["high"], live=n, live_sha256=live_digest(n), iteration=arm.iteration, stream=cfg["stream"], probe=last)


def main(config, corpus, queries, socket, out, state_in, state_out):
    import psycopg
    cfg, out = json.loads(Path(config).read_text()), Path(out)
    if "plan" in cfg:
        check_plan(cfg, json.loads(Path(cfg["plan"]).read_text()))
    vectors = np.memmap(corpus, dtype="<f2", mode="r").reshape(-1, DIM)
    panel = np.fromfile(queries, "<f4").reshape(-1, DIM)[:cfg["queries"]]
    pilot = (np.fromfile(cfg["pilot"]["file"], "<f4").reshape(-1, DIM)[:cfg["pilot"]["queries"]] if "pilot" in cfg else None)
    with psycopg.connect(host=socket, user="task43", dbname="postgres", autocommit=True) as db:
        if cfg["low"] == 0:
            db.execute("CREATE DATABASE a13")

    def connect():
        db = psycopg.connect(host=socket, user="task43", dbname="a13", autocommit=True, prepare_threshold=None)
        if cfg["arm"] in ("cli", "ccli"):
            db.execute("LOAD 'vector'")
            db.execute("SET cli.cache_model=on")
        return db
    if cfg["arm"] in ("cli", "ccli"):
        from native.cli.trainer import configure_runtime
        configure_runtime(cfg["threads"])
    state = json.loads(Path(state_in).read_text()) if cfg["low"] else None
    Path(state_out).write_text(json.dumps(run(cfg, vectors, panel, connect, out, state, pilot)) + "\n")
    (out / "driver_complete.json").write_text(json.dumps(dict(complete=True)))


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except Exception as error:
        (Path(sys.argv[5]) / "FAILED.json").write_text(json.dumps({"error": repr(error)}))
        raise
