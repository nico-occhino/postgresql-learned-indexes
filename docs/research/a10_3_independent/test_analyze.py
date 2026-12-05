"""Synthetic known answers for independent Family D; no A10.3 result opened."""
import unittest
import hashlib
import json
from pathlib import Path
import tempfile

import numpy as np

from analyze import FAMILY_SIZE, compare, first_crossing, schedule, classify, load_arm


def arm(first_hits=18, second_hits=30, scale=1.0):
    hits = np.asarray([[first_hits] * 1000, [second_hits] * 1000], dtype=np.int16)
    work = np.asarray([[100.0 * scale] * 1000, [200.0 * scale] * 1000])
    timed = np.asarray([[1000.0 * scale] * 1000, [2000.0 * scale] * 1000])
    return {b: {"hits": hits, "work": work, "timed": timed, "knobs": [30, 45]}
            for b in range(1, 21)}


class FamilyDKnownAnswers(unittest.TestCase):
    def test_query_parts_merge_before_full_panel_knob(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            entries = []
            for part, (lo, hi) in enumerate(((0, 500), (500, 1000))):
                archive = root / f"part{part}"
                run = archive / "run"
                run.mkdir(parents=True)
                hashes = []
                gate = archive / "gates.json"
                gate.write_text('{"pass": true}\n')
                hashes.append((hashlib.sha256(gate.read_bytes()).hexdigest(), "gates.json"))
                for batch in range(1, 21):
                    folder = run / f"batch_{batch:02d}"
                    folder.mkdir()
                    work_rows, timed_rows = [], []
                    for budget, hits, scored, elapsed in ((30, 18, 100, 1000), (45, 30, 200, 2000)):
                        for query in range(lo, hi):
                            key = dict(set="test", policy="server_hnsw", query=query, budget=budget)
                            work_rows.append({**key, "recall30_g1": hits, "scored_total": scored})
                            timed_rows.append({**key, "elapsed_ns": elapsed})
                    for filename, rows in (("rows.jsonl", work_rows), ("timed_rows.jsonl", timed_rows)):
                        path = folder / filename
                        path.write_text("".join(json.dumps(row) + "\n" for row in rows))
                        hashes.append((hashlib.sha256(path.read_bytes()).hexdigest(),
                                       str(path.relative_to(archive))))
                (archive / "SHA256SUMS").write_text("".join(f"{h}  {p}\n" for h, p in hashes))
                entries.append(dict(arm="HNSW", S=2, path=str(run), queries=f"{lo}:{hi}",
                                    admission="A10.3 gates passed"))
            merged = load_arm(entries, root)
            self.assertEqual(len(merged), 20)
            self.assertEqual(first_crossing(merged[1]["hits"], merged[1]["work"]),
                             (175.0, "interpolated", 1))
            with self.assertRaisesRegex(ValueError, "cover"):
                load_arm(entries[:1], root)

    def test_schedule_has_frozen_18_rows(self):
        rows = schedule()
        self.assertEqual(len(rows), FAMILY_SIZE)
        self.assertEqual(rows[0], (("DLI-best", 2), ("DLI-best", 1), "work"))
        self.assertEqual(rows[-1], (("DLI-best", 8), ("HNSW", 8), "latency"))
        self.assertNotIn((("DLI-best", 1), ("HNSW", 1), "work"), rows)

    def test_c1_integer_exact_boundary(self):
        hits = np.asarray([[27] * 1000, [30] * 1000], dtype=np.int16)
        work = np.asarray([[100.0] * 1000, [200.0] * 1000])
        self.assertEqual(first_crossing(hits, work), (100.0, "upper_bound", 0))

    def test_interpolated_crossing(self):
        hits = np.asarray([[18] * 1000, [30] * 1000], dtype=np.int16)
        work = np.asarray([[100.0] * 1000, [200.0] * 1000])
        value, kind, index = first_crossing(hits, work)
        self.assertEqual((value, kind, index), (175.0, "interpolated", 1))

    def test_identical_arms_work_and_latency(self):
        rows = arm()
        for metric in ("work", "latency"):
            result = compare(rows, rows, metric, resamples=21)
            self.assertEqual(result["R"], 1.0)
            self.assertEqual(result["ci95"], [1.0, 1.0])
            self.assertEqual(result["ci_bonferroni"], [1.0, 1.0])
            self.assertEqual(result["decision"], "equivalent")
            self.assertEqual(result["attained_both"], 20)

    def test_nonattainment(self):
        result = compare(arm(first_hits=1, second_hits=20), arm(), "work", resamples=3)
        self.assertIsNone(result["R"])
        self.assertEqual(result["decision"], "not attained")

    def test_a2_upper_bound_direction(self):
        self.assertEqual(classify(.8, [.7, .8], 1., True, False)[0], "better")
        self.assertEqual(classify(1., [.98, 1.02], 1., True, False)[0],
                         "not decidable (upper bound)")
        self.assertEqual(classify(1.2, [1.1, 1.3], 1., False, True)[0], "worse")
        self.assertEqual(classify(.8, [.7, .8], .75, True, False)[0], "descriptive")
        self.assertEqual(classify(.8, [.7, .8], .75, True, True)[0], "descriptive")


if __name__ == "__main__":
    unittest.main()
