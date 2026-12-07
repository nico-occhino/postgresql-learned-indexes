"""M-PG pieces without PostgreSQL: the knob rule (exact 0.90, C1) and server process discovery."""
import tempfile
import unittest
from pathlib import Path

from native.dli.experiments.run_memory_eval import knob_at, server_pids


def rows(batch, knob, hits_per_query):
    return [{"batch": batch, "budget": knob, "recall30_g1": h, "k_eff": 30} for h in hits_per_query]


class KnobTests(unittest.TestCase):
    def test_exact_090_counts_as_reached(self):
        # 27 of 30 on every query is exactly 0.90 (the C1 correction: no float rounding below it).
        r = rows(20, 1000, [26] * 10) + rows(20, 2000, [27] * 10) + rows(20, 3000, [30] * 10)
        self.assertEqual(knob_at(r, [1000, 2000, 3000], 20), 2000)

    def test_other_batches_ignored_and_not_reached(self):
        r = rows(19, 1000, [30] * 10) + rows(20, 1000, [20] * 10)
        self.assertIsNone(knob_at(r, [1000], 20))


class PidTests(unittest.TestCase):
    def test_children_of_postmaster(self):
        with tempfile.TemporaryDirectory() as d:
            proc, data = Path(d) / "proc", Path(d) / "data"
            data.mkdir()
            (data / "postmaster.pid").write_text("100\n/data\n")
            for pid, ppid, comm in ((100, 1, "postgres"), (101, 100, "postgres: checkpointer"),
                                    (102, 100, "postgres: task43 db (x)"), (200, 1, "python")):
                (proc / str(pid)).mkdir(parents=True)
                (proc / str(pid) / "stat").write_text(f"{pid} ({comm}) S {ppid} 0 0\n")
            self.assertEqual(server_pids(data, proc), [100, 101, 102])


if __name__ == "__main__":
    unittest.main()


class SamplerSplitTests(unittest.TestCase):
    def test_v1_components(self):
        from native.dli.experiments.run_memory_eval import Sampler
        with tempfile.TemporaryDirectory() as d:
            c = Path(d)
            (c / "memory.usage_in_bytes").write_text("500\n")
            (c / "memory.limit_in_bytes").write_text("1000\n")
            (c / "memory.memsw.limit_in_bytes").write_text("1000\n")
            (c / "memory.max_usage_in_bytes").write_text("600\n")
            (c / "memory.stat").write_text("total_rss 100\ntotal_cache 300\ntotal_shmem 120\ntotal_pgmajfault 0\n")
            s = Sampler.read(c)
            self.assertEqual((s["anonymous"], s["shared"], s["anon_plus_shmem"], s["page_cache"]), (100, 120, 220, 180))
            self.assertTrue(s["shmem_reported"])
