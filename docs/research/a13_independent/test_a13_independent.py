"""Known-answer tests of the independent A13 analyzer on synthetic run directories (no real data)."""
import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

import a13_independent as A

KNOBS = [1000, 2000, 4000]
N = 40


# The last knob covers every live point here. A1316 below plants a larger stream.
PLAN = {"batches": [{"index": b, "live_count": 100 * (b + 1), "live_sha256": f"sha{b}"} for b in range(21)]}


def write_run(archive, arm, batches, hits, work, lat=None, policy=None, extra=None, dirname="run", ledger=range(21),
              resume_after=None, bad_ledger=(), timed_only=None):
    """hits/work: per knob, one value for every query; lat: per knob latency ns for every query."""
    policy = policy or A.POLICY[A.ALIASES.get(arm, arm)]
    run = archive / dirname
    run.mkdir(parents=True, exist_ok=True)
    (run / "batches.jsonl").write_text("".join(json.dumps(
        {"batch": b, "live": PLAN["batches"][b]["live_count"] + (1 if b in bad_ledger else 0),
         "live_sha256": PLAN["batches"][b]["live_sha256"]}) + "\n" for b in ledger))
    if resume_after is not None:
        (archive / "job.log").write_text(f"... RESUME_OK after_batch={resume_after} digest ok\n")
    for b in batches:
        d = run / f"batch_{b:02d}"
        d.mkdir(parents=True, exist_ok=True)
        rows, timed = [], []
        for i, kn in enumerate(KNOBS):
            for q in range(N):
                rows.append({"set": "test", "query": q, "policy": policy, "budget": kn, "recall30_g1": hits[i],
                             "scored_total": work[i]})
                if timed_only is None or i in timed_only:
                    timed.append({"set": "test", "query": q, "policy": policy, "budget": kn, "recall30_g1": hits[i],
                                  "elapsed_ns": (lat[i] if lat else 1000) + q})
        if arm == "HNSW":
            rows += [{"set": "test", "query": q, "policy": "hnsw_exact", "budget": 0, "recall30_g1": 30,
                      "scored_total": 0} for q in range(N)]
        rows += extra or []
        (d / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        (d / "timed_rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in timed))
    lines = []
    for f in sorted(archive.rglob("*.jsonl")):
        lines.append(hashlib.sha256(f.read_bytes()).hexdigest() + "  ./" + str(f.relative_to(archive)))
    (archive / "SHA256SUMS").write_text("\n".join(lines) + "\n")
    return str(run)


class Estimator(unittest.TestCase):
    def test_c1_boundary_interpolation_upper(self):
        self.assertEqual(A.w090(np.array([26000, 27000]), np.array([100.0, 200.0]), 1000, 30), (200.0, 1, False))
        W, i, up = A.w090(np.array([24000, 28000]), np.array([100.0, 200.0]), 1000, 30)
        self.assertAlmostEqual(W, 175.0)
        self.assertEqual(A.w090(np.array([27000]), np.array([50.0]), 1000, 30), (50.0, 0, True))
        self.assertEqual(A.w090(np.array([100]), np.array([50.0]), 1000, 30), (None, None, False))

    def test_percentile_order_statistic(self):
        self.assertEqual(A.percentile(range(1000), 0.5), 500.0)  # s[500], not the mean of s[499] and s[500]
        self.assertEqual(A.percentile([3, 1, 2, 4], 0.5), 3.0)

    def test_bound_rule(self):
        self.assertEqual(A.bound_rule("better", [5], []), "better")
        self.assertEqual(A.bound_rule("worse", [5], []), "not decidable (upper bound)")
        self.assertEqual(A.bound_rule("worse", [], [5]), "worse")
        self.assertEqual(A.bound_rule("not supported", [], [5]), "not supported")
        self.assertEqual(A.bound_rule("supported", [5], [5]), "not decidable (upper bound)")


class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def arm(self, name, hits, work, lat=None, batches=A.EVALUATED, **kw):
        return {"arm": name, "path": write_run(self.root / name.replace("/", "_"), name, batches, hits, work, lat,
                                               **kw), "batches": "0:21", "cpu": "x", "admission": A.ADMISSION}

    def analyze(self, runs, resamples=50):
        return A.analyze({"runs": runs}, self.root, resamples, plan=PLAN)

    def test_families_with_planted_values(self):
        # Every arm crosses 0.90 between knob 0 (hits 24/30) and knob 1 (hits 28/30): fraction 0.75.
        h = [24, 28, 30]
        runs = [self.arm("DLI-best", h, [100, 200, 400], [10_000, 20_000, 40_000]),
                self.arm("E1", h, [200, 400, 800]),
                self.arm("HNSW", h, [100, 200, 400], [10_000, 20_000, 40_000]),
                self.arm("IVF5", h, [400, 800, 1600], [1_000, 2_000, 4_000]),
                self.arm("CLI", h, [100, 200, 400]),
                self.arm("C-CLI", h, [50, 100, 200])]
        out = self.analyze(runs)
        per = out["per_arm"]["DLI-best"]["5"]
        self.assertAlmostEqual(per["W"], 175.0)
        self.assertEqual(per["grid_point"], 2000)
        self.assertEqual(per["L_ns"], 20_000 + N // 2)
        rows = {(r["X"], r["Y"], r["metric"]): r for r in out["comparisons"]}
        a = rows[("DLI-best", "E1", "work")]
        self.assertAlmostEqual(a["R"], 0.5)
        self.assertEqual(a["decision"], "supported")
        self.assertEqual(a["batches"], [5, 10, 15, 20])
        self.assertEqual(rows[("DLI-best", "HNSW", "work")]["decision"], "equivalent")
        self.assertEqual(rows[("DLI-best", "HNSW", "latency")]["decision"], "equivalent")
        self.assertEqual(rows[("DLI-best", "IVF5", "work")]["decision"], "better")
        self.assertEqual(rows[("DLI-best", "IVF5", "latency")]["decision"], "worse")
        self.assertEqual(rows[("CLI", "E1", "work")]["decision"], "better")
        self.assertEqual(rows[("C-CLI", "CLI", "work")]["decision"], "exploratory (no decision)")
        self.assertAlmostEqual(rows[("C-CLI", "CLI", "work")]["R"], 0.5)
        self.assertTrue(all(g["pass"] for g in out["gates"].values()), out["gates"])

    def test_upper_bound_attainment_and_missing_arm(self):
        runs = [self.arm("DLI-best", [28, 29, 30], [100, 200, 400]),  # first-point crossing: upper bound on X
                self.arm("E1", [24, 28, 30], [200, 400, 800])]
        out = self.analyze(runs, 20)
        rows = {(r["X"], r["Y"], r["metric"]): r for r in out["comparisons"]}
        a = rows[("DLI-best", "E1", "work")]
        self.assertEqual(a["upper_bound_x"], [5, 10, 15, 20])
        self.assertEqual(a["decision"], "supported")  # survives an upper bound on DLI-best
        self.assertEqual(rows[("DLI-best", "HNSW", "work")]["decision"], "not run")

    def test_parts_partition_resume_and_ledger(self):
        h, w = [24, 28, 30], [100, 200, 400]
        a = {"arm": "E1", "path": write_run(self.root / "w1", "E1", [0, 5, 10], h, w, ledger=range(0, 12)),
             "batches": "0:12", "admission": A.ADMISSION}
        b = {"arm": "E1", "path": write_run(self.root / "w2", "E1", [15, 20], h, w, ledger=range(12, 21),
                                            resume_after=11), "batches": "12:21", "admission": A.ADMISSION}
        data, source, _, gates = A.load_parts("E1", [a, b], self.root, PLAN)
        self.assertEqual(sorted(data), [0, 5, 10, 15, 20])
        self.assertEqual([g["ledger"] for g in gates], [[], []])
        self.assertEqual(gates[1]["resume"], "job.log")
        for bad in ([a, {**b, "batches": "13:21"}], [a, {**b, "batches": "11:21"}], [a]):  # gap, overlap, short
            with self.assertRaises(ValueError):
                A.load_parts("E1", bad, self.root, PLAN)
        c = {"arm": "E1", "path": write_run(self.root / "w3", "E1", [15, 20], h, w, ledger=range(12, 21),
                                            bad_ledger=[14]), "batches": "12:21", "admission": A.ADMISSION}
        _, _, _, gates = A.load_parts("E1", [a, c], self.root, PLAN)
        self.assertEqual((gates[1]["ledger"], gates[1]["resume"]), ([14], None))  # both gates trip
        with self.assertRaises(ValueError):
            A.load_parts("E1", [a, {**b, "admission": "no"}], self.root, PLAN)

    def test_checksum_mismatch(self):
        run = write_run(self.root / "x", "E1", [0, 5, 10, 15, 20], [24, 28, 30], [1, 2, 3])
        f = Path(run) / "batch_05" / "rows.jsonl"
        f.write_text(f.read_text().replace('"query": 0,', '"query": 0 ,', 1))
        with self.assertRaises(ValueError):
            A.load_parts("E1", [{"path": run, "batches": "0:21", "admission": A.ADMISSION}], self.root, PLAN)

    def test_gates(self):
        bad_known = self.arm("E1", [24, 28, 29], [100, 200, 400])  # exhaustive point below 0.999
        drop = self.arm("DLI-best", [24, 28, 30], [100, 300, 200])  # non-monotone work
        ctrl = [{"set": "test", "query": q, "policy": "proportional", "budget": kn, "recall30_g1": 30,
                 "scored_total": 7} for kn in KNOBS for q in range(N)]
        native = {"arm": "DLI-best", "path": write_run(self.root / "nat", "DLI-best", A.EVALUATED, [24, 28, 30],
                                                       [100, 200, 400], extra=ctrl), "batches": "0:21",
                  "admission": A.ADMISSION}
        widen = self.arm("IVF5", [24, 28, 30], [100, 300, 290])  # 2000 -> 4000 = min(2n, B), drop 10 < 30
        for entry, gate in ((bad_known, "known_answer"), (drop, "monotone"), (native, "native_control")):
            data, _, policy, _ = A.load_parts(entry["arm"], [entry], self.root, PLAN)
            _, g = A.observe(entry["arm"], data, policy)
            self.assertFalse(g["pass"], gate)
            self.assertGreater(g["counts"][gate], 0, gate)
        data, _, policy, _ = A.load_parts("IVF5", [widen], self.root, PLAN)
        _, g = A.observe("IVF5", data, policy)
        self.assertTrue(g["pass"], g)
        self.assertEqual(g["counts"]["widening_restarts"], 5)


class Additions2026_12_11(unittest.TestCase):
    """E-9 (CLI timed only at W@0.90) and admission from PBS_MANIFEST.json, with planted answers."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_cli_timed_only_at_w090(self):
        # hits 24, 28, 30 of 30: C1 is first met at knob index 1; timed rows exist only there, latency 5000 + q.
        for arm in ("CLI", "C-CLI"):
            e = {"arm": arm, "path": write_run(self.root / arm, arm, A.EVALUATED, [24, 28, 30], [100, 200, 400],
                                               lat=[0, 5000, 0], timed_only=[1]),
                 "batches": "0:21", "admission": A.ADMISSION}
            data, _, policy, _ = A.load_parts(arm, [e], self.root, PLAN)
            out, g = A.observe(arm, data, policy)
            self.assertTrue(g["pass"], g)
            self.assertEqual(out[5]["idx"], 1)
            self.assertEqual(out[5]["L"], 5000 + N // 2)   # order statistic s[floor(0.5 n)]
        # Timed at the wrong budget only: the gate fails.
        e = {"arm": "CLI", "path": write_run(self.root / "wrong", "CLI", A.EVALUATED, [24, 28, 30], [100, 200, 400],
                                             timed_only=[2]), "batches": "0:21", "admission": A.ADMISSION}
        data, _, policy, _ = A.load_parts("CLI", [e], self.root, PLAN)
        _, g = A.observe("CLI", data, policy)
        self.assertFalse(g["pass"])
        self.assertGreater(g["counts"]["timed_equals_work"], 0)
        # Non-CLI arms still need timed rows at every budget.
        e = {"arm": "E1", "path": write_run(self.root / "e1", "E1", A.EVALUATED, [24, 28, 30], [100, 200, 400],
                                            timed_only=[1]), "batches": "0:21", "admission": A.ADMISSION}
        data, _, policy, _ = A.load_parts("E1", [e], self.root, PLAN)
        self.assertFalse(A.observe("E1", data, policy)[1]["pass"])

    def test_cli_all_budgets_timed_read_at_w090(self):
        # C-CLI window 1 timed every budget: the W@0.90 row is the one read.
        e = {"arm": "C-CLI", "path": write_run(self.root / "c", "C-CLI", A.EVALUATED, [24, 28, 30], [100, 200, 400],
                                               lat=[100, 7000, 9000]), "batches": "0:21", "admission": A.ADMISSION}
        data, _, policy, _ = A.load_parts("C-CLI", [e], self.root, PLAN)
        out, g = A.observe("C-CLI", data, policy)
        self.assertTrue(g["pass"], g)
        self.assertEqual(out[10]["L"], 7000 + N // 2)

    def test_manifest_admission_exclusion_replacement(self):
        runs = self.root / "a13" / "runs"
        for name in ("a13-window-E1-w0-5-11111111.pbs", "a13-window-E1-w5-21-22222222.pbs",
                     "a13-window-HNSW-w0-5-33333333.pbs", "a13-window-HNSW-w0-5-44444444.pbs",
                     "a13-window-CLI-w0-5-55555555.pbs", "a13-window-IVF5-w0-21-66666666.pbs"):
            (runs / name / "run").mkdir(parents=True)
        manifest = {"jobs": [
            {"job": "11111111.pbs", "kind": "A13 window 1 of E1", "outcome": "COMPLETED 2026-12-10 (exit 0, ...)"},
            {"job": "22222222.pbs", "kind": "A13 window 2 of E1", "outcome": "COMPLETED 2026-12-11 (exit 0)"},
            {"job": "33333333.pbs", "kind": "A13 window 1 of HNSW", "outcome": "DELETED 2026-12-10 ..."},
            {"job": "44444444.pbs", "kind": "A13 window 1 of HNSW, RERUN of 33333333", "outcome": "COMPLETED (exit 0)"},
            {"job": "55555555.pbs", "kind": "A13 window 1 of CLI", "outcome": "FAILED (exit 101)"},
            {"job": "66666666.pbs", "kind": "A13 window 1 of IVF/5", "status": "submitted"},
            {"job": "77777777.pbs", "kind": "A13 selection pilot of E1", "outcome": "COMPLETED (exit 0)"}]}
        path = self.root / "PBS_MANIFEST.json"
        path.write_text(json.dumps(manifest))
        got = A.inputs_from_manifest(path, runs)
        admitted = {(r["arm"], r["batches"], r["job"]) for r in got["runs"]}
        self.assertEqual(admitted, {("E1", "0:5", "11111111"), ("E1", "5:21", "22222222"),
                                    ("HNSW", "0:5", "44444444")})
        self.assertTrue(all(r["admission"] == A.MANIFEST_ADMISSION for r in got["runs"]))
        reasons = {r["job"]: r["reason"] for r in got["excluded"]}
        self.assertEqual(reasons["33333333"], "replaced by rerun 44444444")
        self.assertEqual(reasons["55555555"], "not admitted")
        self.assertEqual(reasons["66666666"], "not admitted")
        self.assertNotIn("77777777", reasons)   # not a window job



class A1316(unittest.TestCase):
    """E1 and DLI-best where the last budget is below the live count. One planted defect per condition."""
    LIVE, N = 10_000, 6

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.budget, A.FULL_BUDGET = A.FULL_BUDGET, 2 * self.LIVE
        self.addCleanup(lambda: setattr(A, "FULL_BUDGET", self.budget))
        self.addCleanup(self.tmp.cleanup)
        plan_dir = self.root / "plan"
        plan_dir.mkdir()
        gold = np.arange(self.N * 30, dtype="<u8")
        ties = gold.copy()
        ties[0] = 999_999  # query 0: one source-gold id lies outside its tie set
        offsets = np.arange(0, self.N * 30 + 1, 30, dtype="<u8")
        files = {}
        for name, data in (("gold", gold), ("tie", ties), ("off", offsets)):
            (plan_dir / name).write_bytes(data.tobytes())
            files[name] = hashlib.sha256(data.tobytes()).hexdigest()
        test = {"n": self.N, "gold": "gold", "tie": "tie", "tie_offsets": "off"}
        self.plan = {"files": files, "batches": [
            {"index": b, "live_count": self.LIVE, "live_sha256": f"sha{b}", "sets": {"test": test}} for b in range(21)]}

    def seal(self, archive):
        (archive / "SHA256SUMS").unlink(missing_ok=True)
        (archive / "SHA256SUMS").write_text("".join(
            f"{hashlib.sha256(f.read_bytes()).hexdigest()}  ./{f.relative_to(archive)}\n"
            for f in sorted(archive.rglob("*")) if f.is_file()))

    def rows(self, policy, cells, missed=0):
        return [{"set": "test", "query": q, "policy": policy, "budget": kn, "recall30_g1": hits, "scored_total": work,
                 "miss_bucket_unselected": 30 - hits - missed, "miss_plain_unselected": 0, "elapsed_ns": 5}
                for kn, hits, work in cells for q in range(self.N)]

    def put(self, path, rows):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))

    def build(self, arm="DLI-best", full_hits=30, full_work=None, replay_work=4000, topology=None, control=0, missed=0,
              parity_hits=30, binary="aa", check=True, sampled=5, cover=True):
        policy, live = A.POLICY[arm], self.LIVE
        shape = {"total_live": live, "members": [{"uuid": "u", "level": 1, "live": live, "bucket_sizes": [live]}]}
        grid = [(1000, 24, 1000), (2000, 28, 2000), (4000, 29, 4000)]
        w = self.root / f"a13-window-{arm}-w0-21"
        self.put(w / "run" / "batches.jsonl", [{"batch": b, "live": live, "live_sha256": f"sha{b}"} for b in range(21)])
        for b in A.EVALUATED:
            d = w / "run" / f"batch_{b:02d}"
            self.put(d / "rows.jsonl", self.rows(policy, grid, missed))
            self.put(d / "timed_rows.jsonl", self.rows(policy, grid))
            (d / "topology.json").write_text(json.dumps(shape))
        (w / "binary.sha256").write_text("aa  collection\n")
        self.seal(w)
        f = self.root / f"full-{arm}"
        replay = self.rows(policy, [(4000, 29, replay_work), (2 * live, full_hits, full_work or live)])
        for r in replay:  # the replayed rows equal the window's except for the time
            r["miss_bucket_unselected"] = 30 - r["recall30_g1"] - (missed if r["budget"] == 4000 else 0)
            r["elapsed_ns"] = 7
        self.put(f / "full" / "rows.jsonl", replay if cover else replay[:-1])
        (f / "full" / "topology.json").write_text(json.dumps(topology or shape))
        if arm == "DLI-best":
            self.put(f / "control" / "rows.jsonl", self.rows(policy, grid) + self.rows(
                "proportional", [(kn, h, s + control) for kn, h, s in grid]))
        self.seal(f)
        p = self.root / f"parity-{arm}"
        self.put(p / "run" / "batches.jsonl", [{"batch": 5, "live": 3000, "live_sha256": "x"}])
        self.put(p / "run" / "batch_05" / "rows.jsonl", self.rows(policy, [(4000, parity_hits, 3000)]))
        (p / "binary.sha256").write_text(binary + "  collection\n")
        self.seal(p)
        record = {"windows": [{"window": w.name, "checks": {"same binary": check}}],
                  "oracle": [{"batch": b, "identical": 5, "sampled": sampled} for b in ("batch_00", "batch_20")]}
        accept = self.root / f"accept-{arm}.json"
        accept.write_text(json.dumps(record))
        run = {"arm": arm, "path": str(w / "run"), "batches": "0:21", "admission": A.ADMISSION}
        entry = {"full": str(f), "parity": str(p), "accept": str(accept), "accept_sha256": A.sha256(accept)}
        return {"runs": [run], "a13_16": {arm: entry}}

    def gate(self, inputs, arm="DLI-best"):
        out = A.analyze(inputs, self.root, 5, plan=self.plan, plan_dir=self.root / "plan")
        return out["gates"][arm]

    def test_pass(self):
        for arm in ("E1", "DLI-best"):
            g = self.gate(self.build(arm), arm)
            self.assertTrue(g["pass"], g)
            self.assertEqual([x[0] for x in g["not_full_search"]], [0, 5, 10, 15, 20])
            self.assertEqual(g["a13_16"]["accepted_without_gate4"], [0, 5, 10, 15])
            self.assertEqual(g["a13_16"]["gate5_not_run"], [0, 5, 10, 15] if arm == "DLI-best" else None)
            self.assertEqual("control: native equals offline in every row" in g["a13_16"]["checks"], arm == "DLI-best")
            for d in (f"parity-{arm}", f"full-{arm}", f"a13-window-{arm}-w0-21"):
                shutil.rmtree(self.root / d)

    def test_each_condition(self):
        other = {"total_live": self.LIVE, "members": [{"uuid": "v", "level": 1, "live": self.LIVE, "bucket_sizes": [1]}]}
        cases = [(dict(full_hits=29), "full: recall at least 0.999", False),
                 (dict(full_work=9_999), "full: every query scored every live point", False),
                 (dict(cover=False), "full: every query scored every live point", False),
                 (dict(replay_work=3_999), "full: window rows reproduced", False),
                 (dict(topology=other), "full: topology equals the window", False),
                 (dict(control=1), "control: native equals offline in every row", False),
                 (dict(missed=1), "other: every lost neighbour explained", True),
                 (dict(parity_hits=29), "other: 1M parity run complete, recall 1.0", True),
                 (dict(binary="bb"), "other: parity run used the windows' binary", True),
                 (dict(check=False), "other: provenance checks in every window", True),
                 (dict(sampled=6), "other: stored vectors read back", True)]
        for change, name, point2 in cases:
            with self.subTest(name=name, **{k: str(v) for k, v in change.items()}):
                g = self.gate(self.build(**change))
                self.assertFalse(g["pass"])
                self.assertFalse(g["a13_16"]["checks"][name])
                self.assertEqual(g["a13_16"]["point2_pass"], point2)
                for d in ("parity-DLI-best", "full-DLI-best", "a13-window-DLI-best-w0-21"):
                    shutil.rmtree(self.root / d)

    def test_missing_evidence_and_altered_record(self):
        inputs = self.build()
        (self.root / "accept-DLI-best.json").write_text("{}")
        with self.assertRaises(ValueError):
            self.gate(inputs)
        del inputs["a13_16"]
        g = self.gate(inputs)
        self.assertFalse(g["pass"])
        self.assertEqual(g["a13_16"]["reason"], "no A13.16 evidence")

    def test_failed_arm_gets_no_decision(self):
        inputs = self.build(full_hits=29)
        inputs["runs"] += self.build("E1")["runs"]
        out = A.analyze(inputs, self.root, 5, plan=self.plan, plan_dir=self.root / "plan")
        row, = [r for r in out["comparisons"] if r["family"] == "A-100M"]
        self.assertEqual(row["decision"], "failed gate")

    def test_cli_keeps_its_gate(self):
        g = self.gate(self.build("E1"), "E1")
        self.assertTrue(g["pass"])
        data = {20: {"work": {"cli_budget": {4000: {q: {"recall30_g1": 29, "scored_total": 4000} for q in range(self.N)}}},
                     "timed": {}}}
        _, g = A.observe("CLI", data, "cli_budget", self.plan)
        self.assertEqual((g["counts"]["known_answer"], g["counts"]["not_full_search"]), (1, 0))

if __name__ == "__main__":
    unittest.main()
