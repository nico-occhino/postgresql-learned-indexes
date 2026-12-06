import json
from pathlib import Path
import tempfile
import unittest

from admit import digest, query_span, validate_run


class AdmissionFixture(unittest.TestCase):
    def test_query_span_rejects_bad_ranges(self):
        self.assertEqual(query_span("125:250"), (125, 250))
        for value in ("1:1", "-1:10", "0:1001", "bad"):
            with self.assertRaises((ValueError, TypeError)):
                query_span(value)

    def test_persist_fault_requires_complete_ledger_and_exact_rows(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive = root / "archive"
            run = archive / "run"
            run.mkdir(parents=True)
            gate = {"pass": True, "batches_logged": 21}
            (archive / "gates.json").write_text(json.dumps(gate))
            (archive / "FAILED.json").write_text(json.dumps({"phase": "persist", "job": "fixture"}))
            plan = {"batches": []}
            ledgers = []
            files = [archive / "gates.json"]
            for batch in range(21):
                gold = {"index": batch, "live_count": 100000 + batch,
                        "live_sha256": f"digest-{batch}"}
                plan["batches"].append(gold)
                ledgers.append({"batch": batch, "live": gold["live_count"],
                                "live_sha256": gold["live_sha256"], "fallbacks": {}})
                directory = run / f"batch_{batch:02d}"
                directory.mkdir()
                work = directory / "rows.jsonl"
                timed = directory / "timed_rows.jsonl"
                work.write_text("".join(json.dumps({"set": "test", "query": q,
                    "budget": 2_000_000, "policy": "server", "k_eff": 30,
                    "recall30_g1": 30, "scored_total": 100000 + batch}) + "\n"
                    for q in range(2)))
                timed.write_text("".join(json.dumps({"set": "test", "query": q,
                    "budget": 2_000_000, "policy": "server", "elapsed_ns": 1000}) + "\n"
                    for q in range(2)))
                files.extend((work, timed))
            ledger = run / "batches.jsonl"
            ledger.write_text("".join(json.dumps(row) + "\n" for row in ledgers))
            files.append(ledger)

            def seal():
                (archive / "SHA256SUMS").write_text("".join(
                    f"{digest(path)}  ./{path.relative_to(archive)}\n"
                    for path in files))

            seal()
            entry = {"arm": "DLI-best", "S": 1,
                     "cpu": "AMD EPYC 7543 32-Core Processor",
                     "admission": "A10.3 gates passed",
                     "completion": "persist cleanup fault", "queries": "0:2",
                     "path": "$ROOT/archive/run", "job": "fixture"}
            result = validate_run(entry, root, plan)
            self.assertEqual(result["checked_row_files"], 42)
            self.assertEqual(result["known_answer_rows"], 42)
            (archive / "FAILED.json").unlink()
            (archive / "COMPLETE.json").write_text(json.dumps({
                "job": "fixture", "status": "COMPLETED (not ACCEPTED until reviewed)"}))
            complete = dict(entry, completion="complete")
            self.assertEqual(validate_run(complete, root, plan)["known_answer_rows"], 42)
            (archive / "COMPLETE.json").unlink()
            (archive / "FAILED.json").write_text(json.dumps({
                "phase": "persist", "job": "fixture"}))
            work = run / "batch_01/rows.jsonl"
            work.write_text(work.read_text().replace('"recall30_g1": 30',
                                                    '"recall30_g1": 29', 1))
            with self.assertRaisesRegex(ValueError, "mismatched consumed file"):
                validate_run(entry, root, plan)
            seal()
            with self.assertRaisesRegex(ValueError, "exhaustive control"):
                validate_run(entry, root, plan)


if __name__ == "__main__":
    unittest.main()
