"""D-PG coordinator pieces that run without PostgreSQL: shard views, oracles, launcher, config."""
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "native/dli/experiments"
sys.path.insert(0, str(EXP))

from native.dli.experiments.distributed_coordinator import membership_digest, shard_for  # noqa: E402
from native.dli.experiments.r3_validation import id_digest  # noqa: E402
from native.dli.experiments.task43_dpg import ShardView, numpy_oracle, oracles_agree  # noqa: E402
import task43_dpg_launch as launch  # noqa: E402


def batch(index, inserts, deletes, live, count):
    shards = []
    for s in range(count):
        n, d = membership_digest([i for i in live if shard_for(i, count) == s])
        shards.append({"shard": s, "count": n, "sha256_u64le": d})
    return {"batch": index, "insert_ids": inserts, "delete_ids": deletes, "shards": shards}


class ShardViewTests(unittest.TestCase):
    def test_slices_and_ledgers(self):
        live = set(range(1, 201))
        b0 = batch(0, list(range(1, 201)), [], live, 2)
        views = [ShardView(s, 2) for s in range(2)]
        for v in views:
            v.feed(b0)
        got = [v.advance() for v in views]
        self.assertEqual(sorted(got[0]["insert_ids"] + got[1]["insert_ids"]), list(range(1, 201)))
        for s, g in enumerate(got):
            self.assertTrue(all(shard_for(i, 2) == s for i in g["insert_ids"]))
            self.assertEqual(g["live_sha256_u32le"], id_digest(g["insert_ids"]))
        live2 = live - {5, 6, 7}
        b1 = batch(1, [], [5, 6, 7], live2, 2)
        for v in views:
            v.feed(b1)
        self.assertEqual(sum(v.advance()["live_count"] for v in views), 197)

    def test_ledger_mismatch_and_unfed_advance_fail(self):
        v = ShardView(shard_for(3, 2), 2)  # the shard that owns point 3: its ledger omits it
        with self.assertRaises(ValueError):
            v.advance()
        bad = batch(0, [1, 2, 3], [], {1, 2}, 2)
        with self.assertRaises(ValueError):
            v.feed(bad)


class OracleTests(unittest.TestCase):
    def test_numpy_oracle_and_agreement(self):
        rng = np.random.default_rng(1)
        vectors = rng.standard_normal((300, 768)).astype(np.float16)
        live = set(range(1, 301))
        q = rng.standard_normal(768).astype(np.float32)
        gold, ties = numpy_oracle(vectors, live, q)
        self.assertEqual(len(gold), 30)
        self.assertTrue(set(gold) <= set(ties))
        self.assertTrue(oracles_agree({"gold": gold, "ties": ties}, (gold, ties)))
        outsider = next(i for i in live if i not in ties)
        self.assertFalse(oracles_agree({"gold": gold[:-1] + [outsider], "ties": ties}, (gold, ties)))


class LaunchTests(unittest.TestCase):
    def test_plan_shards(self):
        text = "a.x\n" * 8 + "b.x\n" * 8
        shards = launch.plan_shards(text, 2, "26340000.pbs-m1", resolve={"a.x": "10.0.0.1", "b.x": "10.0.0.2"}.get)
        self.assertEqual([(s["host"], s["address"], s["rank"]) for s in shards],
                         [("a", "10.0.0.1", 0), ("b", "10.0.0.2", 8)])
        self.assertEqual(len({s["port"] for s in shards}), 1)
        with self.assertRaises(ValueError):
            launch.plan_shards(text, 2, "26340000", resolve=lambda h: "10.0.0.1")
        with self.assertRaises(ValueError):
            launch.plan_shards("a.x\n" * 16, 2, "26340000", resolve=lambda h: "10.0.0.1")

    def test_wait_ready_and_stop(self):
        class Proc:
            def __init__(self, rc=None):
                self.rc = rc

            def poll(self):
                return self.rc

            def wait(self, timeout):
                return 0

        shards = [{"host": "a"}, {"host": "b"}]
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            nodes = out / "nodes"
            nodes.mkdir()
            (nodes / "a.ready").touch()
            with self.assertRaises(TimeoutError):
                launch.wait_ready(nodes, shards, [Proc(), Proc()], timeout=0.2, poll=0.05)
            with self.assertRaises(RuntimeError):
                launch.wait_ready(nodes, shards, [Proc(), Proc(1)], timeout=1, poll=0.05)
            (nodes / "b.failed").touch()
            with self.assertRaises(RuntimeError):
                launch.wait_ready(nodes, shards, [Proc(), Proc()], timeout=1, poll=0.05)
            (nodes / "b.failed").unlink()
            (nodes / "b.ready").touch()
            launch.wait_ready(nodes, shards, [Proc(), Proc()], timeout=1, poll=0.05)
            self.assertFalse(launch.stop_all(out, nodes, shards, [Proc(), Proc()], timeout=1, poll=0.05, settle=0.01))
            self.assertTrue((out / "STOP").exists())
            (nodes / "a.stopped").touch()
            (nodes / "b.stopped").touch()
            self.assertTrue(launch.stop_all(out, nodes, shards, [Proc(), Proc()], timeout=1, poll=0.05, settle=0.01))

    def test_stop_succeeds_when_workers_hang_and_markers_are_late(self):
        import threading

        class Hung:
            def __init__(self):
                self.terminated = False

            def poll(self):
                return None

            def wait(self, timeout):
                time.sleep(min(timeout, 0.05))
                raise subprocess.TimeoutExpired("pbsdsh", timeout)

            def terminate(self):
                self.terminated = True

        shards = [{"host": "a"}, {"host": "b"}]
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            nodes = out / "nodes"
            nodes.mkdir()
            (nodes / "a.stopped").touch()
            threading.Timer(0.3, lambda: (nodes / "b.stopped").touch()).start()  # a late marker
            procs = [Hung(), Hung()]
            self.assertTrue(launch.stop_all(out, nodes, shards, procs, timeout=5, poll=0.05, grace=0.1, settle=0.01))
            record = json.loads((nodes / "stop_record.json").read_text())
            self.assertEqual((record["ok"], record["missing"], record["workers_terminated"]), (True, [], [0, 1]))
            self.assertIn("b", record["late"])
            self.assertTrue(all(p.terminated for p in procs))
            # a marker that never appears still fails, within the bounded timeout
            (nodes / "b.stopped").unlink()
            started = time.monotonic()
            self.assertFalse(launch.stop_all(out, nodes, shards, [Hung(), Hung()], timeout=0.5, poll=0.05,
                                             grace=0.1, settle=0.01))
            self.assertLess(time.monotonic() - started, 3)


class ConfigTests(unittest.TestCase):
    def run_config(self, *args):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "c.json"
            p = subprocess.run([sys.executable, "-I", str(EXP / "make_dpg_config.py"), d, str(out), *args],
                               capture_output=True, text=True)
            return p, (json.loads(out.read_text()) if p.returncode == 0 else None)

    def test_gate_config(self):
        p, c = self.run_config("cli", "gate")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(c["grid"][-1], 2000000)
        self.assertEqual(c["set"], "val")
        self.assertEqual(c["eval_batches"], [0, 10, 20])
        self.assertNotIn("last_batch", c)
        self.assertEqual(self.run_config("hnsw", "gate")[1]["grid"][-1], 1000)

    def test_mpg_build_config(self):
        p, c = self.run_config("ivfflat", "mpg-build")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual((c["set"], c["eval_batches"], c["ivfflat_lists"]), ("test", [20], 316))
        self.assertEqual(c["grid"][-1], 316)
        self.assertTrue(c["plan"]["path"].endswith("plans/W1-20261201/plan.json"))
        self.assertEqual(self.run_config("e1", "mpg-build")[1]["grid"][-1], 2000000)

    def test_main_config(self):
        p, c = self.run_config("dli_best", "main", "250-500")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual((c["set"], c["eval_batches"], c["query_start"], c["query_end"]),
                         ("test", list(range(1, 21)), 250, 500))
        self.assertEqual(c["grid"][-1], 2000000)
        self.assertTrue(c["plan"]["path"].endswith("plans/W1-20261201/plan.json"))
        self.assertEqual(self.run_config("hnsw", "main", "0-1000")[1]["grid"][-1], 1000)
        for arm in ("cli", "ccli"):
            rc, cfg = self.run_config(arm, "main", "250-500")
            self.assertEqual(rc.returncode, 0)
            self.assertEqual(cfg["plan"]["sha256"], c["plan"]["sha256"])
            self.assertEqual(cfg["arm"], arm)
            for key in ("grid", "eval_batches", "set", "corpus_sha256", "query_start", "query_end"):
                self.assertEqual(cfg[key], c[key])
        for bad in (("dli_best", "main"), ("cli", "main", "10-0"), ("hnsw", "main", "500-500"),
                    ("hnsw", "main", "0-1001"), ("hnsw", "gate", "0-10")):
            self.assertNotEqual(self.run_config(*bad)[0].returncode, 0, bad)

    def test_rejects(self):
        self.assertNotEqual(self.run_config("e1", "gate")[0].returncode, 0)
        self.assertNotEqual(self.run_config("cli", "primary")[0].returncode, 0)
        self.assertNotEqual(self.run_config("flat", "mpg-build")[0].returncode, 0)


class CgroupProbeTests(unittest.TestCase):
    def test_finds_v2_and_v1_memory_cgroups(self):
        from native.dli.experiments.task43_cgroup_probe import memory_cgroup
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "pbs/job1").mkdir(parents=True)
            (root / "pbs/job1/memory.current").write_text("1\n")
            (root / "self").write_text("0::/pbs/job1\n")
            self.assertEqual(memory_cgroup(root / "self", root), root / "pbs/job1")
            (root / "memory/pbs/job2").mkdir(parents=True)
            (root / "memory/pbs/job2/memory.usage_in_bytes").write_text("1\n")
            (root / "self").write_text("5:cpu:/x\n4:memory:/pbs/job2\n")
            self.assertEqual(memory_cgroup(root / "self", root), root / "memory/pbs/job2")
            (root / "self").write_text("4:cpu:/x\n")
            with self.assertRaises(RuntimeError):
                memory_cgroup(root / "self", root)


class ScriptTests(unittest.TestCase):
    def test_shell_syntax(self):
        for name in ("task43_dpg_node.sh", "task43_dpg_server.sh", "task43_dpg_coordinator.sh", "task43_dpg.pbs",
                     "task43_cgroup_probe.pbs", "task43_mpg_eval.sh", "task43_mpg_eval.pbs"):
            subprocess.run(["bash", "-n", str(EXP / name)], check=True)

    def test_pbs_rejects_comma_arms(self):
        env = {"IN": "/x", "OUT_ROOT": "/x", "LMI_ROOT": "/x", "S": "2", "ARMS": "cli,ccli", "MODE": "gate",
               "PBS_JOBID": "1", "SCRATCHDIR": "/x", "PATH": "/usr/bin:/bin"}
        p = subprocess.run(["bash", str(EXP / "task43_dpg.pbs")], env=env, capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn("+-separated", p.stderr)

    def test_pbs_main_needs_part(self):
        env = {"IN": "/x", "OUT_ROOT": "/x", "LMI_ROOT": "/x", "S": "2", "ARMS": "hnsw", "MODE": "main",
               "PBS_JOBID": "1", "SCRATCHDIR": "/x", "PATH": "/usr/bin:/bin"}
        p = subprocess.run(["bash", str(EXP / "task43_dpg.pbs")], env=env, capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn("PART", p.stderr)


if __name__ == "__main__":
    unittest.main()
